#!/usr/bin/env bash
# Compatibility entry point; keep preprocessing behavior in one implementation.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ ! -x "$ROOT/distance/distance_calculator/distance.bin" ]]; then
  exec python3 "$ROOT/distance/gen_distance_fast.py" "$@" --python-only
fi
exec python3 "$ROOT/distance/gen_distance_fast.py" "$@"
