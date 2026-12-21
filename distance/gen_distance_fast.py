#!/usr/bin/env python3
"""
Construct CG and calculate distances, similarly to gen_distance_orig.sh.
The distance is parallelized and uses the compiled distance calculation
version by default, so that it's much faster.
"""
import argparse
import multiprocessing as mp
import re
import shlex
import sys
import subprocess
import threading
from argparse import ArgumentTypeError as ArgTypeErr
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


STEP = 0
STATE_FN = "state-fast"
DOT_DIR_NAME = "dot-files"
CALLGRAPH_NAME = "callgraph.dot"
PROJ_ROOT = Path(__file__).resolve().parent.parent
DIST_BIN = PROJ_ROOT / "distance/distance_calculator/distance.bin"
DIST_PY  = PROJ_ROOT / "distance/distance_calculator/distance.py"
LOG_LOCK = threading.Lock()


def _log_line(log_p, text):
    with LOG_LOCK, log_p.open("a", encoding="utf-8") as f:
        f.write(text.rstrip() + "\n")


def next_step(args):
    global STEP
    STEP += 1
    fn = args.temporary_directory / STATE_FN
    with fn.open("w") as f:
        print(STEP, file=f)


def get_resume(args):
    fn = args.temporary_directory / STATE_FN
    r = 0
    try:
        with fn.open("r") as f:
            r = int(f.read())
    except FileNotFoundError:
        pass
    return r


def abort(args):
    print(f"Failed in step {STEP}", file=sys.stderr)
    log_p = args.temporary_directory / f"step{STEP}.log"
    print(f"Check {log_p} for more information", file=sys.stderr)
    sys.exit(1)


def remove_repeated_lines(in_path, out_path):
    lines_seen = set()
    with out_path.open("w") as out, in_path.open("r") as in_f:
        for line in in_f:
            if line not in lines_seen:
                out.write(line)
                lines_seen.add(line)


def merge_callgraphs(dots, outfilepath):
    import networkx as nx
    print(f"({STEP}) Integrating several call-graphs into one.")
    G = nx.DiGraph()
    for dot in dots:
        G.update(nx.DiGraph(nx.drawing.nx_pydot.read_dot(dot)))
    with outfilepath.open('w') as f:
        nx.drawing.nx_pydot.write_dot(G, f)


def normalize_metadata(directory):
    for name in ["BBnames.txt", "BBcalls.txt", "Fnames.txt"]:
        path = directory / name
        rows = sorted(set(path.read_text(encoding="utf-8").splitlines()))
        path.write_text(''.join(row + '\n' for row in rows if row.strip()), encoding="utf-8")
    targets = {}
    path = directory / "Ftargets.txt"
    for line in path.read_text(encoding="utf-8").splitlines():
        fields = line.split()
        if fields:
            weight = int(fields[1]) if len(fields) > 1 else 100
            targets[fields[0]] = max(weight, targets.get(fields[0], 0))
    path.write_text(''.join(f'{name} {weight}\n' for name, weight in sorted(targets.items())), encoding="utf-8")


def opt_callgraph(args, binary):
    print(f"({STEP}) Constructing CG for {binary}..")
    dot_files = args.temporary_directory / DOT_DIR_NAME
    prefix = dot_files / f"{binary.name}"
    cmd = ["opt", "-dot-callgraph", f"{binary}",
           "-callgraph-dot-filename-prefix", prefix,
           "-o", "/dev/null"]
    log_p = args.temporary_directory / f"step{STEP}.log"
    with log_p.open("w") as f:
        f.write("$ " + " ".join(str(c) for c in cmd) + "\n")
        f.flush()
        try:
            subprocess.run(cmd, stderr=f, check=True, cwd=dot_files)
        except subprocess.CalledProcessError:
            abort(args)


def construct_callgraph(args, binaries):
    fuzzer = args.fuzzer_name
    dot_files = args.temporary_directory / DOT_DIR_NAME
    callgraph_out = dot_files / CALLGRAPH_NAME

    if fuzzer:
        tmp = next(args.binaries_directory.glob(f"{fuzzer.name}.0.0.*.bc"))
        binaries = [tmp]

    for binary in binaries:
        opt_callgraph(args, binary)
        temp = dot_files / f"{binary.name}.callgraph.temp.dot"
        callgraph = dot_files / f"{binary.name}.callgraph.dot"
        callgraph.replace(temp)     # return only works with py >= 3.8 :(
        remove_repeated_lines(temp, callgraph)
        temp.unlink()

    # The goal is to have one file called "callgraph.dot"
    if fuzzer:
        cg = dot_files / f"{binary.name}.callgraph.dot"
        cg.replace(callgraph_out)
    else:
        callgraphs = dot_files.glob("*.callgraph.dot")
        merge_callgraphs(callgraphs, callgraph_out)
    next_step(args)


