#!/usr/bin/env python3
"""
DynFuz Vulnerability Weight Calculator
Compute M, C, and W_final from vulnerability_report.json and write json/weight.json.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Any
from datetime import datetime


def calculate_m(factors: Dict[str, int]) -> int:
    """
    Calculate the base score M (estimated probability).
    M_ov = floor((35*f_ctrl + 30*f_size + 15*f_check + 10*f_path + 10*f_sink + 50) / 100)
    """
    f_ctrl = factors.get("f_ctrl", 0)
    f_size = factors.get("f_size", 0)
    f_check = factors.get("f_check", 0)
    f_path = factors.get("f_path", 0)
    f_sink = factors.get("f_sink", 0)

    m_ov = (35 * f_ctrl + 30 * f_size + 15 * f_check +
            10 * f_path + 10 * f_sink + 50) // 100
    return m_ov


def calculate_c(factors: Dict[str, int]) -> int:
    """
    Calculate confidence C (estimated reliability of the AI assessment).
    C = floor((40*h_df + 30*h_type + 30*h_call + 50) / 100)
    """
    h_df = factors.get("h_df", 0)
    h_type = factors.get("h_type", 0)
    h_call = factors.get("h_call", 0)

    c = (40 * h_df + 30 * h_type + 30 * h_call + 50) // 100
    return c


def calculate_w_final(m: int, c: int) -> int:
    """
    Calculate the final weight W_final.
    P_est = M / 100
    P_base = 0.05
    P_final = (C/100) * P_est + (1 - C/100) * P_base
    W_final = floor(100 * P_final + 0.5)
    """
    p_est = m / 100.0
    p_base = 0.05
    p_final = (c / 100.0) * p_est + (1 - c / 100.0) * p_base
    w_final = int(100 * p_final + 0.5)
    return w_final


def process_vulnerability(vuln: Dict[str, Any], index: int) -> Dict[str, Any]:
    """Extract selected fields from one finding and calculate M, C, and W."""
    factors = vuln.get("factors", {})

    # Calculate each score.
    m = calculate_m(factors)
    c = calculate_c(factors)
    w_final = calculate_w_final(m, c)

    # Retain file_path, vulnerability_line, factors, and the calculated M, C, W values.
    result = {
        "id": index,
        "file_path": vuln.get("file_path"),
        "vulnerability_line": vuln.get("vulnerability_line"),
        "factors": factors,
        "M": m,
        "C": c,
        "W": w_final
    }

    return result


def main():
    parser = argparse.ArgumentParser(
        description="DynFuzz weight calculator: compute M, C, W and save json/weight.json",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python vuln_weight_calculator.py -d workspace_1
    python dynfuz_scorer.py -d ./workspace_1
        """
    )
    parser.add_argument(
        "-d", "--directory",
        required=True,
        help="Workspace directory containing json/vulnerability_report.json"
    )
    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Pretty-print JSON with indentation"
    )
    parser.add_argument(
        "--stdout",
        action="store_true",
        help="Also write the output to standard output"
    )

    args = parser.parse_args()

    # Validate the path.
    workspace_path = Path(args.directory)
    if not workspace_path.exists():
        print(f"Error: path does not exist: {workspace_path}", file=sys.stderr)
        sys.exit(1)

    if not workspace_path.is_dir():
        print(f"Error: not a directory: {workspace_path}", file=sys.stderr)
        sys.exit(1)

    # Construct file paths.
    json_dir = workspace_path / "json"
    report_path = json_dir / "vulnerability_report.json"
    output_path = json_dir / "weight.json"

    # Check the input file.
    if not report_path.exists():
        print(f"Error: report file not found: {report_path}", file=sys.stderr)
        print(f"Ensure {args.directory}/json/vulnerability_report.json exists", file=sys.stderr)
        sys.exit(1)

    # Ensure the json directory exists.
    json_dir.mkdir(parents=True, exist_ok=True)

    # Read vulnerability_report.json.
    try:
        with open(report_path, 'r', encoding='utf-8') as f:
            report_data = json.load(f)
    except json.JSONDecodeError as e:
        print(f"Error: JSON parsing failed: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Error: failed to read file: {e}", file=sys.stderr)
        sys.exit(1)

    # Extract the list of findings.
    vulnerabilities = report_data.get("vulnerabilities", [])

    if not vulnerabilities:
        print("Warning: no findings found", file=sys.stderr)

    # Process each finding.
    processed_vulns = []
    for idx, vuln in enumerate(vulnerabilities, start=1):
        processed_vuln = process_vulnerability(vuln, idx)
        processed_vulns.append(processed_vuln)

    # Sort by W in descending order.
    processed_vulns.sort(key=lambda x: x["W"], reverse=True)

    # Reassign sequence numbers.
    for idx, vuln in enumerate(processed_vulns, start=1):
        vuln["id"] = idx

    # Construct the output object.
    output_data = {
        "metadata": {
            "generated_at": datetime.now().isoformat(),
            "source_report": str(report_path.absolute()),
            "total_vulnerabilities": len(processed_vulns),
            "calculation_formula": {
                "M": "floor((35*f_ctrl + 30*f_size + 15*f_check + 10*f_path + 10*f_sink + 50)/100)",
                "C": "floor((40*h_df + 30*h_type + 30*h_call + 50)/100)",
                "W": "floor(100 * ((C/100)*(M/100) + (1-C/100)*0.05) + 0.5)"
            }
        },
        "vulnerabilities": processed_vulns
    }

    # Serialize JSON.
    indent = 2 if args.pretty else None
    json_output = json.dumps(output_data, ensure_ascii=False, indent=indent)

    # Save weight.json.
    try:
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(json_output)
        print(f"Weight calculation completed; saved to: {output_path}", file=sys.stderr)
        print(f"  Processed {len(processed_vulns)} findings", file=sys.stderr)
    except Exception as e:
        print(f"Error: failed to write file: {e}", file=sys.stderr)
        sys.exit(1)

    # Also write to stdout when requested.
    if args.stdout:
        print(json_output)

if __name__ == "__main__":
    main()
