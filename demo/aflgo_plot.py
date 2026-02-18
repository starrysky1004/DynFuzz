#!/usr/bin/env python3
import argparse
import os
import shutil
import subprocess
import time


def read_fuzzer_stats(stats_path):
    if not os.path.isfile(stats_path):
        return None
    data = {}
    with open(stats_path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            if ":" not in line:
                continue
            key, val = line.split(":", 1)
            data[key.strip()] = val.strip()
    try:
        return {
            "start_time": int(data.get("start_time", "0")),
            "last_update": int(data.get("last_update", "0")),
            "paths_found": int(data.get("paths_found", "0")),
            "unique_crashes": int(data.get("unique_crashes", "0")),
        }
    except ValueError:
        return None


def write_state_row(out_dir, state_path, last_update):
    stats_path = os.path.join(out_dir, "fuzzer_stats")
    stats = read_fuzzer_stats(stats_path)
    if not stats or stats["last_update"] == 0:
        return last_update

    if last_update is not None and stats["last_update"] == last_update:
        return last_update

    elapsed = stats["last_update"]
    if stats["start_time"] > 0:
        elapsed = stats["last_update"] - stats["start_time"]

    new_file = not os.path.exists(state_path)
    with open(state_path, "a", encoding="utf-8") as f:
        if new_file:
            f.write("time_s,paths_found,unique_crashes\n")
        f.write(f"{elapsed},{stats['paths_found']},{stats['unique_crashes']}\n")
    return stats["last_update"]


def plot_state(state_path, out_dir):
    if not os.path.isfile(state_path):
        return False

    paths_gp = os.path.join(out_dir, "aflgo_paths_found.gp")
    with open(paths_gp, "w", encoding="utf-8") as gp:
        gp.write(
            "set terminal pngcairo size 1200,600\n"
            f"set output '{out_dir}/aflgo_paths_found.png'\n"
            "set datafile separator ','\n"
            "set title 'AFLGo paths_found over time'\n"
            "set xlabel 'time_s'\n"
            "set ylabel 'paths_found'\n"
            "set key left top\n"
            f"plot '{state_path}' using 1:2 with lines title 'paths_found'\n"
        )

    crashes_gp = os.path.join(out_dir, "aflgo_crashes.gp")
    with open(crashes_gp, "w", encoding="utf-8") as gp:
        gp.write(
            "set terminal pngcairo size 1200,600\n"
            f"set output '{out_dir}/aflgo_crashes.png'\n"
            "set datafile separator ','\n"
            "set title 'AFLGo unique_crashes over time'\n"
            "set xlabel 'time_s'\n"
            "set ylabel 'unique_crashes'\n"
            "set key left top\n"
            f"plot '{state_path}' using 1:3 with lines title 'unique_crashes'\n"
        )

    subprocess.run(["gnuplot", paths_gp], check=False)
    subprocess.run(["gnuplot", crashes_gp], check=False)
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, help="AFLGo out directory")
    parser.add_argument("--dest", required=True, help="output directory for plots")
    parser.add_argument("--interval", type=float, default=2.0, help="poll interval seconds")
    args = parser.parse_args()

    if shutil.which("gnuplot") is None:
        print("gnuplot not found; please install it to generate PNG plots.")
        return 1

    os.makedirs(args.dest, exist_ok=True)
    state_path = os.path.join(args.dest, "aflgo_state.csv")

    last_update = None
    warned = False
    while True:
        new_update = write_state_row(args.out, state_path, last_update)
        if new_update is None:
            new_update = last_update
        if new_update == last_update:
            if not warned:
                print("fuzzer_stats not ready; waiting...")
                warned = True
        else:
            plot_state(state_path, args.dest)
            last_update = new_update
            warned = False
        time.sleep(args.interval)


if __name__ == "__main__":
    raise SystemExit(main())
