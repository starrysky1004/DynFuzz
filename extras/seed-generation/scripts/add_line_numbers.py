#!/usr/bin/env python3
"""
Generate numbered C/H files for source analysis.
Format: NNNN | <source line>.
NNNN is a four-character line number, left-aligned and padded with spaces.
"""

import os
import sys
import argparse


def add_line_numbers_to_file(input_file, output_file=None, line_width=4):
    """
    Add line numbers to a file.

    Args:
        input_file: Path to the input file.
        output_file: Output path; defaults to the input path with a .numbered suffix.
        line_width: Width of the line-number field.
    """
    if not os.path.exists(input_file):
        print(f"Error: file does not exist: {input_file}")
        return False

    if output_file is None:
        output_file = input_file + ".numbered"

    try:
        with open(input_file, 'r', encoding='utf-8', errors='ignore') as f:
            lines = f.readlines()

        with open(output_file, 'w', encoding='utf-8') as f:
            for line_num, line_content in enumerate(lines, start=1):
                # Remove the trailing newline retained by readlines.
                line_content = line_content.rstrip('\n\r')
                # Format: line number | source code.
                formatted_line = f"{line_num:>{line_width}} | {line_content}\n"
                f.write(formatted_line)

        print(f"Generated: {output_file}")
        print(f"   Total: {len(lines)} lines")
        return True

    except Exception as e:
        print(f"Error: {e}")
        return False


def add_line_numbers_to_directory(src_dir, output_dir, extensions=('.c', '.h')):
    """
    Add line numbers to all C/H files in a directory.

    Args:
        src_dir: Source directory.
        output_dir: Output directory.
        extensions: File extensions to process.
    """
    if not os.path.exists(src_dir):
        print(f"Error: directory does not exist: {src_dir}")
        return False

    os.makedirs(output_dir, exist_ok=True)

    processed_count = 0
    for root, dirs, files in os.walk(src_dir):
        for file in files:
            if any(file.endswith(ext) for ext in extensions):
                src_file = os.path.join(root, file)
                # Preserve the relative directory structure.
                rel_path = os.path.relpath(src_file, src_dir)
                out_file = os.path.join(output_dir, rel_path + ".numbered")

                # Create the output directory.
                os.makedirs(os.path.dirname(out_file), exist_ok=True)

                if add_line_numbers_to_file(src_file, out_file):
                    processed_count += 1

    print(f"\nProcessed {processed_count} files")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Add line numbers to C/H files')
    parser.add_argument('input', help='Input file or directory')
    parser.add_argument('-o', '--output', help='Output file or directory (optional)')
    parser.add_argument('-d', '--directory-mode', action='store_true',
                       help='Directory mode: process all C/H files in the directory')

    args = parser.parse_args()

    if args.directory_mode:
        output_dir = args.output or (args.input + ".numbered")
        add_line_numbers_to_directory(args.input, output_dir)
    else:
        add_line_numbers_to_file(args.input, args.output)
