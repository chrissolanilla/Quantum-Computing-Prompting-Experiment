#!/usr/bin/env python3
"""
compile_falcon27.py
-------------------
CLI tool to transpile OpenQASM 3 circuits to IBM Falcon 27-qubit heavy-hex target.

Usage:
    python compile_falcon27.py                          # process all .qasm in cwd
    python compile_falcon27.py a.qasm b.qasm            # process specific files
    python compile_falcon27.py --output my_dir a.qasm   # custom output directory
"""

import argparse
import csv
import re
import sys
import traceback
from pathlib import Path

# ---------------------------------------------------------------------------
# Local hardware config (must live next to this script or on PYTHONPATH)
# ---------------------------------------------------------------------------
from ibm27HeavyHexEdges import basis_gates, ibm27HeavyHexEdges

# ---------------------------------------------------------------------------
# Qiskit imports
# ---------------------------------------------------------------------------
from qiskit import qasm3, transpile
from qiskit.transpiler import CouplingMap

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
NUM_PHYSICAL_QUBITS = 27
DEFAULT_OUTPUT_DIR = "falcon27_outputs"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def sanitize_filename(name: str) -> str:
    """
    Convert an arbitrary string into a safe filename component.
    Spaces and non-alphanumeric characters (except hyphens/underscores/dots)
    are replaced with underscores; leading/trailing whitespace is stripped.
    """
    name = name.strip()
    name = re.sub(r"[^\w.\-]", "_", name)   # keep word chars, dots, hyphens
    name = re.sub(r"_+", "_", name)          # collapse consecutive underscores
    return name


def build_coupling_map() -> CouplingMap:
    """
    Build a bidirectional CouplingMap from ibm27HeavyHexEdges and ensure
    all 27 physical qubits (0-26) are present, even isolated ones.
    This prevents Qiskit IndexError for qubits not mentioned in any edge.
    """
    # Collect directed edges in both directions
    directed_edges = []
    for a, b in ibm27HeavyHexEdges:
        directed_edges.append((a, b))
        directed_edges.append((b, a))

    cm = CouplingMap(couplinglist=directed_edges)

    # Qiskit's CouplingMap only registers qubits that appear in edges.
    # Explicitly add any missing qubits so the map covers all 27.
    for qubit in range(NUM_PHYSICAL_QUBITS):
        if qubit not in cm.physical_qubits:
            cm.add_physical_qubit(qubit)

    return cm


def draw_circuit(circuit, path: Path, title: str) -> None:
    """
    Save a PNG image of the circuit. Wrapped in try/except so that
    missing visualisation dependencies (matplotlib, pylatexenc) do not
    crash the whole script.
    """
    try:
        fig = circuit.draw(output="mpl", title=title, fold=-1)
        fig.savefig(path, dpi=150, bbox_inches="tight")
        fig.clf()
        import matplotlib.pyplot as plt
        plt.close("all")
        print(f"    [img] Saved {path.name}")
    except Exception as exc:
        print(f"    [img] Could not save image ({exc})")


def operation_count_str(circuit) -> str:
    """Return a compact string representation of gate counts, e.g. 'cx:4,rz:8'."""
    counts = circuit.count_ops()
    return ",".join(f"{g}:{n}" for g, n in sorted(counts.items()))


def cx_count(circuit) -> int:
    """Return the number of CX (CNOT) gates in the circuit."""
    return circuit.count_ops().get("cx", 0)


# ---------------------------------------------------------------------------
# Core compile routine
# ---------------------------------------------------------------------------

