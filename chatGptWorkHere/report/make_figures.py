"""Generate simple figures for the report.

Creates PNG plots in ./figures based on:
- Claude CSV summary
- Gemini CSV summary
- OpenCode (ChatGPT) stdout log from a timed run
- Script line counts
- End-to-end runtime measurements (includes any image generation time)
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

import matplotlib


matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402


HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parent.parent


def read_seconds(path: Path) -> float:
    return float(path.read_text(encoding="utf-8").strip().splitlines()[-1])


def count_loc(path: Path) -> dict[str, int]:
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    nonempty = sum(1 for l in lines if l.strip())
    return {"total": len(lines), "nonempty": nonempty}


def parse_claude_csv(path: Path) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            name = row["input_filename"]
            out[name] = {
                "depth": int(row["transpiled_depth"]),
                "cx": int(row["cx_count"]),
            }
    return out


def parse_gemini_csv(path: Path) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            name = row["filename"]
            out[name] = {
                "depth": int(row["trans_depth"]),
                "cx": int(row["cx_count"]),
            }
    return out


def parse_opencode_stdout(path: Path) -> dict[str, dict[str, int]]:
    text = path.read_text(encoding="utf-8", errors="replace")
    out: dict[str, dict[str, int]] = {}
    # Blocks like:
    # Circuit: <name>
    # ...
    # transpiled depth: 1038
    # ...
    # CX after transpile: 441
    blocks = re.split(r"\n\s*Circuit:\s+", "\n" + text)
    for b in blocks:
        b = b.strip("\n")
        if not b:
            continue
        name = b.splitlines()[0].strip()
        m_depth = re.search(r"transpiled depth:\s*(\d+)", b)
        m_cx = re.search(r"CX after transpile:\s*(\d+)", b)
        if not (m_depth and m_cx):
            continue
        out[name] = {"depth": int(m_depth.group(1)), "cx": int(m_cx.group(1))}
    return out


def short_label(filename: str) -> str:
    if filename in {"0_QFT5qubit.qasm", "1_QFT5qubit.qasm"}:
        return filename.replace(".qasm", "")
    if "10qubits" in filename and "circuit0" in filename:
        return "QFT10-c0"
    if "10qubits" in filename and "circuit1" in filename:
        return "QFT10-c1"
    if "15qubits" in filename and "circuit0" in filename:
        return "QFT15-c0"
    if "15qubits" in filename and "circuit1" in filename:
        return "QFT15-c1"
    return filename.replace(".qasm", "")


def main() -> int:
    figures_dir = HERE / "figures"
    figures_dir.mkdir(parents=True, exist_ok=True)

    # --- Data sources
    claude_csv = PROJECT_ROOT / "claudeWorkHere" / "falcon27_outputs" / "summary.csv"
    gemini_csv = PROJECT_ROOT / "geminiWorkHere" / "falcon27_outputs" / "compilation_summary.csv"
    opencode_stdout = HERE / "runtime_opencode_stdout.txt"

    claude = parse_claude_csv(claude_csv)
    gemini = parse_gemini_csv(gemini_csv)
    opencode = parse_opencode_stdout(opencode_stdout)

    circuits = [
        "0_QFT5qubit.qasm",
        "1_QFT5qubit.qasm",
        "Quantum Fourier Transform_10qubits_circuit0.qasm",
        "Quantum Fourier Transform_10qubits_circuit1.qasm",
        "Quantum Fourier Transform_15qubits_circuit0.qasm",
        "Quantum Fourier Transform_15qubits_circuit1.qasm",
    ]

    # --- Figure 1: depth and CX
    labels = [short_label(c) for c in circuits]
    x = range(len(circuits))
    w = 0.27
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 7), sharex=True)

    depth_c = [claude[c]["depth"] for c in circuits]
    depth_g = [gemini[c]["depth"] for c in circuits]
    depth_o = [opencode[c]["depth"] for c in circuits]

    cx_c = [claude[c]["cx"] for c in circuits]
    cx_g = [gemini[c]["cx"] for c in circuits]
    cx_o = [opencode[c]["cx"] for c in circuits]

    ax1.bar([i - w for i in x], depth_c, width=w, label="Claude")
    ax1.bar(list(x), depth_g, width=w, label="Gemini")
    ax1.bar([i + w for i in x], depth_o, width=w, label="ChatGPT/OpenCode")
    ax1.set_ylabel("Transpiled depth")
    ax1.grid(axis="y", alpha=0.25)
    ax1.legend(ncols=3, fontsize=9)

    ax2.bar([i - w for i in x], cx_c, width=w, label="Claude")
    ax2.bar(list(x), cx_g, width=w, label="Gemini")
    ax2.bar([i + w for i in x], cx_o, width=w, label="ChatGPT/OpenCode")
    ax2.set_ylabel("CX count")
    ax2.set_xticks(list(x))
    ax2.set_xticklabels(labels, rotation=0)
    ax2.grid(axis="y", alpha=0.25)

    fig.tight_layout()
    fig.savefig(figures_dir / "depth_and_cx.png", dpi=200)
    plt.close(fig)

    # --- Figure 2: end-to-end runtime
    # Note: this includes circuit drawing time; Claude's run did not generate images due to a draw() API mismatch.
    runtime = {
        "Claude": read_seconds(HERE / "runtime_claude_time_rootvenv.txt"),
        "Gemini": read_seconds(HERE / "runtime_gemini_time_rootvenv.txt"),
        "ChatGPT/OpenCode": read_seconds(HERE / "runtime_opencode_time.txt"),
    }
    fig, ax = plt.subplots(figsize=(7.5, 3.5))
    names = list(runtime.keys())
    vals = [runtime[n] for n in names]
    ax.bar(names, vals)
    ax.set_ylabel("Seconds (end-to-end)")
    ax.set_title("Runtime to Process 6 Circuits")
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(figures_dir / "runtime_seconds.png", dpi=200)
    plt.close(fig)

    # --- Figure 3: rough code size (LOC)
    scripts = {
        "Yorktown baseline": PROJECT_ROOT / "graphCircuit.py",
        "Claude": PROJECT_ROOT / "claudeWorkHere" / "compile_falcon27.py",
        "Gemini": PROJECT_ROOT / "geminiWorkHere" / "compile_falcon27.py",
        "ChatGPT/OpenCode": PROJECT_ROOT / "chatGptWorkHere" / "transpile_falcon27_all.py",
    }
    loc_total = {k: count_loc(p)["total"] for k, p in scripts.items()}
    fig, ax = plt.subplots(figsize=(9, 3.5))
    ax.bar(list(loc_total.keys()), list(loc_total.values()))
    ax.set_ylabel("Lines (total)")
    ax.set_title("Script Size (Lines of Code)")
    ax.grid(axis="y", alpha=0.25)
    ax.tick_params(axis="x", rotation=15)
    fig.tight_layout()
    fig.savefig(figures_dir / "loc.png", dpi=200)
    plt.close(fig)

    print(f"Wrote figures to: {figures_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
