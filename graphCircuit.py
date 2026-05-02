import sys
import qiskit.qasm3 as qasm3
from qiskit import QuantumCircuit
from qiskit.transpiler import CouplingMap
from qiskit import transpile

coupling_map = CouplingMap([
        [0,1],
        [1,2],
        [2,3],
        [2,4],
    ])


qc = qasm3.load(sys.argv[1])
fig = qc.draw("mpl")
fig.savefig("graphedCircuit-" + sys.argv[1] + ".png")

#now transpile circuit
print("transpiling")
compiled_circuit = transpile(
        qc,
        coupling_map=coupling_map,
        basis_gates=["u3", "cx"],
        optimization_level=3
                             )
print("done")
print(compiled_circuit.draw("mpl"))

fig = compiled_circuit.draw("mpl")
fig.savefig("TranspiledCircuit-" + sys.argv[1] + "-Yorktown.png")

#now we save the transpiled circuit into a file
with open("finalCircuit-" + sys.argv[1] + ".qasm", "w") as f:
    qasm3.dump(compiled_circuit, f)