def compile_circuit(qasm_path: Path, output_dir: Path, coupling_map: CouplingMap) -> dict:
    """
    Load, transpile, and save one QASM file.
    Returns a dict with metrics suitable for the CSV summary row.
    """
    stem = sanitize_filename(qasm_path.stem)   # safe base name (no extension)
    result = {
        "input_filename": qasm_path.name,
        "qubits": "",
        "original_depth": "",
        "original_ops": "",
        "transpiled_depth": "",
        "transpiled_ops": "",
        "cx_count": "",
        "output_qasm": "",
        "status": "FAILED",
        "error": "",
    }

    print(f"\n[*] Processing: {qasm_path.name}")

    try:
        # ── 1. Load ──────────────────────────────────────────────────────────
        circuit = qasm3.load(str(qasm_path))
        num_qubits = circuit.num_qubits
        result["qubits"] = num_qubits

        print(f"    Qubits: {num_qubits}  |  Depth: {circuit.depth()}  |  Ops: {operation_count_str(circuit)}")

        # ── 2. Qubit guard ───────────────────────────────────────────────────
        if num_qubits > NUM_PHYSICAL_QUBITS:
            raise ValueError(
                f"Circuit has {num_qubits} qubits, which exceeds the "
                f"{NUM_PHYSICAL_QUBITS}-qubit Falcon target. Skipping."
            )

        # ── 3. Record original metrics ───────────────────────────────────────
        result["original_depth"] = circuit.depth()
        result["original_ops"] = operation_count_str(circuit)

        # ── 4. Save original circuit image ───────────────────────────────────
        orig_img_path = output_dir / f"{stem}_original.png"
        draw_circuit(circuit, orig_img_path, title=f"Original: {qasm_path.name}")

        # ── 5. Transpile ─────────────────────────────────────────────────────
        print(f"    Transpiling …")
        transpiled = transpile(
            circuit,
            coupling_map=coupling_map,
            basis_gates=basis_gates,
            optimization_level=3,
            seed_transpiler=42,
        )

        # ── 6. Record transpiled metrics ─────────────────────────────────────
        result["transpiled_depth"] = transpiled.depth()
        result["transpiled_ops"] = operation_count_str(transpiled)
        result["cx_count"] = cx_count(transpiled)

        print(
            f"    Transpiled  |  Depth: {transpiled.depth()}  "
            f"|  Ops: {operation_count_str(transpiled)}  "
            f"|  CX: {cx_count(transpiled)}"
        )

        # ── 7. Save transpiled circuit image ─────────────────────────────────
        trans_img_path = output_dir / f"{stem}_transpiled.png"
        draw_circuit(transpiled, trans_img_path, title=f"Transpiled: {qasm_path.name}")

        # ── 8. Dump transpiled QASM 3 ────────────────────────────────────────
        out_qasm_path = output_dir / f"{stem}_transpiled.qasm"
        with open(out_qasm_path, "w", encoding="utf-8") as fh:
            qasm3.dump(transpiled, fh)

        result["output_qasm"] = out_qasm_path.name
        result["status"] = "SUCCESS"
        print(f"    [ok] Saved {out_qasm_path.name}")

    except Exception as exc:
        error_msg = str(exc)
        result["error"] = error_msg
        print(f"    [ERROR] {error_msg}")
        if "--debug" in sys.argv:
            traceback.print_exc()

    return result


# ---------------------------------------------------------------------------
# CSV summary
# ---------------------------------------------------------------------------

CSV_FIELDS = [
    "input_filename",
    "qubits",
    "original_depth",
    "original_ops",
    "transpiled_depth",
    "transpiled_ops",
    "cx_count",
    "output_qasm",
    "status",
    "error",
]


def write_csv(rows: list[dict], output_dir: Path) -> None:
    csv_path = output_dir / "summary.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"\n[summary] CSV written to {csv_path}")


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Transpile OpenQASM 3 circuits to IBM Falcon 27-qubit heavy-hex target.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "qasm_files",
        nargs="*",
        help="One or more .qasm files to compile. "
             "If omitted, all *.qasm files in the current directory are used.",
    )
    parser.add_argument(
        "--output", "-o",
        default=DEFAULT_OUTPUT_DIR,
        metavar="DIR",
        help=f"Output directory (default: {DEFAULT_OUTPUT_DIR})",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Print full tracebacks on error.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    # ── Resolve input files ──────────────────────────────────────────────────
    if args.qasm_files:
        input_paths = [Path(f) for f in args.qasm_files]
        # Validate that each explicitly named file actually exists
        for p in input_paths:
            if not p.is_file():
                print(f"[ERROR] File not found: {p}", file=sys.stderr)
                sys.exit(1)
    else:
        input_paths = sorted(Path(".").glob("*.qasm"))
        if not input_paths:
            print("[ERROR] No .qasm files found in the current directory.", file=sys.stderr)
            sys.exit(1)

    print(f"[*] Found {len(input_paths)} file(s) to process.")

    # ── Prepare output directory ─────────────────────────────────────────────
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    print(f"[*] Output directory: {output_dir.resolve()}")

    # ── Build coupling map once (shared across all circuits) ─────────────────
    coupling_map = build_coupling_map()
    print(f"[*] CouplingMap built: {NUM_PHYSICAL_QUBITS} qubits, "
          f"{len(ibm27HeavyHexEdges)*2} directed edges.")

    # ── Compile each file ────────────────────────────────────────────────────
    summary_rows: list[dict] = []
    for qasm_path in input_paths:
        row = compile_circuit(qasm_path, output_dir, coupling_map)
        summary_rows.append(row)

    # ── Write summary CSV ────────────────────────────────────────────────────
    write_csv(summary_rows, output_dir)

    # ── Final status report ──────────────────────────────────────────────────
    succeeded = sum(1 for r in summary_rows if r["status"] == "SUCCESS")
    failed = len(summary_rows) - succeeded
    print(f"\n[done] {succeeded} succeeded, {failed} failed out of {len(summary_rows)} circuit(s).")


if __name__ == "__main__":
    main()
