"""Validate dataset hashes, numeric schemas, aliasing, and quality annotations."""
import csv
import json
from pathlib import Path

from dataset import ROOT, STAT_FIELDS, digest, number, read_series, time_quality


def checked_path(base, relative):
    path = (base / relative).resolve()
    if not path.is_relative_to(base.resolve()):
        raise ValueError('Dataset path escapes the release directory')
    return path


def validate_files(base, manifest):
    expected = manifest['published_files']
    actual = {path.relative_to(base).as_posix() for path in (base / 'data').rglob('*') if path.is_file()}
    if set(expected) != actual:
        raise ValueError('Dataset file inventory mismatch')
    for relative, expected_hash in expected.items():
        if digest(checked_path(base, relative).read_bytes()) != expected_hash:
            raise ValueError('Dataset checksum mismatch: ' + relative)


def validate_series(base, manifest):
    entries = {entry['id']: entry for entry in manifest['timeseries']}
    if len(entries) != len(manifest['timeseries']):
        raise ValueError('Duplicate series identifiers')
    cache = {}
    for entry in [*manifest['timeseries'], *manifest['weights']]:
        checked_path(base, entry['file'])
        rows = cache.setdefault(entry['file'], None)
        if rows is None:
            rows = read_series(base, entry)
            cache[entry['file']] = rows
        if len(rows) != entry['rows']:
            raise ValueError('Incorrect row count')
        if entry['kind'] == 'timeseries':
            if entry['issues'] != time_quality(rows):
                raise ValueError('Stale time-series quality annotations')
            if entry['duplicate_of']:
                original = entries[entry['duplicate_of']]
                if original['duplicate_of'] or any(original[key] != entry[key] for key in ['source_sha256', 'file', 'tool']):
                    raise ValueError('Invalid export alias')
    return cache


def table_rows(base, name):
    with (base / 'data' / name).open(encoding='utf-8', newline='') as stream:
        return list(csv.DictReader(stream))


def validate_tables(base, manifest):
    snapshots = table_rows(base, 'run-snapshots.csv')
    for row in snapshots:
        for field in ['recorded_elapsed_sec', *STAT_FIELDS]:
            if row[field]:
                number(row[field], percent=field == 'bitmap_cvg')
    hits = table_rows(base, 'recorded-first-hits.csv')
    for row in hits:
        if row['observed_in_summary'] not in {'true', 'false'}:
            raise ValueError('Invalid observation flag')
        if (row['observed_in_summary'] == 'true') != bool(row['time_sec']):
            raise ValueError('An unobserved hit cannot have a zero/imputed time')
        if row['time_sec']:
            number(row['time_sec'])
    summaries = table_rows(base, 'recorded-run-summaries.csv')
    for row in summaries:
        for field, value in row.items():
            if field not in {'source', 'run'}:
                number(value, percent=field in {'stability', 'bitmap_cvg'})
    actual = dict(snapshots=len(snapshots), weights=len(manifest['weights']),
                  first_hit_measurements=len(hits), run_summaries=len(summaries),
                  timeseries_exports=len(manifest['timeseries']),
                  distinct_timeseries=sum(entry['duplicate_of'] is None for entry in manifest['timeseries']))
    if actual != manifest['counts']:
        raise ValueError('Manifest record counts do not reconcile')


def validate(base=ROOT):
    manifest = json.loads((Path(base) / 'manifest.json').read_text(encoding='utf-8'))
    if manifest['schema_version'] != 1:
        raise ValueError('Unsupported dataset format')
    validate_files(base, manifest)
    validate_series(base, manifest)
    validate_tables(base, manifest)
    print('Dataset integrity, numeric schemas, duplicate aliases, and row counts passed.')
    return manifest


if __name__ == '__main__':
    validate()
