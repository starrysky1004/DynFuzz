"""Shared readers and integrity checks for the curated numeric dataset."""
import csv
import gzip
import hashlib
import io
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TIME_FIELDS = ['time_sec', 'unique_crashes', 'unique_hangs', 'paths_total',
               'pending_total', 'bitmap_cvg', 'execs_done']
WEIGHT_FIELDS = ['exec_count', 'static_weight', 'dynamic_weight']
STAT_FIELDS = ['execs_done', 'execs_per_sec', 'paths_total', 'bitmap_cvg',
               'unique_crashes', 'unique_hangs']


def digest(data):
    return hashlib.sha256(data).hexdigest()


def number(text, percent=False):
    value = Decimal(text.removesuffix('%') if percent else text)
    if not value.is_finite() or value < 0 or (percent and value > 100):
        raise ValueError('Invalid nonnegative numeric measurement')
    return value


def numeric_csv(data, fields):
    reader = csv.DictReader(io.StringIO(data.decode('utf-8-sig')))
    if reader.fieldnames != fields:
        raise ValueError('Unexpected numeric CSV schema')
    rows = list(reader)
    for row in rows:
        if set(row) != set(fields) or any(row[key] is None for key in fields):
            raise ValueError('Malformed numeric CSV row')
        for key in fields:
            value = number(row[key], percent=key == 'bitmap_cvg')
            if key in {'time_sec', 'exec_count', 'unique_crashes', 'unique_hangs',
                       'paths_total', 'pending_total', 'execs_done'} and value != int(value):
                raise ValueError('Counter/time must be integral')
    return rows


def write_csv(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def read_series(base, entry):
    data = (base / entry['file']).read_bytes()
    if entry['file'].endswith('.gz'):
        data = gzip.decompress(data)
    if digest(data) != entry['source_sha256']:
        raise ValueError('Published data differs from the recorded source hash')
    return numeric_csv(data, TIME_FIELDS if entry['kind'] == 'timeseries' else WEIGHT_FIELDS)


def time_quality(rows):
    issues = []
    if not rows:
        return ['empty']
    times = [int(row['time_sec']) for row in rows]
    if times[0] > 60:
        issues.append('late_first_sample')
    if any(b < a for a, b in zip(times, times[1:])):
        issues.append('time_decreases')
    if len(set(times)) != len(times):
        issues.append('repeated_timestamps')
    for field in ['execs_done', 'unique_crashes', 'unique_hangs', 'paths_total']:
        values = [int(row[field]) for row in rows]
        if any(b < a for a, b in zip(values, values[1:])):
            issues.append(field + '_decreases')
    return issues
