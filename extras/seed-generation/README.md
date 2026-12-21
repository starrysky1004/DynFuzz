# Experimental seed-generation frontend

This separately maintained frontend is not required to build or run the core.
It is an experimental source archive, not a validated seed-generation benchmark.

`main.py` coordinates source scanning, model-proposed targets, heuristic weights,
token dictionaries, candidate seed files, compilation, and fuzzing. The seed
generator is `generate_afl_testcases`; its prompt is
`agents/afl-corpus-generator.md`. Candidate files are written to a workspace's
`testcase/` directory and later copied to `obj/testcase/`.

Install its dependencies in a separate virtual environment:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export ANTHROPIC_API_KEY='your-key'
export ANTHROPIC_MODEL='your-model-id'
export DYNFUZZ=/absolute/path/to/DynFuzz
python main.py /absolute/path/to/a/supported/source-directory
```

The input directory must contain a simple `build.sh`; the archived build parser
supports a single C source and output executable, not arbitrary build systems.
The model must support the expected response format. Source code is sent to
the configured model provider; review its suitability before supplying code.
Credentials are read by the Anthropic SDK from the environment, never from
tracked source. Prompts and helper scripts are resolved relative to this folder.

The prompt's `VALIDATION: PASSED` text is model output, not execution evidence.
Generated seeds and targets require independent validation. Calibration by a
fuzzer does not establish semantic correctness or vulnerability attribution.
Model calls are optional and are not exercised by the core CI.