def exec_distance_prog(dot, targets, out, names, cg_distance=None,
                       cg_callsites=None, py_version=False, log_p=None):
    """
    Args:
        dot: Path to dot-file representing the graph.
        targets: Path to file specifying Target nodes.
        out: Path to output file containing distance for each node.
        names: Path to file containing name for each node.
        cg_distance: Path to file containing call-graph distance.
        cg_callsites: Path to file containing mapping between basic blocks and
            called functions.
        py_version: If true, the python version is used.
    """
    cmd = [sys.executable, DIST_PY] if py_version else [DIST_BIN]
    cmd += [
           "-d", dot,
           "-t", targets,
           "-o", out,
           "-n", names]
    if cg_distance is not None and cg_callsites is not None:
        cmd.extend(["-c", cg_distance,
                    "-s", cg_callsites])
    pipe = subprocess.PIPE
    r = subprocess.run(cmd, stdout=pipe, stderr=pipe)
    if log_p is not None:
        _log_line(log_p, f"$ {shlex.join(str(item) for item in cmd)}\n"
                  + r.stdout.decode(errors="replace") + r.stderr.decode(errors="replace"))
    r.check_returncode()
    return r


def dd_cleanup(cfg):
    # Normalize LLVM's record labels directly; paths never enter a shell.
    text = cfg.read_text(encoding="utf-8")
    text = "".join(dict.fromkeys(text.splitlines(keepends=True)))
    text = re.sub(r'\[."]', '', text.replace('\\"', ''))
    text = re.sub(r'(?m)^(\s*[0-9a-zA-Z_]*):[a-zA-Z0-9]*( -> )', r'\1\2', text)
    cfg.write_text(text, encoding="utf-8")


def merge_distance_files(distances, output):
    # Merge only files produced by this run, never leftover CFG results.
    temporary = output.with_suffix(output.suffix + ".tmp")
    try:
        with temporary.open('w', encoding="utf-8") as stream:
            for dist in sorted(distances):
                stream.write(dist.read_text(encoding="utf-8"))
        if not temporary.stat().st_size:
            raise ValueError("No reachable target distances were generated; check targets and debug locations.")
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)


def calculate_callgraph_distance(args):
    print(f"({STEP}) Computing distance for callgraph")
    metadata = args.temporary_directory
    output = metadata / "callgraph.distance.txt"
    output.unlink(missing_ok=True)
    log_p = metadata / f"step{STEP}.log"
    try:
        exec_distance_prog(metadata / DOT_DIR_NAME / CALLGRAPH_NAME,
                           metadata / "Ftargets.txt", output, metadata / "Fnames.txt",
                           py_version=args.python_only, log_p=log_p)
    except subprocess.CalledProcessError:
        abort(args)
    if not output.exists() or not output.stat().st_size:
        _log_line(log_p, "No call-graph distances were generated; check the target locations.")
        abort(args)
    next_step(args)


def calculate_cfg_distance(args, cfg, callgraph_functions):
    metadata = args.temporary_directory
    log_p = metadata / f"step{STEP}.log"
    if cfg.stat().st_size == 0:
        _log_line(log_p, f"Skip empty CFG: {cfg}")
        return None
    dd_cleanup(cfg)
    name = cfg.name[len("cfg."):-len(".dot")]
    if name not in callgraph_functions:
        _log_line(log_p, f"Skip CFG not in callgraph: {cfg}")
        return None
    output = cfg.parent / (name + ".distances.txt")
    output.unlink(missing_ok=True)
    exec_distance_prog(cfg, metadata / "BBtargets.txt", output, metadata / "BBnames.txt",
                       metadata / "callgraph.distance.txt", metadata / "BBcalls.txt",
                       py_version=args.python_only, log_p=log_p)
    return output if output.exists() else None


