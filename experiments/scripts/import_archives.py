"""Publish whitelisted numeric records; never extract or execute archive contents."""
import argparse
import csv
import gzip
import io
import json
import re
import tarfile
from pathlib import Path, PurePosixPath

from dataset import (ROOT, STAT_FIELDS, TIME_FIELDS, WEIGHT_FIELDS, digest,
                     number, numeric_csv, time_quality, write_csv)


def archive_files(path):
    with tarfile.open(path, 'r:gz') as archive:
        members = sorted(archive.getmembers(), key=lambda member: member.name)
        for member in members:
            name = PurePosixPath(member.name)
            if name.is_absolute() or '..' in name.parts or not (member.isdir() or member.isfile()):
                raise ValueError('Unsafe or unsupported archive member')
            if member.isfile():
                yield member.name, archive.extractfile(member).read()


def source_name(member):
    # Retain a relative research directory, never an operator's absolute path.
    prefix = '/files/DynFuzz-master/'
    if prefix not in member:
        raise ValueError('Unexpected raw-data root')
    relative = member.split(prefix, 1)[1]
    if not re.fullmatch(r'[A-Za-z0-9_./-]+', relative):
        raise ValueError('Unexpected source-name characters')
    return relative


def add_timeseries(path, output, manifest):
    hashes = {}
    entries = []
    for member, data in archive_files(path):
        if PurePosixPath(member).name != 'timeseries.csv':
            continue
        parts = PurePosixPath(member).parts[1:-1]
        tool = next((part for part in parts if part in {'afl', 'aflgo', 'dynfuzz'}), None)
        if tool is None:
            raise ValueError('Unknown series tool')
        study = '/'.join(part for part in parts if part not in {tool, 'records'})
        if not re.fullmatch(r'[A-Za-z0-9_./-]+', study):
            raise ValueError('Unexpected study label')
        rows = numeric_csv(data, TIME_FIELDS)
        identifier = 'series-' + str(len(entries) + 1).zfill(3)
        sha = digest(data)
        duplicate = hashes.get(sha)
        filename = duplicate['file'] if duplicate else 'data/timeseries/' + identifier + '.csv'
        entry = dict(id=identifier, kind='timeseries', study=study, tool=tool, file=filename,
                     source_archive=path.name, source_member=member, source_sha256=sha,
                     rows=len(rows), duplicate_of=duplicate['id'] if duplicate else None,
                     issues=time_quality(rows))
        if not duplicate:
            target = output / filename
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            hashes[sha] = entry
        entries.append(entry)
    if not entries:
        raise ValueError('No time series found')
    manifest['timeseries'] = entries


def snapshot(data, identifier, source):
    parsed = {}
    for line in data.decode('utf-8').splitlines():
        if ':' in line:
            key, value = line.split(':', 1)
            parsed[key.strip()] = value.strip()
    row = dict(id=identifier, source=source)
    for key in STAT_FIELDS:
        row[key] = parsed.get(key, '')
        if row[key]:
            number(row[key], percent=key == 'bitmap_cvg')
    if all(key in parsed for key in ['last_update', 'start_time']):
        row['recorded_elapsed_sec'] = str(int(parsed['last_update']) - int(parsed['start_time']))
        number(row['recorded_elapsed_sec'])
    else:
        row['recorded_elapsed_sec'] = ''
    return row


def first_hit_summary(data, source):
    reader = csv.DictReader(io.StringIO(data.decode('utf-8')), delimiter='\t')
    if not reader.fieldnames or 'first_hit_sec' not in reader.fieldnames:
        return []
    targets = [field for field in reader.fieldnames if re.fullmatch(r't[0-9]+', field)]
    result = []
    for row in reader:
        if row['tool'] not in {'dynfuzz', 'aflgo', 'afl'} or not re.fullmatch(r'[a-z0-9-]+', row['run']):
            raise ValueError('Unexpected first-hit run label')
        for field in ['first_hit_sec', *targets]:
            value = row[field]
            if value != 'NOT_FOUND':
                number(value)
            result.append(dict(source=source, tool=row['tool'], run=row['run'],
                               measurement=field, time_sec='' if value == 'NOT_FOUND' else value,
                               observed_in_summary='false' if value == 'NOT_FOUND' else 'true'))
    return result


