#!/usr/bin/env python3
import argparse
import os
import shutil
import subprocess
import time


def tail_last_line(path):
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            end = f.tell()
            if end == 0:
                return None
            size = 4096
            pos = max(0, end - size)
            f.seek(pos)
            data = f.read()
        lines = data.splitlines()
        for line in reversed(lines):
            if line.strip():
                return line.decode("utf-8", errors="ignore")
    except FileNotFoundError:
        return None
    return None


def get_exec_count(weight_stats):
    line = tail_last_line(weight_stats)
    if not line or line.startswith("exec_count"):
        return None
    parts = line.split(",")
    if not parts:
        return None
    try:
        return int(parts[0])
    except ValueError:
        return None


def update_plots(plot_dir):
    gp_files = []
    try:
        for name in os.listdir(plot_dir):
            if name.endswith(".gp"):
                gp_files.append(os.path.join(plot_dir, name))
    except FileNotFoundError:
        return False

    for gp in gp_files:
        subprocess.run(["gnuplot", gp], check=False)
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, help="afl-fuzz out directory")
    parser.add_argument("--every", type=int, default=10, help="update per N execs")
    parser.add_argument("--interval", type=float, default=1.0, help="poll interval seconds")
    args = parser.parse_args()

    if shutil.which("gnuplot") is None:
        print("gnuplot not found; please install it to generate PNG plots.")
        return 1

    weight_stats = os.path.join(args.out, "weight_stats.csv")
    plot_dir = os.path.join(args.out, "weight_plot")

    last_exec = None
    while True:
        exec_count = get_exec_count(weight_stats)
        if exec_count is not None:
            if last_exec is None or exec_count - last_exec >= args.every:
                update_plots(plot_dir)
                last_exec = exec_count
        time.sleep(args.interval)


if __name__ == "__main__":
    raise SystemExit(main())
