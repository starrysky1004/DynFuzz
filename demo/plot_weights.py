#!/usr/bin/env python3
import argparse
import os
import shutil
import subprocess
import time

STATUS_ORDER = [
    "triggered_crash",
    "reached_no_crash",
    "near_target",
    "no_progress",
    "long_no_progress",
]
STATUS_VALUE = {name: idx for idx, name in enumerate(STATUS_ORDER)}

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


def read_fuzzer_stats(out_dir):
    stats_path = os.path.join(out_dir, "fuzzer_stats")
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


def update_fuzzer_state(out_dir, plot_dir, last_update):
    stats = read_fuzzer_stats(out_dir)
    if not stats:
        return last_update, None
    if stats["last_update"] == 0:
        return last_update, None
    if last_update is not None and stats["last_update"] == last_update:
        return last_update, None

    state_path = os.path.join(plot_dir, "fuzzer_state.csv")
    new_file = not os.path.exists(state_path)
    elapsed = stats["last_update"]
    if stats["start_time"] > 0:
        elapsed = stats["last_update"] - stats["start_time"]
    with open(state_path, "a", encoding="utf-8") as f:
        if new_file:
            f.write("time_s,paths_found,unique_crashes\n")
        f.write(f"{elapsed},{stats['paths_found']},{stats['unique_crashes']}\n")
    return stats["last_update"], elapsed

def get_latest_statuses(weight_stats, max_bytes=262144):
    try:
        with open(weight_stats, "rb") as f:
            f.seek(0, os.SEEK_END)
            end = f.tell()
            if end == 0:
                return None, {}
            pos = max(0, end - max_bytes)
            f.seek(pos)
            data = f.read()
    except FileNotFoundError:
        return None, {}

    lines = data.splitlines()
    if not lines:
        return None, {}

    last_exec = None
    for line in reversed(lines):
        if not line.strip():
            continue
        text = line.decode("utf-8", errors="ignore")
        if text.startswith("exec_count"):
            continue
        parts = text.split(",")
        if len(parts) < 8:
            continue
        try:
            last_exec = int(parts[0])
            break
        except ValueError:
            continue

    if last_exec is None:
        return None, {}

    statuses = {}
    started = False
    for line in reversed(lines):
        if not line.strip():
            continue
        text = line.decode("utf-8", errors="ignore")
        if text.startswith("exec_count"):
            continue
        parts = text.split(",")
        if len(parts) < 8:
            continue
        try:
            exec_count = int(parts[0])
            idx = int(parts[1])
        except ValueError:
            continue
        if exec_count != last_exec:
            if started:
                break
            continue
        started = True
        status = parts[7].strip()
        if idx not in statuses:
            statuses[idx] = status

    return last_exec, statuses


def update_status_series(weight_stats, plot_dir, timestamp, last_exec_seen):
    exec_count, statuses = get_latest_statuses(weight_stats)
    if exec_count is None or not statuses:
        return last_exec_seen
    if last_exec_seen is not None and exec_count <= last_exec_seen:
        return last_exec_seen

    for idx, status in statuses.items():
        status_val = STATUS_VALUE.get(status, STATUS_VALUE["no_progress"])
        status_path = os.path.join(plot_dir, f"target_{idx}_status.csv")
        new_file = not os.path.exists(status_path)
        with open(status_path, "a", encoding="utf-8") as f:
            if new_file:
                f.write("time_s,status_val,status_label\n")
            f.write(f"{timestamp},{status_val},{status}\n")
    return exec_count