def run_summary(data, source):
    fields = ['wallclock_sec', 'unique_crashes', 'unique_hangs', 'stability',
              'bitmap_cvg', 'crash_files', 'repro_ok', 'repro_total']
    reader = csv.DictReader(io.StringIO(data.decode('utf-8')), delimiter='\t')
    if not reader.fieldnames or 'wallclock_sec' not in reader.fieldnames:
        return []
    result = []
    for row in reader:
        if not re.fullmatch(r'run[0-9]+', row['run']):
            raise ValueError('Unexpected run label')
        item = dict(source=source, run=row['run'])
        for field in fields:
            number(row[field], percent=field in {'bitmap_cvg', 'stability'})
            item[field] = row[field]
        result.append(item)
    return result


def add_raw(path, output, manifest):
    snapshots, weights, first_hits, summaries, provenance = [], [], [], [], []
    for member, data in archive_files(path):
        basename = PurePosixPath(member).name
        if basename not in {'fuzzer_stats', 'weight_stats.csv', 'summary.tsv'}:
            continue
        source = source_name(member)
        if basename == 'fuzzer_stats':
            identifier = 'snapshot-' + str(len(snapshots) + 1).zfill(3)
            snapshots.append(snapshot(data, identifier, source))
            provenance.append(dict(id=identifier, kind='snapshot', source_member=member, source_sha256=digest(data)))
        elif basename == 'weight_stats.csv':
            rows = numeric_csv(data, WEIGHT_FIELDS)
            identifier = 'weights-' + str(len(weights) + 1).zfill(3)
            filename = 'data/weights/' + identifier + '.csv.gz'
            target = output / filename
            target.parent.mkdir(parents=True, exist_ok=True)
            buffer = io.BytesIO()
            with gzip.GzipFile(filename='', mode='wb', fileobj=buffer, mtime=0) as stream:
                stream.write(data)
            target.write_bytes(buffer.getvalue())
            weights.append(dict(id=identifier, kind='weights', source=source, file=filename,
                                source_member=member, source_sha256=digest(data), rows=len(rows)))
        else:
            first_hits.extend(first_hit_summary(data, source))
            summaries.extend(run_summary(data, source))
            provenance.append(dict(kind='summary', source_member=member, source_sha256=digest(data)))
    if not snapshots or not weights:
        raise ValueError('Raw archive is missing expected records')
    write_csv(output / 'data/run-snapshots.csv', snapshots, ['id', 'source', 'recorded_elapsed_sec', *STAT_FIELDS])
    write_csv(output / 'data/recorded-first-hits.csv', first_hits,
              ['source', 'tool', 'run', 'measurement', 'time_sec', 'observed_in_summary'])
    write_csv(output / 'data/recorded-run-summaries.csv', summaries,
              ['source', 'run', 'wallclock_sec', 'unique_crashes', 'unique_hangs', 'stability',
               'bitmap_cvg', 'crash_files', 'repro_ok', 'repro_total'])
    manifest.update(weights=weights, raw_record_provenance=provenance,
                    counts=dict(snapshots=len(snapshots), weights=len(weights),
                                first_hit_measurements=len(first_hits), run_summaries=len(summaries)))


def archive_description(path):
    data = path.read_bytes()
    with tarfile.open(path, 'r:gz') as archive:
        files = [member for member in archive if member.isfile()]
    return dict(filename=path.name, sha256=digest(data), bytes=len(data),
                regular_files=len(files), uncompressed_bytes=sum(member.size for member in files))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw-archive', type=Path, required=True)
    parser.add_argument('--timeseries-archive', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=ROOT)
    args = parser.parse_args()
    manifest = dict(schema_version=1, source_archives=[archive_description(path) for path in
                    [args.raw_archive, args.timeseries_archive]])
    add_timeseries(args.timeseries_archive, args.output, manifest)
    add_raw(args.raw_archive, args.output, manifest)
    manifest['counts']['timeseries_exports'] = len(manifest['timeseries'])
    manifest['counts']['distinct_timeseries'] = sum(entry['duplicate_of'] is None for entry in manifest['timeseries'])
    published = {entry['file'] for entry in [*manifest['timeseries'], *manifest['weights']]}
    published.update({'data/run-snapshots.csv', 'data/recorded-first-hits.csv', 'data/recorded-run-summaries.csv'})
    actual = {path.relative_to(args.output).as_posix() for path in (args.output / 'data').rglob('*') if path.is_file()}
    if published != actual:
        raise ValueError('Unexpected stale data files; use a fresh output directory')
    manifest['published_files'] = {relative: digest((args.output / relative).read_bytes())
                                   for relative in sorted(published)}
    (args.output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(manifest['counts'], indent=2))


if __name__ == '__main__':
    main()
