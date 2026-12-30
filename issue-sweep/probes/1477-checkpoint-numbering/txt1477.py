import sys, os, warnings, numpy as np
import underworld3 as uw
R = sys.argv[1]
print("uw3:", uw.__file__)
F = {"P2": lambda X: 1.0 + X[:, 0] + 2 * X[:, 1] + X[:, 0] * X[:, 1] + 0.5 * X[:, 0] ** 2,
     "P1": lambda X: 1.0 + X[:, 0] + 2 * X[:, 1]}
def try_read(label, mesh, path, name, deg, same=False):
    v = uw.discretisation.MeshVariable(f"{name}_{label}", mesh, 1, degree=deg)
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        try:
            v.read_checkpoint(path, data_name=name, same_layout=same)
            e = float(np.abs(v.data[:, 0] - F[name](np.asarray(v.coords))).max())
            print(f"--- {label}: read, err={e:.3g}")
        except Exception as ex:
            print(f"--- {label}: REFUSED\n{type(ex).__name__}: {ex}")
        for m in w:
            if not issubclass(m.category, DeprecationWarning):
                print(f"    WARNING {m.category.__name__}: {m.message}")
ctor = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0), cellSize=0.2,
                                         filename=os.path.join(R, "base", "s2box.msh"))
perm = uw.discretisation.Mesh(os.path.join(R, "base", "s2box_perm.msh"))
try_read("perm default, branch file", perm, os.path.join(R, "branch", "s2.P2.00000.h5"), "P2", 2)
try_read("legacy no mesh file, ctor", ctor, os.path.join(R, "legacy_nomesh", "s2.P2.00000.h5"), "P2", 2)
try_read("legacy no mesh file, perm P2", perm, os.path.join(R, "legacy_nomesh", "s2.P2.00000.h5"), "P2", 2)
try_read("legacy no mesh file, perm P1", perm, os.path.join(R, "legacy_nomesh", "s2.P1.00000.h5"), "P1", 1)