def write_fuzzer_plots(plot_dir):
    state_path = os.path.join(plot_dir, "fuzzer_state.csv")
    if not os.path.isfile(state_path):
        return

    paths_gp = os.path.join(plot_dir, "fuzzer_paths_found.gp")
    with open(paths_gp, "w", encoding="utf-8") as gp:
        gp.write(
            "set terminal pngcairo size 1200,600\n"
            f"set output '{plot_dir}/fuzzer_paths_found.png'\n"
            "set datafile separator ','\n"
            "set title 'Paths found over time'\n"
            "set xlabel 'time_s'\n"
            "set ylabel 'paths_found'\n"
            "set key left top\n"
            f"plot '{state_path}' using 1:2 with lines title 'paths_found'\n"
        )

    crashes_gp = os.path.join(plot_dir, "fuzzer_crashes.gp")
    with open(crashes_gp, "w", encoding="utf-8") as gp:
        gp.write(
            "set terminal pngcairo size 1200,600\n"
            f"set output '{plot_dir}/fuzzer_crashes.png'\n"
            "set datafile separator ','\n"
            "set title 'Crashes over time'\n"
            "set xlabel 'time_s'\n"
            "set ylabel 'unique_crashes'\n"
            "set key left top\n"
            f"plot '{state_path}' using 1:3 with lines title 'unique_crashes'\n"
        )

    subprocess.run(["gnuplot", paths_gp], check=False)
    subprocess.run(["gnuplot", crashes_gp], check=False)


def update_plots(plot_dir):
    try:
        names = os.listdir(plot_dir)
    except FileNotFoundError:
        return False

    csv_files = [n for n in names if n.startswith("target_") and n.endswith(".csv")]
    for name in csv_files:
        base = name[:-4]
        csv_path = os.path.join(plot_dir, name)
        for idx, label in enumerate(["S", "E", "D", "W"], start=2):
            gp_path = os.path.join(plot_dir, f"{base}_{label}.gp")
            png_path = os.path.join(plot_dir, f"{base}_{label}.png")
            with open(gp_path, "w", encoding="utf-8") as gp:
                gp.write(
                    "set terminal pngcairo size 1200,600\n"
                    f"set output '{png_path}'\n"
                    "set datafile separator ','\n"
                    f"set title '{base} {label}'\n"
                    "set xlabel 'exec_count'\n"
                    f"set ylabel '{label}'\n"
                    "set key left top\n"
                    f"plot '{csv_path}' using 1:{idx} with lines title '{label}'\n"
                )
            subprocess.run(["gnuplot", gp_path], check=False)

        status_csv = os.path.join(plot_dir, f"{base}_status.csv")
        if os.path.isfile(status_csv):
            status_gp = os.path.join(plot_dir, f"{base}_status.gp")
            status_png = os.path.join(plot_dir, f"{base}_status.png")
            ytics = ", ".join([f"'{name}' {val}" for name, val in STATUS_VALUE.items()])
            with open(status_gp, "w", encoding="utf-8") as gp:
                gp.write(
                    "set terminal pngcairo size 1200,600\n"
                    f"set output '{status_png}'\n"
                    "set datafile separator ','\n"
                    f"set title '{base} status'\n"
                    "set xlabel 'time_s'\n"
                    "set ylabel 'status'\n"
                    f"set ytics ({ytics})\n"
                    "set key left top\n"
                    f"plot '{status_csv}' using 1:2 with steps title 'status'\n"
                )
            subprocess.run(["gnuplot", status_gp], check=False)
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
    use_weight_stats = os.path.isfile(weight_stats)

    last_exec = None
    last_update = None
    last_status_exec = None
    while True:
        if use_weight_stats:
            exec_count = get_exec_count(weight_stats)
            if exec_count is not None:
                if last_exec is None or exec_count - last_exec >= args.every:
                    update_plots(plot_dir)
                    last_update, elapsed = update_fuzzer_state(args.out, plot_dir, last_update)
                    timestamp = elapsed if elapsed is not None else int(time.time())
                    last_status_exec = update_status_series(
                        weight_stats, plot_dir, timestamp, last_status_exec
                    )
                    write_fuzzer_plots(plot_dir)
                    last_exec = exec_count
        else:
            update_plots(plot_dir)
            last_update, _ = update_fuzzer_state(args.out, plot_dir, last_update)
            write_fuzzer_plots(plot_dir)
        time.sleep(args.interval)


if __name__ == "__main__":
    raise SystemExit(main())
