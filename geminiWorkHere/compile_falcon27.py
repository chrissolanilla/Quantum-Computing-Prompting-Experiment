import os
import sys
import argparse
import glob
import csv
from pathlib import Path

import qiskit
from qiskit import qasm3, transpile
from qiskit.transpiler import CouplingMap
from qiskit.visualization import circuit_drawer

# Import target hardware configuration
try:
    from ibm27HeavyHexEdges import ibm27HeavyHexEdges, basis_gates
except ImportError:
    print("Error: Could not find 'ibm27HeavyHexEdges.py'. Please ensure it exists in the same directory.")
    sys.exit(1)

def setup_argparse():
    parser = argparse.ArgumentParser(description="Compile QASM 3 circuits to IBM Falcon 27-qubit Target.")
    parser.add_argument(
        "files",
        nargs="*",
        help="Specific .qasm files to compile. If empty, all .qasm files in current dir are processed."
    )
    parser.add_argument(
        "--output",
        default="falcon27_outputs",
        help="Directory to save output files (default: falcon27_outputs)"
    )
    return parser.parse_args()

def get_coupling_map(edges):
    """Creates a bidirectional CouplingMap from a list of edges, properly initialized."""
    # Find the highest qubit index to determine the size of the map
    max_qubit = max(max(u, v) for u, v in edges)
    num_nodes = max_qubit + 1

    # Initialize with the number of nodes to avoid IndexError
    cmap = CouplingMap(couplinglist=None, description=f"Falcon 27 Target ({num_nodes} nodes)")
    for i in range(num_nodes):
        cmap.add_physical_qubit(i)

    for u, v in edges:
        cmap.add_edge(u, v)
        cmap.add_edge(v, u)  # Ensure bidirectional connectivity
    return cmap

def process_circuit(file_path, coupling_map, output_dir):
    file_path = Path(file_path)
    # Ensure safe filenames for files with spaces
    safe_name = file_path.stem.replace(" ", "_")

    print(f"\n--- Processing: {file_path.name} ---")

    try:
        # Load QASM 3 circuit
        circuit = qasm3.load(str(file_path))
    except Exception as e:
        print(f"Error loading {file_path.name}: {e}")
        return

    # Check qubit count constraint (Target is 27 qubits)
    num_qubits = circuit.num_qubits
    if num_qubits > 27:
        print(f"SKIPPING: Circuit has {num_qubits} qubits, which exceeds the 27-qubit target limit.")
        return

    # Gather original metrics
    orig_depth = circuit.depth()
    orig_ops = circuit.count_ops()

    # Transpile
    try:
        transpiled_circuit = transpile(
            circuit,
            coupling_map=coupling_map,
            basis_gates=basis_gates,
            optimization_level=3,
            seed_transpiler=42
        )
    except Exception as e:
        print(f"Transpilation failed for {file_path.name}: {e}")
        return

    # Gather transpiled metrics
    trans_depth = transpiled_circuit.depth()
    trans_ops = transpiled_circuit.count_ops()
    cx_count = trans_ops.get('cx', 0)

    # Prepare Output Path
    circuit_out_dir = Path(output_dir)
    circuit_out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Save Original PNG
    try:
        circuit_drawer(circuit, output='mpl', filename=circuit_out_dir / f"{safe_name}_original.png")
    except Exception:
        pass # Silently skip if matplotlib isn't configured

    # 2. Save Transpiled PNG
    try:
        circuit_drawer(transpiled_circuit, output='mpl', filename=circuit_out_dir / f"{safe_name}_transpiled.png")
    except Exception:
        pass

    # 3. Save Transpiled QASM 3
    with open(circuit_out_dir / f"{safe_name}_transpiled.qasm", "w") as f:
        qasm3.dump(transpiled_circuit, f)

    # 4. Return Metrics
    metrics = {
        "filename": file_path.name,
        "qubits": num_qubits,
        "orig_depth": orig_depth,
        "orig_ops": str(dict(orig_ops)),
        "trans_depth": trans_depth,
        "trans_ops": str(dict(trans_ops)),
        "cx_count": cx_count
    }

    # Print to console for immediate feedback
    print(f"  Input Qubits: {num_qubits}")
    print(f"  Transpiled Depth: {trans_depth}")
    print(f"  Final CX Count: {cx_count}")

    return metrics

def main():
    args = setup_argparse()

    # Identify files to process
    if not args.files:
        files_to_process = glob.glob("*.qasm")
    else:
        files_to_process = []
        for f in args.files:
            files_to_process.extend(glob.glob(f))

    if not files_to_process:
        print("No .qasm files found to process.")
        return

    # Setup hardware coupling map with fix applied
    cmap = get_coupling_map(ibm27HeavyHexEdges)

    all_metrics = []
    for f in files_to_process:
        res = process_circuit(f, cmap, args.output)
        if res:
            all_metrics.append(res)

    # Summary CSV
    if all_metrics:
        csv_path = Path(args.output) / "compilation_summary.csv"
        keys = all_metrics[0].keys()
        with open(csv_path, 'w', newline='') as output_file:
            dict_writer = csv.DictWriter(output_file, fieldnames=keys)
            dict_writer.writeheader()
            dict_writer.writerows(all_metrics)
        print(f"\nProcessing complete. Summary saved to {csv_path}")

if __name__ == "__main__":
    main()