def calculating_distances(args):
    import networkx as nx
    dot_files = args.temporary_directory / DOT_DIR_NAME
    callgraph = dot_files / CALLGRAPH_NAME
    if STEP == 1:
        calculate_callgraph_distance(args)
    graph = nx.drawing.nx_pydot.read_dot(callgraph)
    functions = {data['label'].strip('"{}') for _, data in graph.nodes(data=True) if 'label' in data}
    print(f"({STEP}) Computing distance for control-flow graphs (this might "
          "take a while)")
    try:
        with ThreadPoolExecutor(max_workers=mp.cpu_count()) as executor:
            results = list(executor.map(lambda cfg: calculate_cfg_distance(args, cfg, functions),
                                        sorted(dot_files.glob("cfg.*.dot"))))
    except subprocess.CalledProcessError:
        abort(args)

    print(f"({STEP}) Done computing distance for CFG")
    merge_distance_files(
            [result for result in results if result is not None],
            args.temporary_directory / "distance.cfg.txt")
    next_step(args)


def done(args):
    fn = args.temporary_directory / STATE_FN
    fn.unlink()
    print(f"""
----------[DONE]----------

Now, you may wish to compile your sources with
CC={shlex.quote(str(PROJ_ROOT / 'instrument/dynfuzz-clang'))}
CXX={shlex.quote(str(PROJ_ROOT / 'instrument/dynfuzz-clang++'))}
Distance configuration: {args.temporary_directory / 'distance.cfg.txt'}
Pass this file to the compiler wrapper with -distance=/absolute/path/distance.cfg.txt.

--------------------------
""")


# -- Argparse --
def is_path_to_dir(path):
    """Returns Path object when path is an existing directory"""
    p = Path(path).resolve()
    if not p.exists():
        raise ArgTypeErr("path doesn't exist")
    if not p.is_dir():
        raise ArgTypeErr("not a directory")
    return p
# ----


def main():
    global STEP
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binaries_directory", metavar="binaries-directory",
                        type=is_path_to_dir,
                        help="Directory where binaries of 'subject' are "
                             "located")
    parser.add_argument("temporary_directory", metavar="temporary-directory",
                        type=is_path_to_dir,
                        help="Directory where dot files and target files are "
                             "located")
    parser.add_argument("fuzzer_name", metavar="fuzzer-name",
                        nargs='?',
                        help="Name of fuzzer binary")
    parser.add_argument("-p" ,"--python-only",
                        action="store_true",
                        default=False,
                        help="Use the python version for distance calculation")
    args = parser.parse_args()

    for name in ["BBtargets.txt", "BBnames.txt", "BBcalls.txt", "Ftargets.txt", "Fnames.txt"]:
        if not (args.temporary_directory / name).is_file():
            parser.error(f"Missing preprocessing metadata: {args.temporary_directory / name}")
    if not (args.temporary_directory / DOT_DIR_NAME).is_dir():
        parser.error(f"Missing CFG directory: {args.temporary_directory / DOT_DIR_NAME}")
    if not args.python_only and not DIST_BIN.is_file():
        parser.error("Native distance calculator is not built. Run ./build.sh or use --python-only.")

    # Additional sanity checks
    binaries = list(args.binaries_directory.glob("*.0.0.*.bc"))
    if len(binaries) == 0:
        parser.error("Couldn't find any binaries in folder "
                     f"{args.binaries_directory}.")
    if args.fuzzer_name:
        tmp = args.binaries_directory.glob(f"{args.fuzzer_name}.0.0.*.bc")
        args.fuzzer_name = args.binaries_directory / args.fuzzer_name
        if not args.fuzzer_name.exists() or args.fuzzer_name.is_dir():
            parser.error(f"Couldn't find {args.fuzzer_name}.")
        if len(list(tmp)) == 0:
            parser.error(f"Couldn't find bytecode for fuzzer {args.fuzzer_name} "
                         f"in folder {args.binaries_directory}.")

    try:
        STEP = get_resume(args)
        if STEP not in {0, 1, 2, 3}:
            raise ValueError(f"Invalid resume step: {STEP}; use a fresh metadata directory.")
        if STEP == 3:
            output = args.temporary_directory / "distance.cfg.txt"
            if not output.is_file() or not output.stat().st_size:
                raise ValueError("Completed resume state has no distance output; use fresh metadata.")
        else:
            normalize_metadata(args.temporary_directory)
            if not STEP:
                construct_callgraph(args, binaries)
            calculating_distances(args)
        done(args)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
