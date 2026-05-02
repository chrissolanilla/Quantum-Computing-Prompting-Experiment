"""Transpile a set of QASM benchmarks to IBM Falcon 27 heavy-hex.

Local-only transpilation using the coupling map + basis gates provided by
../ibm27HeavyHexEdges.py. Produces circuit images, QASM output, and metrics.
"""

from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

import matplotlib


matplotlib.use("Agg")  # headless / file-only rendering

from qiskit import QuantumCircuit, transpile  # noqa: E402
from qiskit.transpiler import CouplingMap  # noqa: E402

try:  # QASM 3 import/export (preferred)
    from qiskit.qasm3 import dumps as qasm3_dumps  # type: ignore
    from qiskit.qasm3 import load as qasm3_load  # type: ignore
except Exception:  # pragma: no cover
    qasm3_dumps = None
    qasm3_load = None


def safe_stem(filename: str) -> str:
    """Filesystem-safe stem for output filenames."""
    stem = Path(filename).stem
    stem = stem.replace(" ", "_")
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", stem)
    stem = re.sub(r"_+", "_", stem).strip("_")
    return stem or "circuit"


def load_qasm(path: Path) -> QuantumCircuit:
    """Load a circuit from QASM (tries QASM3 first, falls back to QASM2)."""
    if qasm3_load is not None:
        try:
            return qasm3_load(str(path))
        except Exception:
            pass
    return QuantumCircuit.from_qasm_file(str(path))


def save_circuit_png(circ: QuantumCircuit, out_path: Path, title: str) -> None:
    fig = circ.draw(output="mpl", fold=-1)
    try:
        fig.suptitle(title)
    except Exception:
        pass
    fig.savefig(out_path, bbox_inches="tight", dpi=200)
    fig.clf()


def main() -> int:
    here = Path(__file__).resolve().parent
    project_root = here.parent

    # Allow importing project-level helpers from the parent directory.
    sys.path.insert(0, str(project_root))

    # Import exactly what the project provides.
    from ibm27HeavyHexEdges import basis_gates, ibm27HeavyHexEdges  # type: ignore

    input_files = [
        "Quantum Fourier Transform_10qubits_circuit0.qasm",
        "Quantum Fourier Transform_10qubits_circuit1.qasm",
        "Quantum Fourier Transform_15qubits_circuit0.qasm",
        "Quantum Fourier Transform_15qubits_circuit1.qasm",
        "0_QFT5qubit.qasm",
        "1_QFT5qubit.qasm",
    ]

    out_dir = here / "falcon27_outputs"
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    coupling_map = CouplingMap(ibm27HeavyHexEdges)

    print("Falcon 27 heavy-hex transpilation")
    print(f"Output folder: {out_dir}")
    print(f"Basis gates: {basis_gates}")
    print(f"Coupling edges: {len(ibm27HeavyHexEdges)}")
    print("")

    ok = 0
    for rel in input_files:
        in_path = project_root / rel
        stem = safe_stem(rel)

        if not in_path.exists():
            print(f"SKIP (missing): {rel}")
            continue

        qc = load_qasm(in_path)
        orig_depth = qc.depth()
        orig_counts = qc.count_ops()
        n_qubits = qc.num_qubits

        save_circuit_png(qc, out_dir / f"{stem}__original.png", title=f"Original: {rel}")

        tqc = transpile(
            qc,
            basis_gates=basis_gates,
            coupling_map=coupling_map,
            optimization_level=3,
            layout_method="sabre",
            routing_method="sabre",
        )

        trans_depth = tqc.depth()
        trans_counts = tqc.count_ops()
        cx_after = int(trans_counts.get("cx", 0))

        save_circuit_png(
            tqc,
            out_dir / f"{stem}__transpiled_falcon27.png",
            title=f"Transpiled (Falcon 27): {rel}",
        )

        qasm_out_path = out_dir / f"{stem}__transpiled_falcon27.qasm"
        if qasm3_dumps is None:
            raise RuntimeError(
                "QASM 3 export is unavailable in this Qiskit install. "
                "Install/upgrade Qiskit with qasm3 support."
            )
        qasm_out_path.write_text(qasm3_dumps(tqc), encoding="utf-8")

        print(f"Circuit: {rel}")
        print(f"qubits: {n_qubits}")
        print(f"original depth: {orig_depth}")
        print(f"original op counts: {dict(orig_counts)}")
        print(f"transpiled depth: {trans_depth}")
        print(f"transpiled op counts: {dict(trans_counts)}")
        print(f"CX after transpile: {cx_after}")
        print(f"wrote: {qasm_out_path.name}")
        print("")
        ok += 1

    if ok != len(input_files):
        print(f"Completed with missing inputs: {ok}/{len(input_files)} processed")
        return 2

    print(f"All circuits processed: {ok}/{len(input_files)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
