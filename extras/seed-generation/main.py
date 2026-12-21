import os
import shutil
import re
import subprocess
import sys
from pathlib import Path
from anthropic import Anthropic


def invoke_vuln_analyzer(workspace_dir, agent_prompt_path=str(Path(__file__).resolve().parent / "agents" / "code-vuln-analyzer.md")):
    """
    Run the code-vuln-analyzer agent on the workspace source.

    Args:
        workspace_dir: Path to the workspace directory.
        agent_prompt_path: Path to the agent prompt file.

    Returns:
        The response from Claude.
    """
    # Read the agent prompt.
    with open(agent_prompt_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Parse Markdown, skipping YAML frontmatter.
    lines = content.split('\n')
    in_frontmatter = False
    prompt_lines = []

    for i, line in enumerate(lines):
        if i == 0 and line.strip() == '---':
            in_frontmatter = True
            continue
        if in_frontmatter and line.strip() == '---':
            in_frontmatter = False
            continue
        if not in_frontmatter:
            prompt_lines.append(line)

    system_prompt = '\n'.join(prompt_lines).strip()

    # Initialize the Anthropic client.
    client = Anthropic()

    # Read func.json.
    import json
    func_json_path = os.path.join(workspace_dir, "json", "func.json")
    with open(func_json_path, 'r', encoding='utf-8') as f:
        func_data = json.load(f)

    # Read all source files.
    src_dir = os.path.join(workspace_dir, "src")

    # Generate source files with line numbers.
    print("Generating numbered source files...")
    numbered_src_dir = os.path.join(workspace_dir, "src_numbered")
    os.makedirs(numbered_src_dir, exist_ok=True)

    # Run add_line_numbers.py.
    add_line_numbers_script = str(Path(__file__).resolve().parent / "scripts" / "add_line_numbers.py")
    if os.path.exists(add_line_numbers_script):
        result = subprocess.run(
            [sys.executable, add_line_numbers_script, src_dir, "-o", numbered_src_dir, "-d"],
            capture_output=True,
            text=True
        )
        if result.returncode != 0:
            print(f"Warning: failed to generate numbered source files: {result.stderr}")

    # Read the numbered source files.
    source_files = {}
    for root, dirs, files in os.walk(numbered_src_dir):
        for file in files:
            if file.endswith(('.c.numbered', '.h.numbered')):
                file_path = os.path.join(root, file)
                rel_path = os.path.relpath(file_path, numbered_src_dir)
                # Remove the .numbered suffix for the relative path.
                rel_path_clean = rel_path.removesuffix('.numbered')
                try:
                    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                        source_files[rel_path_clean] = f.read()
                except Exception as e:
                    print(f"Warning: cannot read file {rel_path}: {e}")

    # Build the user message with numbered source code.
    source_code_section = "\n\n".join([
        f"=== {path} ===\n{content}"
        for path, content in source_files.items()
    ])

    user_message = f"""Please perform a comprehensive security vulnerability analysis of this C codebase.

IMPORTANT: The source code below is displayed WITH LINE NUMBERS in the format: NNNN | <code>
The line numbers you see (NNNN) are the EXACT line numbers in the actual source file.
Report vulnerabilities using EXACTLY these line numbers as you see them.

IMPORTANT: Focus on analyzing the actual source code. The func.json data below is OPTIONAL guidance only - do NOT let it limit your analysis. If func.json has empty arrays, proceed with a thorough code scan anyway.

## func.json Data (for reference):
```json
{json.dumps(func_data, indent=2)}
```

## Source Code Files (with line numbers):
{source_code_section}

## Analysis Instructions:
1. **Scan the source code THOROUGHLY** for ALL security vulnerabilities regardless of func.json content
2. **Identify all dangerous patterns**:
   - Buffer operations: strcpy, strcat, sprintf, fread, memcpy, etc.
   - Pointer operations: direct dereferences like *(ptr), array access
   - Intentional crashes: *(volatile int *)0, crash_now(), abort(), assert()
   - Unchecked memory access and size mismatches
   - Off-by-one errors and boundary violations
3. **Trace data flows** from input sources to dangerous sinks
4. **Report all findings** where M >= 30, including intentional crash points reachable from input
5. **Use visible line numbers**: Report the exact line numbers you see in the "NNNN | code" format above

OUTPUT REQUIREMENTS:
===================
You MUST output your findings as a JSON object following this exact structure:

```json
{{
  "metadata": {{
    "analysis_date": "2026-03-28",
    "total_vulnerabilities": 2,
    "severity_distribution": {{
      "critical": 1,
      "high": 1,
      "medium": 0
    }}
  }},
  "vulnerabilities": [
    {{
      "file_path": "src/file.c",
      "vulnerability_line": 9,
      "func_name": "crash_now",
      "factors": {{
        "f_check": 100,
        "f_path": 100,
        "f_sink": 100,
        "f_ctrl": 100,
        "f_size": 100,
        "h_df": 100,
        "h_type": 100,
        "h_call": 100
      }},
      "reason": "Direct NULL pointer dereference. Writing to address 0 causes immediate crash if reachable from input. Function is called via hit_rN functions when input matches specific byte sequences.",
      "call_chain": "main() -> real_0/real_1/... -> hit_rN() -> crash_now()"
    }}
  ]
}}
```

CRITICAL REQUIREMENTS:
- Analyze the source code actively and independently
- Do NOT let empty func.json arrays prevent you from finding vulnerabilities
- Report intentional crashes and all reachable dangerous operations
- Every vulnerability MUST include: file_path, vulnerability_line (actual line), func_name, factors, reason, call_chain
- The "vulnerability_line" field MUST show the exact line number as displayed in the source code (NNNN from "NNNN | code")
- DO NOT include a "line" field in JSON
- factors object MUST include all 8 fields: f_check, f_path, f_sink, f_ctrl, f_size, h_df, h_type, h_call
- h_df, h_type, h_call represent YOUR CONFIDENCE in the analysis, not severity
- Only include vulnerabilities with M >= 30 (calculate M but don't output it)
- Put JSON inside ```json code block
- Ensure valid JSON syntax
- CRITICAL: Report line numbers EXACTLY as you see them in the source code display above - do NOT modify or calculate"""

    print(f"\nRunning code-vuln-analyzer...")
    print(f"Workspace: {workspace_dir}")

    # Call the Claude API.
    message = client.messages.create(
        model=os.environ.get("ANTHROPIC_MODEL", "claude-opus-4-6"),
        max_tokens=8192,
        system=system_prompt,
        messages=[
            {
                "role": "user",
                "content": user_message
            }
        ]
    )

    # Handle ThinkingBlock and TextBlock response content.
    response_text = ""
    for block in message.content:
        if hasattr(block, 'text'):
            response_text += block.text

    print(f"\nAgent analysis completed.")
    print(f"\n{'='*80}")
    print("Analysis results:")
    print(f"{'='*80}")
    print(response_text)
    print(f"{'='*80}\n")

    # Extract JSON from the response.
    json_content = extract_json_from_response(response_text)

    if json_content:
        try:
            # Parse JSON.
            import json
            vuln_data = json.loads(json_content)

            # Check func_name against the reported source file and line.
            print("\nValidating reported findings...")
            vuln_data = validate_vulnerabilities(vuln_data, workspace_dir)

            # Save JSON in the json directory.
            json_dir = os.path.join(workspace_dir, "json")
            os.makedirs(json_dir, exist_ok=True)
            json_path = os.path.join(json_dir, "vulnerability_report.json")

            with open(json_path, 'w', encoding='utf-8') as f:
                json.dump(vuln_data, f, indent=2, ensure_ascii=False)

            vuln_count = len(vuln_data.get('vulnerabilities', []))
            print(f"✅ Report saved to: {json_path}")
            print(f"📊 Reported {vuln_count} findings")

            # Display summary statistics.
            metadata = vuln_data.get('metadata', {})
            severity_dist = metadata.get('severity_distribution', {})
            if severity_dist:
                print(f"\nSeverity distribution:")
                print(f"  🔴 Critical (M≥90): {severity_dist.get('critical', 0)} items")
                print(f"  🟠 High (70≤M<90): {severity_dist.get('high', 0)} items")
                print(f"  🟡 Medium (30≤M<70): {severity_dist.get('medium', 0)} items")

        except json.JSONDecodeError as e:
            print(f"❌ JSON parse error: {e}")
            print(f"JSON content:\n{json_content[:500]}...")
    else:
        print("⚠️  Warning: no JSON content found in response")
        print(f"Response content:\n{response_text[:1000]}...")

    return response_text


def validate_vulnerabilities(vuln_data, workspace_dir, file_line_offsets=None):
    """
    Validate vulnerability_line in each reported finding.
    Numbered source files make basic-block start calculations unnecessary here.

    Args:
        vuln_data: Dictionary of reported findings.
        workspace_dir: Path to the workspace directory.
        file_line_offsets: Unused; retained for compatibility.

    Returns:
        The dictionary after invalid records have been removed.
    """
    import re

    vulnerabilities = vuln_data.get('vulnerabilities', [])
    valid_vulnerabilities = []
    removed_count = 0

    for vuln in vulnerabilities:
        file_path = vuln.get('file_path', '')
        vulnerability_line = vuln.get('vulnerability_line', 0)
        func_name = vuln.get('func_name', '')
        call_chain = vuln.get('call_chain', '')

        # Build the full path relative to src.
        source_root = (Path(workspace_dir) / 'src').resolve()
        relative_path = Path(file_path)
        if relative_path.parts[:1] == ('src',):
            relative_path = Path(*relative_path.parts[1:])
        full_file_path = (source_root / relative_path).resolve()
        if relative_path.is_absolute() or not full_file_path.is_relative_to(source_root):
            print(f"  Warning: source path escapes workspace: {file_path}; removing finding")
            removed_count += 1
            continue

        # Check that the file exists.
        if not os.path.exists(full_file_path):
            print(f"  ⚠️  File does not exist: {file_path}; removing finding")
            removed_count += 1
            continue

        try:
            with open(full_file_path, 'r', encoding='utf-8', errors='ignore') as f:
                lines = f.readlines()

            # Validate the line number.
            if vulnerability_line < 1 or vulnerability_line > len(lines):
                print(f"  ⚠️  Line number out of range: {file_path}:{vulnerability_line}; removing finding")
                removed_count += 1
                continue

            # Check for func_name or a call_chain function on the reported line.
            target_line_content = lines[vulnerability_line - 1]
            found_match = False

            # Check func_name directly.
            if func_name in target_line_content:
                found_match = True
            else:
                # Extract function names from call_chain.
                if call_chain:
                    func_names_in_chain = re.findall(r'(\w+)\s*\(', call_chain)
                    for chain_func in func_names_in_chain:
                        if chain_func not in ['main', 'fread', 'read', 'scanf']:
                            if chain_func in target_line_content:
                                found_match = True
                                break

            if not found_match:
                # Search within five lines of the reported location.
                found_at_line = None
                for offset in range(-5, 6):
                    check_line = vulnerability_line + offset
                    if 1 <= check_line <= len(lines):
                        check_content = lines[check_line - 1]
                        if func_name in check_content:
                            found_at_line = check_line
                            break
                        # Search call_chain functions.
                        if call_chain and not found_at_line:
                            func_names_in_chain = re.findall(r'(\w+)\s*\(', call_chain)
                            for chain_func in func_names_in_chain:
                                if chain_func not in ['main', 'fread', 'read', 'scanf']:
                                    if chain_func in check_content:
                                        found_at_line = check_line
                                        break

                if found_at_line:
                    print(f"  ⚠️  Imprecise line number: {file_path}:{vulnerability_line} → {found_at_line}")
                    vulnerability_line = found_at_line
                    vuln['vulnerability_line'] = found_at_line
                else:
                    print(f"  ⚠️  Cannot validate: {file_path}:{vulnerability_line} cannot find '{func_name}'; removing finding")
                    removed_count += 1
                    continue

            print(f"  ✅ Validation passed: {file_path}:{vulnerability_line}")
            valid_vulnerabilities.append(vuln)

        except Exception as e:
            print(f"  ⚠️  Error reading file: {file_path} - {e}; removing finding")
            removed_count += 1
            continue

    # Update the reported findings.
    vuln_data['vulnerabilities'] = valid_vulnerabilities

    # Update metadata.
    if removed_count > 0:
        print(f"\n✅ Validation complete: removed {removed_count} invalid findings")
        vuln_data['metadata']['total_vulnerabilities'] = len(valid_vulnerabilities)

        # Recalculate the severity distribution.
        severity_dist = {'critical': 0, 'high': 0, 'medium': 0}
        for vuln in valid_vulnerabilities:
            factors = vuln.get('factors', {})
            f_ctrl = factors.get('f_ctrl', 0)
            f_size = factors.get('f_size', 0)
            f_check = factors.get('f_check', 0)
            f_path = factors.get('f_path', 0)
            f_sink = factors.get('f_sink', 0)

            M = int((35 * f_ctrl + 30 * f_size + 15 * f_check + 10 * f_path + 10 * f_sink + 50) / 100)

            if M >= 90:
                severity_dist['critical'] += 1
            elif M >= 70:
                severity_dist['high'] += 1
            else:
                severity_dist['medium'] += 1

        vuln_data['metadata']['severity_distribution'] = severity_dist

    return vuln_data


def extract_json_from_response(response_text):
    """
    Extract JSON from the agent response.

    Args:
        response_text: Text returned by the agent.

    Returns:
        The JSON string, or None when it cannot be found.
    """
    import re
    import json as json_module

    # Look for JSON inside a Markdown code block.
    json_block_pattern = r'```(?:json)?\s*\n(.*?)\n```'
    match = re.search(json_block_pattern, response_text, re.DOTALL)

    if match:
        json_str = match.group(1).strip()
        try:
            json_module.loads(json_str)
            return json_str
        except:
            pass

    # Look for JSON inside a <write_file> element.
    write_file_pattern = r'<write_file>.*?<content>(.*?)</content>.*?</write_file>'
    match = re.search(write_file_pattern, response_text, re.DOTALL)

    if match:
        json_str = match.group(1).strip()
        try:
            json_module.loads(json_str)
            return json_str
        except:
            pass

    # Find a JSON object starting with { by counting matching braces.
    start_idx = response_text.find('{"metadata"')
    if start_idx == -1:
        start_idx = response_text.find('{')

    if start_idx != -1:
        brace_count = 0
        in_string = False
        escape_next = False

        for i in range(start_idx, len(response_text)):
            char = response_text[i]

            if escape_next:
                escape_next = False
                continue

            if char == '\\':
                escape_next = True
                continue

            if char == '"':
                in_string = not in_string
                continue

            if not in_string:
                if char == '{':
                    brace_count += 1
                elif char == '}':
                    brace_count -= 1
                    if brace_count == 0:
                        json_str = response_text[start_idx:i+1]
                        try:
                            json_module.loads(json_str)
                            return json_str
                        except:
                            pass
                        break

    return None


def extract_executable_name_from_build_sh(build_script_path):
    """
    Extract the executable name following -o in build.sh.

    Args:
        build_script_path: Path to build.sh.

    Returns:
        The executable name, or None when it cannot be found.
    """
    try:
        with open(build_script_path, 'r', encoding='utf-8') as f:
            content = f.read()

        # Use a regular expression to locate the filename following -o.
        # Match either -o filename or -o"filename".
        match = re.search(r'-o\s+(\S+)', content)
        if match:
            executable_name = match.group(1)
            # Remove surrounding quotes if present.
            executable_name = executable_name.strip('"\'')
            return executable_name
    except Exception as e:
        print(f"  ⚠️  Cannot parse build.sh: {e}")

    return None


def extract_source_and_target_from_build_sh(build_script_path):
    """
    Extract the source filename and executable name from build.sh.

    Args:
        build_script_path: Path to build.sh.

    Returns:
        A (source_file, target_executable) tuple, or (None, None) on failure.
    """
    try:
        with open(build_script_path, 'r', encoding='utf-8') as f:
            content = f.read()

        # Match the compilation command with a regular expression.
        # Example: gcc target.c -o target.
        # Match a .c filename and the filename following -o.
        source_match = re.search(r'(\w+\.c)', content)
        target_match = re.search(r'-o\s+(\S+)', content)

        source_file = source_match.group(1) if source_match else None
        target_file = target_match.group(1).strip('"\'') if target_match else None

        return source_file, target_file
    except Exception as e:
        print(f"  ⚠️  Cannot parse build.sh: {e}")

    return None, None


def find_basic_block_start(file_path, vulnerability_line):
    """
    Find the starting line of the basic block containing vulnerability_line.
    This heuristic treats the following constructs as block starts:
    - A function definition.
    - A loop statement (for, while, do).
    - A conditional statement (if, else, switch).
    - The end of the preceding block.

    Args:
        file_path: Path to the source file.
        vulnerability_line: One-based line number of the reported finding.

    Returns:
        The block start, or vulnerability_line when no start is found.
    """
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            lines = f.readlines()

        if vulnerability_line < 1 or vulnerability_line > len(lines):
            return vulnerability_line

        # Search upward from vulnerability_line for a block start.
        basic_block_start = vulnerability_line

        # Basic-block keywords and patterns.
        bb_keywords = [
            'for\\s*\\(',      # for loop
            'while\\s*\\(',    # while loop
            'do\\s*\\{',       # do-while loop
            'if\\s*\\(',       # if condition
            'else\\s*\\{',     # else block
            'else\\s+if',      # else if
            'switch\\s*\\(',   # switch
        ]

        # Scan upward to find a block start.
        for check_line in range(vulnerability_line - 1, 0, -1):
            line_content = lines[check_line - 1].strip()

            # Skip empty lines and comments.
            if not line_content or line_content.startswith('//') or line_content.startswith('/*'):
                continue

            # Treat a block keyword as the start.
            for keyword in bb_keywords:
                if re.search(keyword, line_content):
                    basic_block_start = check_line
                    return basic_block_start

            # Check for a function definition.
            if re.search(r'^\w+\s+\w+\s*\([^)]*\)\s*\{?', line_content) or \
               'static' in line_content or \
               line_content.endswith('{'):
                # This may begin a function or another block.
                if '{' in line_content or check_line < vulnerability_line - 10:  # Limit the upward search
                    basic_block_start = check_line
                    return basic_block_start

            # A closing brace marks the end of the previous block.
            if line_content == '}':
                basic_block_start = check_line + 1
                return basic_block_start

        basic_block_start = vulnerability_line
        return basic_block_start

    except Exception as e:
        print(f"  ⚠️  Failed to find a block start: {e}")
        return vulnerability_line



def generate_afl_testcases(workspace_dir, agent_prompt_path=str(Path(__file__).resolve().parent / "agents" / "afl-corpus-generator.md")):
    """
    Run afl-corpus-generator to generate AFL++ test inputs.

    Args:
        workspace_dir: Path to the workspace directory.
        agent_prompt_path: Path to the agent prompt file.

    Returns:
        Path to the testcase directory.
    """
    import json
    import re

    print(f"\nGenerating AFL++ test inputs...")
    print(f"Workspace: {workspace_dir}")

    # Read the agent prompt.
    with open(agent_prompt_path, 'r', encoding='utf-8') as f:
        agent_content = f.read()

    # Parse Markdown, skipping YAML frontmatter.
    lines = agent_content.split('\n')
    in_frontmatter = False
    prompt_lines = []

    for i, line in enumerate(lines):
        if i == 0 and line.strip() == '---':
            in_frontmatter = True
            continue
        if in_frontmatter and line.strip() == '---':
            in_frontmatter = False
            continue
        if not in_frontmatter:
            prompt_lines.append(line)

    system_prompt = '\n'.join(prompt_lines).strip()

    # Read all source files.
    src_dir = os.path.join(workspace_dir, "src")
    source_files = {}
    for root, dirs, files in os.walk(src_dir):
        for file in files:
            if file.endswith(('.c', '.h')):
                file_path = os.path.join(root, file)
                rel_path = os.path.relpath(file_path, workspace_dir)
                try:
                    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                        source_files[rel_path] = f.read()
                except Exception as e:
                    print(f"Warning: cannot read file {rel_path}: {e}")

    # Build the source-code section.
    source_code_section = "\n\n".join([
        f"=== {path} ===\n{content}"
        for path, content in source_files.items()
    ])

    # Initialize the Anthropic client.
    client = Anthropic()

    # Read func.json data.
    func_json_path = os.path.join(workspace_dir, "json", "func.json")
    try:
        with open(func_json_path, 'r', encoding='utf-8') as f:
            func_data = json.load(f)
    except:
        func_data = {}

    # Build the user message.
    user_message = f"""Analyze this C program and generate seed test cases for AFL fuzzing.

## Source Code:

{source_code_section}

## Function Analysis (from func.json):

Input Functions (where program reads input):
{json.dumps(func_data.get('input_funcs', [])[:10], indent=2)}

Comparison Functions (what program expects):
{json.dumps(func_data.get('cmp_funcs', [])[:10], indent=2)}

## Task:

1. Analyze the source code to understand what input format the program expects
2. Look at the comparison functions to see what values the program checks for
3. Generate 5-10 test cases that follow the program's actual input format
4. Each test case should exercise different code paths
5. Output ONLY test cases in the specified format - nothing else

## Output Format (CRITICAL):

Output ONLY this format, nothing else:

```
FILE: tc_001_name
CONTENT: testcase_content
PURPOSE: What this tests
VALIDATION: PASSED
```

Separate each testcase with a blank line. Do NOT output analysis or explanations."""

    print(f"  Calling Claude to generate test inputs...")

    # Call the Claude API.
    message = client.messages.create(
        model=os.environ.get("ANTHROPIC_MODEL", "claude-opus-4-6"),
        max_tokens=8192,
        system=system_prompt,
        messages=[
            {
                "role": "user",
                "content": user_message
            }
        ]
    )

    # Process the response content.
    response_text = ""
    for block in message.content:
        if hasattr(block, 'text'):
            response_text += block.text

    print(f"  ✅ Agent completed; parsing output...")

    # Create the testcase directory.
    testcase_dir = os.path.join(workspace_dir, "testcase")
    os.makedirs(testcase_dir, exist_ok=True)

    # Debug: print the first 500 characters of the response.
    print(f"\n[DEBUG] First 500 characters of agent output:")
    print(response_text[:500])
    print(f"\n[DEBUG] Searching for FILE: markers...")

    # Parse the FILE, CONTENT, PURPOSE, and VALIDATION response fields.
    file_pattern = r'FILE:\s*(\S+)\s*\nCONTENT:\s*(.*?)\nPURPOSE:\s*(.*?)\nVALIDATION:'
    matches = re.findall(file_pattern, response_text, re.DOTALL)

    file_count = 0
    for filename, file_content, purpose in matches:
        filename = filename.strip()
        file_content = file_content.strip()
        purpose = purpose.strip()

        # Skip empty filenames.
        if not filename:
            continue

        if Path(filename).name != filename or filename in {".", ".."}:
            raise ValueError("Generated filename must be a plain filename")
        file_path = os.path.join(testcase_dir, filename)

        try:
            binary_matches = []
            # Handle binary markers of the form [binary: XX XX XX].
            if '[binary:' in file_content:
                # Extract the binary data.
                binary_pattern = r'\[binary:\s*((?:[0-9a-fA-F]{2}\s*)+)\]'
                binary_matches = re.findall(binary_pattern, file_content)

                # Replace binary markers with their corresponding bytes.
                for binary_str in binary_matches:
                    hex_bytes = binary_str.split()
                    binary_data = bytes([int(h, 16) for h in hex_bytes])
                    file_content = file_content.replace(f'[binary: {binary_str}]', binary_data.decode('latin1'))

            # Write the file.
            data = file_content.encode('latin1') if binary_matches else file_content.encode('utf-8')
            with open(file_path, 'wb') as f:
                f.write(data)

            print(f"  ✅ Generated test input: {filename} ({len(file_content)} bytes)")
            print(f"     Purpose: {purpose[:60]}...")
            file_count += 1
        except Exception as e:
            print(f"  ⚠️  Failed to generate test input: {filename} - {e}")

    print(f"✅ Generated {file_count} test inputs")
    print(f"✅ Testcase directory created: {testcase_dir}")
    return testcase_dir


def extract_fuzzing_tokens(workspace_dir, agent_prompt_path=str(Path(__file__).resolve().parent / "agents" / "afl-token-extractor.md")):
    """
    Run afl-token-extractor to extract AFL++ dictionary tokens.

    Args:
        workspace_dir: Path to the workspace directory.
        agent_prompt_path: Path to the agent prompt file.

    Returns:
        The response from Claude.
    """
    import json

    # Read the agent prompt.
    with open(agent_prompt_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Parse Markdown, skipping YAML frontmatter.
    lines = content.split('\n')
    in_frontmatter = False
    prompt_lines = []

    for i, line in enumerate(lines):
        if i == 0 and line.strip() == '---':
            in_frontmatter = True
            continue
        if in_frontmatter and line.strip() == '---':
            in_frontmatter = False
            continue
        if not in_frontmatter:
            prompt_lines.append(line)

    system_prompt = '\n'.join(prompt_lines).strip()

    # Read func.json.
    func_json_path = os.path.join(workspace_dir, "json", "func.json")
    with open(func_json_path, 'r', encoding='utf-8') as f:
        func_data = json.load(f)

    # Read all source files.
    src_dir = os.path.join(workspace_dir, "src")
    source_files = {}
    for root, dirs, files in os.walk(src_dir):
        for file in files:
            if file.endswith(('.c', '.h')):
                file_path = os.path.join(root, file)
                rel_path = os.path.relpath(file_path, workspace_dir)
                try:
                    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                        source_files[rel_path] = f.read()
                except Exception as e:
                    print(f"Warning: cannot read file {rel_path}: {e}")

    # Build the source-code section.
    source_code_section = "\n\n".join([
        f"=== {path} ===\n{content}"
        for path, content in source_files.items()
    ])

    # Initialize the Anthropic client.
    client = Anthropic()

    # Build the user message.
    user_message = f"""Please extract AFL++ fuzzing tokens from this C codebase.

## func.json Data:
```json
{json.dumps(func_data, indent=2)}
```

## Source Code Files:
{source_code_section}

Please analyze the code and generate an AFL++ dictionary with tokens extracted from input validation and comparison operations. Output the token.dict content directly in your response within a code block."""

    print(f"\nExtracting AFL++ dictionary tokens...")
    print(f"Workspace: {workspace_dir}")

    # Call the Claude API.
    message = client.messages.create(
        model=os.environ.get("ANTHROPIC_MODEL", "claude-opus-4-6"),
        max_tokens=8192,
        system=system_prompt,
        messages=[
            {
                "role": "user",
                "content": user_message
            }
        ]
    )

    # Process the response content.
    response_text = ""
    for block in message.content:
        if hasattr(block, 'text'):
            response_text += block.text

    print(f"\nToken extraction completed.")

    # Extract token.dict from the response.
    token_dict_content = extract_token_dict_from_response(response_text)

    if token_dict_content:
        # Save token.dict in the workspace root.
        token_dict_path = os.path.join(workspace_dir, "token.dict")
        with open(token_dict_path, 'w', encoding='utf-8') as f:
            f.write(token_dict_content)
        print(f"✅ Token dictionary saved to: {token_dict_path}")
        return token_dict_path
    else:
        print("⚠️  Warning: no token.dict content found in response")
        return None


def extract_token_dict_from_response(response_text):
    """
    Extract token.dict from the agent response.

    Args:
        response_text: Text returned by the agent.

    Returns:
        The token.dict content, or None when it cannot be found.
    """
    import re

    # Look for token.dict inside a Markdown code block.
    token_block_pattern = r'```(?:dict|text)?\s*\n(#.*?(?:\n.*?)*?)\n```'
    match = re.search(token_block_pattern, response_text, re.DOTALL)

    if match:
        return match.group(1).strip()

    # Look for text starting with #, as token dictionaries often begin with comments.
    token_direct_pattern = r'(#\s*Auto-generated.*?(?:\n.*?)*?)(?:\n\n|\Z)'
    match = re.search(token_direct_pattern, response_text, re.DOTALL)

    if match:
        return match.group(1).strip()

    return None


def calculate_vulnerability_weights(workspace_dir):
    """
    Run vuln_weight_calculator.py to calculate finding weights.

    Args:
        workspace_dir: Path to the workspace directory.
    """
    import os

    # Get the workspace directory name.
    workspace_name = os.path.basename(workspace_dir)

    # Build the command.
    cmd = [
        "python3",
        str(Path(__file__).resolve().parent / "scripts" / "vuln_weight_calculator.py"),
        "-d", workspace_name,
        "--pretty"
    ]

    print(f"\nCalculating finding weights...")
    print(f"Command: {' '.join(cmd)}")

    try:
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        print(result.stdout)
        if result.stderr:
            print(result.stderr)
        print(f"Weight calculation completed")
    except subprocess.CalledProcessError as e:
        print(f"Weight calculation script failed: {e}")
        print(f"Error output: {e.stderr}")
        raise

    return True


def create_workspace_and_copy(src_program_path):
    """
    Create a numbered workspace, copy the program files, and run the search script.

    Args:
        src_program_path: Path to the source program directory.
    """
    # Get the current working directory.
    current_dir = os.getcwd()

    # Find the highest existing workspace number.
    max_num = -1
    pattern = re.compile(r'^workspace_(\d+)$')

    for item in os.listdir(current_dir):
        match = pattern.match(item)
        if match and os.path.isdir(os.path.join(current_dir, item)):
            num = int(match.group(1))
            max_num = max(max_num, num)

    # Create a workspace with the next available number.
    new_workspace_num = max_num + 1
    workspace_dir_name = f"workspace_{new_workspace_num}"
    workspace_dir = os.path.join(current_dir, workspace_dir_name)
    src_dir = os.path.join(workspace_dir, "src")

    # Create the directory structure.
    os.makedirs(src_dir, exist_ok=True)
    print(f"Created directory: {workspace_dir}")
    print(f"Created subdirectory: {src_dir}")

    # Check that the source path exists.
    if not os.path.exists(src_program_path):
        raise FileNotFoundError(f"Source program path does not exist: {src_program_path}")

    if not os.path.isdir(src_program_path):
        raise NotADirectoryError(f"Source program path is not a directory: {src_program_path}")

    # Check that build.sh exists.
    build_script = os.path.join(src_program_path, "build.sh")
    if not os.path.exists(build_script):
        print(f"❌ Error: source directory does not contain build.sh")
        print(f"   Path: {src_program_path}")
        print(f"   Required file: {build_script}")
        sys.exit(1)

    # Copy all files and subdirectories into cache/src.
    for item in os.listdir(src_program_path):
        src_item = os.path.join(src_program_path, item)
        dst_item = os.path.join(src_dir, item)

        if os.path.isfile(src_item):
            shutil.copy2(src_item, dst_item)
            print(f"Copied file: {item}")
        elif os.path.isdir(src_item):
            shutil.copytree(src_item, dst_item)
            print(f"Copied directory: {item}")

    # Set build.sh permissions and add a shebang if missing.
    build_script_dst = os.path.join(src_dir, "build.sh")
    if os.path.exists(build_script_dst):
        # Set execute permissions.
        os.chmod(build_script_dst, 0o755)
        print(f"✅ Set build.sh permissions: chmod 755")

        # Check for a shebang.
        with open(build_script_dst, 'r', encoding='utf-8') as f:
            content = f.read()

        if not content.startswith('#!/'):
            # Add the shebang.
            with open(build_script_dst, 'w', encoding='utf-8') as f:
                f.write('#!/bin/bash\n' + content)
            print(f"✅ Added shebang to build.sh")

    print(f"\nCopy completed; files copied to: {src_dir}")

    # Run the search script.
    cmd = [
        "python3",
        str(Path(__file__).resolve().parent / "scripts" / "search_funcs.py"),
        "-d", workspace_dir_name
    ]

    print(f"\nCommand: {' '.join(cmd)}")
    try:
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        print(result.stdout)
        if result.stderr:
            print(result.stderr)
        print(f"Search completed; results saved to: {workspace_dir_name}/func.json")
    except subprocess.CalledProcessError as e:
        print(f"Script execution failed: {e}")
        print(f"Error output: {e.stderr}")
        raise

    return workspace_dir


def generate_targets_file(workspace_dir):
    """
    Generate BBtargets.txt from json/weight.json.
    Use the basic-block start instead of the exact reported line.
    Format: filename:block_start_line weight.

    Args:
        workspace_dir: Path to the workspace directory.

    Returns:
        Path to BBtargets.txt.
    """
    import json

    weight_json_path = os.path.join(workspace_dir, "json", "weight.json")

    if not os.path.exists(weight_json_path):
        print(f"⚠️  weight.json does not exist: {weight_json_path}")
        return None

    try:
        with open(weight_json_path, 'r', encoding='utf-8') as f:
            weight_data = json.load(f)
    except Exception as e:
        print(f"⚠️  Failed to read weight.json: {e}")
        return None

    # Extract vulnerabilities.
    vulnerabilities = weight_data.get('vulnerabilities', [])

    if not vulnerabilities:
        print(f"⚠️  No vulnerabilities data in weight.json")
        return None

    # Deduplicate by (file_path, block_start_line), retaining a weight.
    targets_dict = {}

    for vuln in vulnerabilities:
        file_path = vuln.get('file_path', '')
        vulnerability_line = vuln.get('vulnerability_line', '')
        weight = vuln.get('W', 0)

        # Keep only findings with W >= 40.
        if weight < 40:
            continue

        if not file_path or not vulnerability_line:
            continue

        # Build the full source path.
        full_file_path = os.path.join(workspace_dir, file_path)

        # Find the block start for this location.
        basic_block_start = find_basic_block_start(full_file_path, int(vulnerability_line))

        # Remove the src/ prefix to keep a relative path.
        if file_path.startswith('src/'):
            file_path = file_path[4:]  # Remove"src/"

        # Deduplicate by block start rather than the precise reported line.
        key = f"{file_path}:{basic_block_start}"

        # Keep the higher weight for an existing location.
        if key in targets_dict:
            if weight > targets_dict[key]:
                targets_dict[key] = weight
        else:
            targets_dict[key] = weight

    # Generate BBtargets.txt.
    targets_path = os.path.join(workspace_dir, "BBtargets.txt")

    try:
        with open(targets_path, 'w', encoding='utf-8') as f:
            for key in sorted(targets_dict.keys()):
                weight = targets_dict[key]
                f.write(f"{key} {weight}\n")

        print(f"✅ BBTargets file generated: {targets_path}")
        print(f"   Total: {len(targets_dict)} unique targets")
        return targets_path
    except Exception as e:
        print(f"⚠️  Failed to generate BBtargets.txt: {e}")
        return None


def compile_with_dynfuzz(workspace_dir):
    """
    Compile the source code with DynFuzz.
    Run the DynFuzz compilation steps in obj.

    Args:
        workspace_dir: Path to the workspace directory.

    Returns:
        Path to the compiled executable, or None on failure.
    """
    import shutil

    # Check the DYNFUZZ environment variable.
    dynfuzz_path = os.environ.get('DYNFUZZ')
    if not dynfuzz_path:
        print(f"⚠️  DYNFUZZ environment variable is not set")
        return None

    src_dir = os.path.join(workspace_dir, "src")
    bbtargets_path = os.path.join(workspace_dir, "BBtargets.txt")

    # Check that BBtargets.txt exists.
    if not os.path.exists(bbtargets_path):
        print(f"⚠️  BBtargets.txt does not exist: {bbtargets_path}")
        return None

    # Extract source and output filenames from build.sh.
    build_script = os.path.join(src_dir, "build.sh")
    source_file, target_executable = extract_source_and_target_from_build_sh(build_script)

    if not source_file or not target_executable:
        print(f"⚠️  Cannot extract source or output filenames from build.sh")
        return None

    print(f"\nStarting DynFuzz compilation...")
    print(f"  Source file: {source_file}")
    print(f"  Output file: {target_executable}")
    print(f"  DYNFUZZPath: {dynfuzz_path}")

    # Create the obj and tmp directories.
    obj_dir = os.path.join(workspace_dir, "obj")
    tmp_dir = os.path.join(obj_dir, "tmp")

    os.makedirs(obj_dir, exist_ok=True)
    os.makedirs(tmp_dir, exist_ok=True)

    print(f"  ✅ Created directory structure:")
    print(f"     obj: {obj_dir}")
    print(f"     obj/tmp: {tmp_dir}")

    # Copy the source file into obj.
    src_file_path = os.path.join(src_dir, source_file)
    obj_src_file = os.path.join(obj_dir, source_file)

    try:
        if os.path.exists(src_file_path):
            shutil.copy2(src_file_path, obj_src_file)
            print(f"  ✅ Copied source file into obj")
        else:
            print(f"  ⚠️  Source file does not exist: {src_file_path}")
            return None
    except Exception as e:
        print(f"  ⚠️  Failed to copy source file: {e}")
        return None

    # Copy BBtargets.txt into tmp.
    tmp_targets = os.path.join(tmp_dir, "BBtargets.txt")
    try:
        shutil.copy2(bbtargets_path, tmp_targets)
        print(f"  ✅ Copied BBtargets.txt into tmp")
    except Exception as e:
        print(f"  ⚠️  Failed to copy BBtargets.txt: {e}")
        return None

    # Copy BBtargets.txt into obj.
    obj_targets = os.path.join(obj_dir, "BBtargets.txt")
    try:
        shutil.copy2(bbtargets_path, obj_targets)
        print(f"  ✅ Copied BBtargets.txt into obj")
    except Exception as e:
        print(f"  ⚠️  Failed to copy BBtargets.txt into obj: {e}")
        # This copy is only a backup; failure is not fatal.

    try:
        # Step 1: initial compilation.
        print(f"\n  Step 1: initial dynfuzz-clang compilation...")
        dynfuzz_clang = os.path.join(dynfuzz_path, "instrument", "dynfuzz-clang")

        cmd1 = [dynfuzz_clang, '-g', '-O0', '-targets=./tmp/BBtargets.txt',
                '-outdir=./tmp', '-flto', '-fuse-ld=gold', '-Wl,-plugin-opt=save-temps',
                '-o', target_executable, source_file]

        print(f"  Command: {cmd1}")
        result = subprocess.run(cmd1, cwd=obj_dir, capture_output=True, text=True, timeout=120)

        if result.returncode != 0:
            print(f"  ⚠️  Initial compilation failed")
            print(f"  Error: {result.stderr}")
            return None

        print(f"  ✅ Initial compilation succeeded")

        # Step 2: generate distance files.
        print(f"\n  Step 2: generate distances with gen_distance_orig.sh...")
        gen_distance_script = os.path.join(dynfuzz_path, "distance", "gen_distance_orig.sh")

        cmd2 = [gen_distance_script, './', './tmp', target_executable]

        print(f"  Command: {cmd2}")
        result = subprocess.run(cmd2, cwd=obj_dir, capture_output=True, text=True, timeout=120)

        if result.returncode != 0:
            print(f"  ⚠️  Failed to generate distance files")
            print(f"  Error: {result.stderr}")
            return None

        print(f"  ✅ Distance files generated")

        # Check that distance.cfg.txt was generated.
        distance_cfg = os.path.join(tmp_dir, "distance.cfg.txt")
        if not os.path.exists(distance_cfg):
            print(f"  ⚠️  Distance file does not exist: {distance_cfg}")
            return None

        # Step 3: compile with distance information.
        print(f"\n  Step 3: distance-aware dynfuzz-clang compilation...")

        cmd3 = [dynfuzz_clang, '-g', '-O0', '-distance=./tmp/distance.cfg.txt',
                '-o', target_executable + '-instr', source_file]

        print(f"  Command: {cmd3}")
        result = subprocess.run(cmd3, cwd=obj_dir, capture_output=True, text=True, timeout=120)

        if result.returncode != 0:
            print(f"  ⚠️  Distance-aware compilation failed")
            print(f"  Error: {result.stderr}")
            return None

        print(f"  ✅ Distance-aware compilation succeeded")

        # Check for the final executable.
        target_instr_path = os.path.join(obj_dir, f"{target_executable}-instr")
        if not os.path.exists(target_instr_path):
            print(f"  ⚠️  Final executable does not exist: {target_instr_path}")
            return None

        os.chmod(target_instr_path, 0o755)
        print(f"\n✅ DynFuzz compilation completed.")
        print(f"  Final executable: {target_instr_path}")
        return target_instr_path

    except subprocess.TimeoutExpired:
        print(f"  ⚠️  Compilation timed out")
        return None
    except Exception as e:
        print(f"  ⚠️  Compilation error: {e}")
        import traceback
        traceback.print_exc()
        return None




def run_dynfuzz_fuzz(workspace_dir, target_instr, fuzz_timeout=None):
    """
    Run DynFuzz.
    Copy testcase into obj/testcase and run afl-fuzz from obj.

    Args:
        workspace_dir: Path to the workspace directory.
        target_instr: Full path to the compiled executable.
        fuzz_timeout: Timeout in seconds; None means no timeout.

    Returns:
        Path to the output directory.
    """
    # Check the DYNFUZZ environment variable.
    dynfuzz_path = os.environ.get('DYNFUZZ')
    if not dynfuzz_path:
        print(f"⚠️  DYNFUZZ environment variable is not set")
        return None

    # Check that the executable exists.
    if not os.path.exists(target_instr):
        print(f"⚠️  Executable does not exist: {target_instr}")
        return None

    obj_dir = os.path.join(workspace_dir, "obj")
    out_dir = os.path.join(obj_dir, "out")
    obj_testcase_dir = os.path.join(obj_dir, "testcase")

    # Check the original testcase directory.
    src_testcase_dir = os.path.join(workspace_dir, "testcase")
    if not os.path.exists(src_testcase_dir):
        print(f"⚠️  Test input directory does not exist: {src_testcase_dir}")
        return None

    token_dict = os.path.join(workspace_dir, "token.dict")
    if not os.path.exists(token_dict):
        print(f"⚠️  Token dictionary does not exist: {token_dict}")
        return None

    # Copy testcase into obj/testcase.
    print(f"\nCopying testcase into obj...")
    try:
        if os.path.exists(obj_testcase_dir):
            shutil.rmtree(obj_testcase_dir)
        shutil.copytree(src_testcase_dir, obj_testcase_dir)
        print(f"  ✅ testcase copied to: {obj_testcase_dir}")
    except Exception as e:
        print(f"  ⚠️  Failed to copy testcase: {e}")
        return None

    # Clear the out directory.
    if os.path.exists(out_dir):
        shutil.rmtree(out_dir)
    os.makedirs(out_dir, exist_ok=True)

    # Get the target-instr filename relative to obj_dir.
    target_instr_name = os.path.basename(target_instr)

    print(f"\nStarting DynFuzz...")
    print(f"  Working directory: {obj_dir}")
    print(f"  Input directory: ./testcase")
    print(f"  Output directory: ./out")
    print(f"  Token dictionary: {token_dict}")
    print(f"  Target program: ./{target_instr_name}")

    try:
        afl_fuzz = os.path.join(dynfuzz_path, "afl-2.57b", "afl-fuzz")

        cmd = [
            afl_fuzz,
            "-i", "./testcase",
            "-o", "./out",
            "-x", token_dict,
            "--", f"./{target_instr_name}", "@@"
        ]

        print(f"\nCommand: {' '.join(cmd)}")
        print(f"Working directory: {obj_dir}")
        print(f"{'='*80}")

        if fuzz_timeout:
            result = subprocess.run(cmd, cwd=obj_dir, timeout=fuzz_timeout)
        else:
            result = subprocess.run(cmd, cwd=obj_dir)

        print(f"{'='*80}")
        print(f"✅ Fuzzing completed or was interrupted")
        print(f"  Output directory: {out_dir}")
        return out_dir

    except subprocess.TimeoutExpired:
        print(f"⚠️  Fuzzing timed out")
        return out_dir
    except KeyboardInterrupt:
        print(f"\n⚠️  Fuzzing interrupted by user")
        return out_dir
    except Exception as e:
        print(f"⚠️  Fuzzing error: {e}")
        import traceback
        traceback.print_exc()
        return None


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python main.py <program_path>")
        print("Example: python main.py /path/to/program")
        sys.exit(1)

    program_path = sys.argv[1]

    # Step 1: create a workspace, copy files, and run the search script.
    workspace_dir = create_workspace_and_copy(program_path)

    # Step 2: run the code-vuln-analyzer agent.
    try:
        invoke_vuln_analyzer(workspace_dir)
        json_path = os.path.join(workspace_dir, "json", "vulnerability_report.json")
        print(f"\n✅ Source analysis completed.")
        print(f"Analysis report: {json_path}")
    except Exception as e:
        print(f"\nError calling the analysis agent: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

    # Step 3: calculate finding weights.
    try:
        calculate_vulnerability_weights(workspace_dir)
        weight_path = os.path.join(workspace_dir, "json", "weight.json")
        print(f"\n✅ Weight calculation completed!")
        print(f"Weight report: {weight_path}")
    except Exception as e:
        print(f"\nError calculating finding weights: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

    # Step 4: extract AFL++ dictionary tokens.
    try:
        token_dict_path = extract_fuzzing_tokens(workspace_dir)
        if token_dict_path:
            print(f"\n✅ Token extraction completed.")
            print(f"Token dictionary: {token_dict_path}")
        else:
            print(f"\n⚠️  Token extraction failed; skipping this step")
            token_dict_path = None
    except Exception as e:
        print(f"\nToken extraction error: {e}")
        import traceback
        traceback.print_exc()
        token_dict_path = None

    # Step 5: generate AFL++ test inputs.
    try:
        testcase_dir = generate_afl_testcases(workspace_dir)
        if testcase_dir:
            print(f"\n✅ Testcase generation completed.")
            print(f"Testcase directory: {testcase_dir}")
        else:
            print(f"\n⚠️  Testcase generation failed; skipping this step")
            testcase_dir = None
    except Exception as e:
        print(f"\nTestcase generation error: {e}")
        import traceback
        traceback.print_exc()
        testcase_dir = None

    # Step 6: generate BBtargets.txt.
    try:
        targets_path = generate_targets_file(workspace_dir)
        if targets_path:
            print(f"\n✅ BBTargets generation completed.")
            print(f"BBTargets file: {targets_path}")
        else:
            print(f"\n⚠️  BBTargets generation failed; skipping this step")
            targets_path = None
    except Exception as e:
        print(f"\nBBTargets generation error: {e}")
        import traceback
        traceback.print_exc()
        targets_path = None

    # Step 7: compile with DynFuzz.
    try:
        target_instr = compile_with_dynfuzz(workspace_dir)
        if target_instr:
            print(f"\n✅ DynFuzz compilation completed.")
            print(f"Executable: {target_instr}")
        else:
            print(f"\n⚠️  DynFuzz compilation failed; skipping fuzzing")
            target_instr = None
    except Exception as e:
        print(f"\n DynFuzz compilation error: {e}")
        import traceback
        traceback.print_exc()
        target_instr = None

    # Step 8: run DynFuzz.
    fuzz_output_dir = None
    if target_instr:
        try:
            # Optionally set a timeout in seconds.
            # For example, FUZZ_TIMEOUT=3600 stops the run after one hour.
            # Without a timeout, run until interrupted with Ctrl+C.
            fuzz_timeout = os.environ.get('FUZZ_TIMEOUT')
            fuzz_timeout = int(fuzz_timeout) if fuzz_timeout else None

            fuzz_output_dir = run_dynfuzz_fuzz(workspace_dir, target_instr, fuzz_timeout=fuzz_timeout)
            if fuzz_output_dir:
                print(f"\n✅ Fuzzing completed.")
                print(f"Output directory: {fuzz_output_dir}")
            else:
                print(f"\n⚠️  Fuzzing failed")
        except Exception as e:
            print(f"\nDynFuzz execution error: {e}")
            import traceback
            traceback.print_exc()

    print(f"\n{'='*80}")
    print(f"Workflow completed successfully.")
    print(f"Workspace: {workspace_dir}")
    print(f"Analysis report: {json_path}")
    print(f"Weight report: {weight_path}")
    if token_dict_path:
        print(f"Token dictionary: {token_dict_path}")
    if testcase_dir:
        print(f"Testcase directory: {testcase_dir}")
    if targets_path:
        print(f"BBTargets file: {targets_path}")
    if target_instr:
        print(f"DynFuzz executable: {target_instr}")
    if fuzz_output_dir:
        print(f"Fuzzing output: {fuzz_output_dir}")
    print(f"{'='*80}")
