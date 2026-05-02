# AI-Assisted Local Compilation of QFT Benchmarks to an IBM Falcon 27 Heavy-Hex Target

This repo compares three LLM-generated Qiskit transpilation scripts (ChatGPT/OpenCode, Claude, Gemini) against a small hand-written baseline (`graphCircuit.py`). The task is local-only compilation of OpenQASM circuits to a manually specified Falcon-27-like heavy-hex coupling graph and basis gate set.

## Repo Layout

- `ibm27HeavyHexEdges.py`: Falcon-27 heavy-hex edge list and `basis_gates`.
- `graphCircuit.py`: hand-written baseline (Yorktown-style small target).
- `chatGptWorkHere/transpile_falcon27_all.py`: ChatGPT/OpenCode batch script.
- `claudeWorkHere/compile_falcon27.py`: Claude CLI script.
- `geminiWorkHere/compile_falcon27.py`: Gemini CLI script.
- `chatGptWorkHere/report/ieee_report.tex`: IEEE-format report.
- `chatGptWorkHere/report/figures/`: plots included in the report.
- `claudePrompt.txt`, `geminiPrompt.txt`, `opencodeChatgpt.txt`: prompts used for each LLM.

## Requirements

- Python with Qiskit installed (the scripts use `qiskit.qasm3`).
- Matplotlib + optional Qiskit visualization deps for circuit PNGs.
- LaTeX (`pdflatex`) to build the report.

## Run Transpilation Scripts

ChatGPT/OpenCode (fixed batch of six circuits):

```bash
python chatGptWorkHere/transpile_falcon27_all.py
```

Claude (CLI; processes `*.qasm` in current directory if none provided):

```bash
python claudeWorkHere/compile_falcon27.py
python claudeWorkHere/compile_falcon27.py "Quantum Fourier Transform_10qubits_circuit0.qasm"
python claudeWorkHere/compile_falcon27.py --output falcon27_outputs 0_QFT5qubit.qasm 1_QFT5qubit.qasm
```

Gemini (CLI; same usage style):

```bash
python geminiWorkHere/compile_falcon27.py
python geminiWorkHere/compile_falcon27.py --output falcon27_outputs *.qasm
```

Each script writes outputs into a `falcon27_outputs/` directory (location depends on the script).

## Build The Report

```bash
cd chatGptWorkHere/report
pdflatex -interaction=nonstopmode -halt-on-error ieee_report.tex
pdflatex -interaction=nonstopmode -halt-on-error ieee_report.tex
```

Output: `chatGptWorkHere/report/ieee_report.pdf`.
