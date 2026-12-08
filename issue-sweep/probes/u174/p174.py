"""UNFILED 174 reproduction: boundary_normal_traction_integral hangs when a rank
owns no node on the wall and ``fn`` reads a mesh variable.

The function calls the default (collective) ``uw.function.evaluate`` only under
``if owned_reactions.size:``, so a rank with no owned wall node skips it while
the others wait in it. A long box puts the short "Left" wall on one rank's side
of the partition at np 2/3. Each rank prints how many points of the wall label
it holds, then the call; a hang shows as the ranks' last lines differing.

    OMP_NUM_THREADS=1 mpirun -n 3 python p174.py -uw_fn mesh     # expect a hang
    OMP_NUM_THREADS=1 mpirun -n 3 python p174.py -uw_fn sympy    # control: returns
"""
import sympy
import underworld3 as uw

params = uw.Params(uw_fn="mesh", uw_aspect=6.0, uw_cell=0.1)

mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0),
                                         maxCoords=(float(params.uw_aspect), 1.0),
                                         cellSize=float(params.uw_cell))
v = uw.discretisation.MeshVariable("V", mesh, 2, degree=2)
p = uw.discretisation.MeshVariable("P", mesh, 1, degree=1)
T = uw.discretisation.MeshVariable("T", mesh, 1, degree=1)
T.array[:, 0, 0] = 1.0 + T.coords[:, 1]

stokes = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
stokes.constitutive_model = uw.constitutive_models.ViscousFlowModel
stokes.constitutive_model.Parameters.shear_viscosity_0 = 1.0
x, y = mesh.X
stokes.bodyforce = sympy.Matrix([[0.0, sympy.cos(sympy.pi * x)]])
stokes.add_rotated_freeslip_bc(0, "Left")
stokes.add_rotated_freeslip_bc(0, "Right")
stokes.add_dirichlet_bc((0.0, 0.0), "Bottom")
stokes.add_rotated_freeslip_bc(0, "Top")
stokes.petsc_options["snes_type"] = "ksponly"
stokes.solve()

label = mesh.dm.getLabel("Left")
held = sum(label.getStratumSize(int(val)) for val in label.getValueIS().getIndices()) \
    if label is not None else 0
print(f"[p174] rank {uw.mpi.rank}: {held} points of the Left label", flush=True)

fn = T.sym[0] if params.uw_fn == "mesh" else 1.0 + y
print(f"[p174] rank {uw.mpi.rank}: calling with fn={params.uw_fn}", flush=True)
result = stokes.boundary_normal_traction_integral("Left", fn)
print(f"[p174] rank {uw.mpi.rank}: returned {float(result):.6e}", flush=True)
