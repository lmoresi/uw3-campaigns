"""#1360: boundary_normal_traction on a 3-D hex box (quadrilateral wall facets).

_desmear's 3-D branch refuses non-triangular facets per facet, before a gather.
A rank holding none of the wall's facets reaches the gather while the others
raise. Expected: development hangs at np >= 2 when some rank holds no Left
facet; the fix raises NotImplementedError on every rank.

Run: mpirun -n N python p1360.py   (OMP_NUM_THREADS=1)
"""
import sympy
import underworld3 as uw

mesh = uw.meshing.StructuredQuadBox(elementRes=(12, 2, 2), minCoords=(0.0, 0.0, 0.0),
                                    maxCoords=(6.0, 1.0, 1.0))
label = mesh.dm.getLabel("Left")
held = 0
if label is not None:
    held = sum(label.getStratumSize(int(v)) for v in label.getValueIS().getIndices())
held = uw.mpi.comm.allgather(held)
uw.pprint(f"RES Left points per rank {held}; cells per rank "
          f"{uw.mpi.comm.allgather(mesh.dm.getHeightStratum(0)[1] - mesh.dm.getHeightStratum(0)[0])}")

v = uw.discretisation.MeshVariable("V", mesh, 3, degree=2)
p = uw.discretisation.MeshVariable("P", mesh, 1, degree=1)
stokes = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
stokes.constitutive_model = uw.constitutive_models.ViscousFlowModel
stokes.constitutive_model.Parameters.shear_viscosity_0 = 1.0
x, y, z = mesh.X
stokes.bodyforce = sympy.Matrix([[0.0, 0.0, sympy.cos(sympy.pi * x)]])
for wall in ("Left", "Right", "Top", "Front", "Back"):
    stokes.add_rotated_freeslip_bc(0, wall)
stokes.add_dirichlet_bc((0.0, 0.0, 0.0), "Bottom")
stokes.petsc_options["snes_type"] = "ksponly"
stokes.solve()
uw.pprint("RES solved")
try:
    stokes.boundary_normal_traction("Left")
    print(f"RES rank {uw.mpi.rank}: returned", flush=True)
except Exception as error:
    print(f"RES rank {uw.mpi.rank}: {type(error).__name__}: {error}", flush=True)
