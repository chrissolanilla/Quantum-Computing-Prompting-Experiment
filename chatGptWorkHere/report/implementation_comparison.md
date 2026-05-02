# Falcon 27 Transpilation: Baseline vs ChatGPT vs Claude vs Gemini

This document compares four implementations that transpile QFT benchmark circuits under IBM-style hardware constraints:

* A pre-existing baseline script (Yorktown-style small target)
* ChatGPT/OpenCode implementation
* Claude implementation
* Gemini implementation

## What We Compared

Inputs (same six circuits in the project root):

1. `Quantum Fourier Transform_10qubits_circuit0.qasm`
2. `Quantum Fourier Transform_10qubits_circuit1.qasm`
3. `Quantum Fourier Transform_15qubits_circuit0.qasm`
4. `Quantum Fourier Transform_15qubits_circuit1.qasm`
5. `0_QFT5qubit.qasm`
6. `1_QFT5qubit.qasm`

Target definition (shared): `ibm27HeavyHexEdges.py`

* `ibm27HeavyHexEdges`: edge list (0..26)
* `basis_gates = ["rz", "sx", "x", "cx"]`

Implementations:

* **Claude**: `claudeWorkHere/compile_falcon27.py`
* **Gemini**: `geminiWorkHere/compile_falcon27.py`
* **ChatGPT/OpenCode**: `chatGptWorkHere/transpile_falcon27_all.py`
* **Baseline (Yorktown-style)**: `graphCircuit.py`

Prompts used:

* `claudePrompt.txt`
* `geminiPrompt.txt`
* `opencodeChatgpt.txt`

## Prompt Order and Context (Why The Scripts Diverged)

The order and interface constraints mattered:

* ChatGPT/OpenCode was prompted first with a very concrete, workspace-aware prompt that required working only in `chatGptWorkHere/` and processing exactly six named circuits.
* Gemini was used next via the web UI, so the prompt was written to produce a more self-contained **CLI tool** (easier to paste into a file and run).
* Claude was used last, also via web UI, and we reused the same Python virtual environment that was already set up for Gemini.

These conditions pushed Gemini/Claude toward general-purpose tooling (argparse + CSV), while OpenCode focused on the exact batch job and strict directory constraints.

## Prompt-Level Differences

Claude/Gemini prompts asked for:

* A **general CLI tool** that processes either a provided list of `.qasm` files or all `*.qasm` in the current directory.
* Explicitly **bidirectional** coupling maps.
* A **CSV summary** of metrics.
* QASM3 load/dump specifically (`qiskit.qasm3.load`, `qiskit.qasm3.dump`).

ChatGPT/OpenCode prompt asked for:

* A **single script** that processes **exactly these six** files.
* Work restricted to `chatGptWorkHere/`, loading inputs from the parent directory.
* Images + QASM output + printed metrics (CSV was not requested).

These prompt differences largely explain why Claude/Gemini delivered a more reusable CLI + CSV, while the ChatGPT/OpenCode script is a fixed “batch runner”.

The baseline `graphCircuit.py` predates this comparison and was designed for a much smaller device and one input file at a time.

## Code/Behavior Differences

### 1. How the coupling map is built

This was the most important technical difference.

* **Claude**: builds a bidirectional coupling map by explicitly adding both `(a,b)` and `(b,a)`. It also ensures all qubits 0..26 exist in the map, even if isolated.
* **Gemini**: builds a bidirectional coupling map by adding both directions. It initializes physical qubits from `0..max_index` (which becomes 0..26 here).
* **ChatGPT/OpenCode**: constructs `CouplingMap(ibm27HeavyHexEdges)` directly from the given edge list.
  * This effectively treats the coupling as **directed** (only the listed direction), which makes routing more constrained and can inflate depth and `cx` count.

* **Baseline (`graphCircuit.py`)**: uses a tiny hand-written coupling map for a 5-qubit Yorktown-style target and a different basis gate set (`["u3", "cx"]`). It is not comparable on metrics to Falcon-27 runs, but it shows the minimal end-to-end flow.

**Observed impact**: Claude/Gemini produced significantly lower depths and `cx` counts for the 10-qubit QFT circuits than the ChatGPT/OpenCode run.

### 2. QASM loading and QASM output

* **Claude/Gemini**: use `qiskit.qasm3.load()` and `qiskit.qasm3.dump()`.
* **ChatGPT/OpenCode**: attempts `qiskit.qasm3.load()` first, then falls back to `QuantumCircuit.from_qasm_file()` (QASM2) if needed; writes QASM3 with `qiskit.qasm3.dumps()`.

All three approaches are local-only and do not depend on IBM Runtime.

### 3. Images

* **Gemini**: writes `*_original.png` and `*_transpiled.png` (via `circuit_drawer(..., output='mpl', filename=...)`) inside its output folder.
* **Claude**: contains image generation code wrapped in `try/except`, but its `falcon27_outputs/` folder (in this repo snapshot) contains only `.qasm` and `summary.csv`. Likely the drawing step failed due to missing visualization dependencies, and the script intentionally did not crash.
  * We confirmed a concrete reason in a timed run: Qiskit raised `QuantumCircuit.draw() got an unexpected keyword argument 'title'`, so the script skipped images.
