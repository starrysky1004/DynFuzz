import json
import os
import argparse
import re
from pathlib import Path
from typing import Dict, List, Tuple

def load_json_functions(json_dir: str) -> Tuple[Dict[str, str], Dict[str, str], List[str]]:
    """
    Load three JSON configuration files and return three function categories.

    Args:
        json_dir: Directory containing the JSON configuration files.

    Returns:
        tuple: (input_funcs dictionary, memop_funcs dictionary, cmp_funcs list).
    """
    input_funcs = {}  # {function_name: risk_level}
    memop_funcs = {}  # {function_name: risk_level}
    cmp_funcs = []    # [function_name, ...]

    # Process input_funcs.json.
    input_path = os.path.join(json_dir, "input_funcs.json")
    if os.path.exists(input_path):
        with open(input_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            for func in data.get("input_functions", []):
                func_name = func.get("name")
                danger_level = func.get("danger_level", "none")
                if func_name:
                    input_funcs[func_name] = danger_level

    # Process memop_funcs.json.
    memop_path = os.path.join(json_dir, "memop_funcs.json")
    if os.path.exists(memop_path):
        with open(memop_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            # Assume the same structure as input_funcs.json.
            for func in data.get("memop_functions", []):
                func_name = func.get("name")
                danger_level = func.get("danger_level", "none")
                if func_name:
                    memop_funcs[func_name] = danger_level

    # Process cmp_funcs.json.
    cmp_path = os.path.join(json_dir, "cmp_funcs.json")
    if os.path.exists(cmp_path):
        with open(cmp_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            for func_name in data.get("compare_functions", []):
                if func_name:
                    cmp_funcs.append(func_name)

    return input_funcs, memop_funcs, cmp_funcs

def remove_comments(code: str) -> str:
    """
    Remove single-line and multiline comments from C source.

    Args:
        code: Original C source string.

    Returns:
        Source string with comments removed.
    """
    # Preserve strings, source columns, and newlines while blanking comments.
    pattern = r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|/\*.*?\*/|//[^\n]*'
    def blank_comment(match):
        text = match.group()
        if text.startswith(('/',)):
            return ''.join('\n' if char == '\n' else ' ' for char in text)
        return text
    return re.sub(pattern, blank_comment, code, flags=re.DOTALL)

def scan_single_file(file_path: str, root_dir: str, input_funcs: Dict[str, str],
                     memop_funcs: Dict[str, str], cmp_funcs: List[str]) -> Tuple[List[Dict], List[Dict], List[Dict]]:
    """
    Scan a C/H file, excluding comments; return function matches by type and relative path.

    Args:
        file_path: Full path to the file to scan.
        root_dir: Root directory used to calculate relative paths.
        input_funcs: Dictionary of input functions.
        memop_funcs: Dictionary of memory-operation functions.
        cmp_funcs: List of comparison functions.

    Returns:
        tuple: (input matches, memory-operation matches, comparison matches).
    """
    input_results = []
    memop_results = []
    cmp_results = []

    # Normalize relative paths to use / across platforms.
    rel_path = os.path.relpath(file_path, root_dir).replace(os.sep, '/')

    if not os.path.exists(file_path):
        print(f"Warning: file does not exist: {file_path}; skipping")
        return input_results, memop_results, cmp_results

    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            original_lines = f.readlines()

        # Remove comments before scanning.
        original_code = ''.join(original_lines)
        code_without_comments = remove_comments(original_code)
        clean_lines = code_without_comments.splitlines()

        # Search each line for function names, retaining line numbers.
        for line_num, (_, clean_line) in enumerate(zip(original_lines, clean_lines), 1):
            clean_content = clean_line.strip()
            if not clean_content:
                continue

            # Check input functions.
            for func_name, danger_level in input_funcs.items():
                pattern = r'\b' + re.escape(func_name) + r'\b'
                if re.search(pattern, clean_content):
                    # Record each file, line, and function combination only once.
                    if not any(r["function_name"] == func_name and r["line"] == line_num and r["file_path"] == rel_path for r in input_results):
                        input_results.append({
                            "function_name": func_name,
                            "danger_level": danger_level,
                            "file_path": rel_path,
                            "line": line_num
                        })

            # Check memory-operation functions.
            for func_name, danger_level in memop_funcs.items():
                pattern = r'\b' + re.escape(func_name) + r'\b'
                if re.search(pattern, clean_content):
                    if not any(r["function_name"] == func_name and r["line"] == line_num and r["file_path"] == rel_path for r in memop_results):
                        memop_results.append({
                            "function_name": func_name,
                            "danger_level": danger_level,
                            "file_path": rel_path,
                            "line": line_num
                        })

            # Check comparison functions.
            for func_name in cmp_funcs:
                pattern = r'\b' + re.escape(func_name) + r'\b'
                if re.search(pattern, clean_content):
                    if not any(r["function_name"] == func_name and r["line"] == line_num and r["file_path"] == rel_path for r in cmp_results):
                        cmp_results.append({
                            "function_name": func_name,
                            "danger_level": "none",
                            "file_path": rel_path,
                            "line": line_num
                        })

    except Exception as e:
        print(f"Error reading {file_path}: {str(e)}; skipping file")

    return input_results, memop_results, cmp_results

def find_all_source_files(root_dir: str) -> List[str]:
    """
    Recursively collect all .c and .h files under the root directory.

    Args:
        root_dir: Path to the root directory.

    Returns:
        List of full paths to matching files.
    """
    source_files = []
    # os.walk recursively traverses subdirectories under root_dir.
    # root: current directory path.
    # dirs: subdirectories in the current directory.
    # files: files in the current directory.
    for root, dirs, files in os.walk(root_dir):
        # Display traversal progress.
        print(f"Scanning directory: {root} ({len(dirs)} subdirectories, {len(files)} files)")
        for file in files:
            # Select only .c and .h files.
            if file.lower().endswith(('.c', '.h')):  # Include uppercase extensions such as .C/.H.
                full_path = os.path.abspath(os.path.join(root, file))
                source_files.append(full_path)
    return source_files

def main():
    """Command-line entry point."""
    # Configure command-line arguments.
    parser = argparse.ArgumentParser(description='Recursively scan C/H files for configured function names and generate a JSON report')
    parser.add_argument('-d', '--dir', required=True, help='Root directory to scan recursively; save results to json/func.json under this directory')
    parser.add_argument('-j', '--jsondir', default=str(Path(__file__).resolve().parent.parent / 'json'),
                        help='JSON function configuration directory (default: bundled json directory)')

    args = parser.parse_args()

    # Validate the root directory.
    if not os.path.isdir(args.dir):
        print(f"Error: {args.dir} does not exist or is not a valid directory")
        return

    # 1. Load configured function names.
    print("\nLoading JSON configuration files...")
    input_funcs, memop_funcs, cmp_funcs = load_json_functions(args.jsondir)
    print(f"Loaded input functions: {len(input_funcs)}, memory-operation functions: {len(memop_funcs)}, comparison functions: {len(cmp_funcs)}")

    # 2. Recursively locate all .c/.h files.
    print(f"\nRecursively scanning subdirectories under {args.dir}...")
    source_files = find_all_source_files(args.dir)
    print(f"Traversal completed: found {len(source_files)} .c/.h files")

    if not source_files:
        print("Warning: no .c/.h files found")
        final_output = {"input_funcs": [], "memop_funcs": [], "cmp_funcs": []}
    else:
        # 3. Scan every file.
        print("\nScanning files...")
        total_input = []
        total_memop = []
        total_cmp = []

        for idx, file_path in enumerate(source_files, 1):
            print(f"[{idx}/{len(source_files)}] Scanning: {file_path}")
            input_res, memop_res, cmp_res = scan_single_file(file_path, args.dir, input_funcs, memop_funcs, cmp_funcs)

            # Merge the results.
            total_input.extend(input_res)
            total_memop.extend(memop_res)
            total_cmp.extend(cmp_res)

        # 4. Build the final JSON object.
        final_output = {
            "input_funcs": total_input,
            "memop_funcs": total_memop,
            "cmp_funcs": total_cmp
        }

    # 5. Write the output into the workspace json subdirectory.
    try:
        # Create the json directory under the selected workspace.
        json_folder = os.path.join(args.dir, 'json')
        os.makedirs(json_folder, exist_ok=True)

        # Use the fixed output filename func.json.
        output_path = os.path.join(json_folder, 'func.json')

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(final_output, f, ensure_ascii=False, indent=4)
        print(f"\nScan completed; results saved to: {output_path}")
        print(f"Matches: input={len(final_output['input_funcs'])}, memory-operation={len(final_output['memop_funcs'])}, comparison={len(final_output['cmp_funcs'])}")
    except Exception as e:
        print(f"Error writing output: {str(e)}")

if __name__ == "__main__":
    main()
