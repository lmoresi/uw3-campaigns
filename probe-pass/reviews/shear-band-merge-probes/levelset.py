"""H1 moving-level-set check for the shear-band merge (multi-material + Micromorphic).

Two materials on a swarm: weak (viscous) and strong (visco-plastic with a Micromorphic
regularisation masked by its level set). On one solver and one model object:
  (i)  value move: the strong material's region moves (the same IndexSwarmVariable's
       values change); the next solve must equal a fresh solver and model built on the
       moved region;
  (ii) variable swap: the model's material variable is replaced by a second
       IndexSwarmVariable describing another region; the next solve must equal a fresh
       solver and model built on that variable.
Reports max |u - u_ref| for each, on every rank's gathered probe points, and a sanity
check that the moved solution differs from the first one (so the check can bite)."""
import numpy as np
import sympy
import underworld3 as uw
from underworld3.constitutive_models import Micromorphic

ELL = 0.1
P = np.array([[a, b] for a in np.linspace(0.05, 1.95, 9) for b in np.linspace(0.05, 0.95, 7)])


def build(mesh, material):
    stokes = uw.systems.Stokes(mesh)
    stokes.add_dirichlet_bc((1.0, 0.0), "Top")
    stokes.add_dirichlet_bc((0.0, 0.0), "Bottom")
    weak = uw.constitutive_models.ViscousFlowModel(stokes.Unknowns, material_name="weak")
    weak.Parameters.shear_viscosity_0 = 1.0
    strong = uw.constitutive_models.ViscoPlasticFlowModel(stokes.Unknowns, material_name="strong")
    strong.Parameters.shear_viscosity_0 = 10.0
    strong.Parameters.yield_stress = 0.8
    strong.Parameters.yield_stress_min = 0.1
    strong.Parameters.plastic_regularisation = Micromorphic(length=ELL)
    stokes.constitutive_model = uw.MultiMaterialConstitutiveModel(stokes.Unknowns, material, [weak, strong])
    stokes.petsc_options["snes_rtol"] = 1.0e-10
    return stokes


def solve(stokes):
    stokes.solve()
    r = int(stokes.snes.getConvergedReason())
    u = np.asarray(uw.function.global_evaluate(stokes.Unknowns.u.sym, P)).reshape(len(P), -1)
    return u, r, int(stokes.snes.getIterationNumber())


def assign(swarm, mat, strong_where):
    xy = np.asarray(swarm._particle_coordinates.data).reshape(-1, 2)
    with swarm.access(mat) if hasattr(swarm, "access") else _null():
        mat.data[:, 0] = np.where(strong_where(xy), 1, 0)


class _null:
    def __enter__(self): return self
    def __exit__(self, *a): return False


def fresh(strong_where):
    """A fresh mesh/swarm/material/solver for the reference."""
    mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(2.0, 1.0), cellSize=1 / 10, qdegree=3)
    swarm = uw.swarm.Swarm(mesh)
    mat = uw.swarm.IndexSwarmVariable("Mref", swarm, indices=2, proxy_degree=1)
    swarm.populate(fill_param=2)
    assign(swarm, mat, strong_where)
    return solve(build(mesh, mat))


lower = lambda xy: xy[:, 1] < 0.5
upper = lambda xy: xy[:, 1] > 0.5
left = lambda xy: xy[:, 0] < 1.0

mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(2.0, 1.0), cellSize=1 / 10, qdegree=3)
swarm = uw.swarm.Swarm(mesh)
matA = uw.swarm.IndexSwarmVariable("MA", swarm, indices=2, proxy_degree=1)
matB = uw.swarm.IndexSwarmVariable("MB", swarm, indices=2, proxy_degree=1)
swarm.populate(fill_param=2)
assign(swarm, matA, lower)
assign(swarm, matB, left)
stokes = build(mesh, matA)
u1, r1, n1 = solve(stokes)

# (i) value move
assign(swarm, matA, upper)
u2, r2, n2 = solve(stokes)
u2ref, r2ref, n2ref = fresh(upper)

# (ii) variable swap
cm = stokes.constitutive_model
cm._material_var = matB
stokes._rebuild_after_mesh_update() if hasattr(stokes, "_rebuild_after_mesh_update") else None
stokes.is_setup = False
u3, r3, n3 = solve(stokes)
u3ref, r3ref, n3ref = fresh(left)

if uw.mpi.rank == 0:
    print(f"np={uw.mpi.size}  rtol 1e-10")
    print(f"first solve (strong lower): reason {r1}, its {n1}")
    print(f"(i)  value move to upper:   reason {r2}, its {n2}; fresh reason {r2ref}, its {n2ref}; "
          f"max|u-u_ref| {np.abs(u2 - u2ref).max():.3e}; moved vs first {np.abs(u2 - u1).max():.3e}")
    print(f"(ii) variable swap to left: reason {r3}, its {n3}; fresh reason {r3ref}, its {n3ref}; "
          f"max|u-u_ref| {np.abs(u3 - u3ref).max():.3e}; swapped vs value-moved {np.abs(u3 - u2).max():.3e}")