* **ChatGPT/OpenCode**: forces matplotlib headless mode (`Agg`) and produces both images for all circuits.

### 4. Output conventions and cleanliness

* **Claude/Gemini**: do not delete the output folder; they append/overwrite output files.
* **ChatGPT/OpenCode**: deletes and recreates `chatGptWorkHere/falcon27_outputs/` on each run, guaranteeing a clean output directory.

### 5. Metrics reporting

* **Claude**: prints metrics and writes a robust `summary.csv` that includes success/failure and error messages.
* **Gemini**: prints minimal metrics and writes `compilation_summary.csv`.
* **ChatGPT/OpenCode**: prints the requested metrics (depth/opcounts/qubits/CX) but does **not** write a CSV summary.
* **Baseline (`graphCircuit.py`)**: prints minimal status (`transpiling`, `done`) and saves images + final QASM for one input at a time, but does not print structured metrics.

### 6. Filename safety

All three sanitize output filenames to avoid spaces:

* **Claude**: regex sanitizer replacing non `\w.-` with `_`.
* **Gemini**: only replaces spaces with `_`.
* **ChatGPT/OpenCode**: replaces spaces with `_` and strips other unsafe characters.

## Quantitative Results (From Each Implementation’s CSV / Console Output)

Numbers below are taken from:

* Claude: `claudeWorkHere/falcon27_outputs/summary.csv`
* Gemini: `geminiWorkHere/falcon27_outputs/compilation_summary.csv`
* ChatGPT/OpenCode: console output from running `chatGptWorkHere/transpile_falcon27_all.py`

### Depth and CX count comparison

| Circuit | Claude depth | Claude CX | Gemini depth | Gemini CX | ChatGPT depth | ChatGPT CX |
|---|---:|---:|---:|---:|---:|---:|
| `0_QFT5qubit.qasm` | 118 | 62 | 118 | 62 | 173 | 62 |
| `1_QFT5qubit.qasm` | 118 | 62 | 118 | 62 | 171 | 62 |
| `Quantum Fourier Transform_10qubits_circuit0.qasm` | 585 | 398 | 585 | 398 | 1038 | 441 |
| `Quantum Fourier Transform_10qubits_circuit1.qasm` | 585 | 398 | 585 | 398 | 1013 | 444 |
| `Quantum Fourier Transform_15qubits_circuit0.qasm` | 1451 | 1254 | 1451 | 1254 | 2803 | 1249 |
| `Quantum Fourier Transform_15qubits_circuit1.qasm` | 1451 | 1254 | 1451 | 1254 | 2794 | 1294 |

Key takeaways:

* Claude and Gemini match exactly on depth and CX for these runs, suggesting they used the same effective coupling/routing constraints (bidirectional map + similar transpiler defaults).
* ChatGPT/OpenCode produced consistently larger depths (especially for 10- and 15-qubit cases). The most plausible cause is the **directed coupling map** used in `CouplingMap(ibm27HeavyHexEdges)`.

### End-to-end runtime (includes image generation)

Measured with bash's `time` around processing all six circuits:

* Claude (root venv): ~`1.376s` (fast because image drawing failed immediately due to `title` arg mismatch)
* Gemini (root venv): ~`85.392s`
* ChatGPT/OpenCode (root venv): ~`154.627s`

This runtime comparison is not purely ``transpile speed''; it's heavily affected by circuit visualization. The QFT15 transpiled circuits are huge to render.

## Engineering Tradeoffs (Strengths / Weaknesses)

Claude implementation strengths:

* Best “tooling”: CLI, error handling, CSV status reporting.
* Correctly builds a bidirectional coupling map and guards against CouplingMap indexing issues.

Claude weaknesses:

* In this repo snapshot, no PNG images were produced. In a rerun, the immediate failure reason was an API mismatch: passing `title=` to `QuantumCircuit.draw()` raised an exception.

Gemini implementation strengths:

* CLI + PNG + CSV all in one script.
* Bidirectional coupling map and stable outputs.

Gemini weaknesses:

* CouplingMap construction is a bit unusual (manual `add_physical_qubit`, uses `max_index`), and error handling for images is silent (harder to debug why images might be missing).

ChatGPT/OpenCode implementation strengths:

* Respects the “work only in `chatGptWorkHere/`” constraint and reads inputs from the parent directory.
* Always produces images by forcing headless matplotlib.
* Cleans output directory on each run.

ChatGPT/OpenCode weaknesses:

* Not a CLI tool; fixed list of inputs.
* No CSV summary output.
* Coupling map is not made explicitly bidirectional, which likely inflated routing cost.

Baseline script strengths/limits:

* Strength: simple and direct; proves the overall QASM3 load/draw/transpile/save pipeline.
* Limit: single-input only, small coupling map, not Falcon-27, no batch processing, no summary metrics.

## Suggested “Best Combined” Script (If We Were To Merge)

If we wanted one best-of-all version, we would combine:

* Claude’s bidirectional CouplingMap + 27-qubit completeness guard.
* Gemini/ChatGPT’s PNG generation that reliably works headless.
* Claude’s CSV reporting + CLI usability.
* ChatGPT’s clean output folder behavior (optional flag like `--clean`).
