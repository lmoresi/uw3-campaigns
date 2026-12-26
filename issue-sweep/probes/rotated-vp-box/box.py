"""C1: the rotated loop failing on viscoplastic convection, made like for like.
Unit box, flat walls, Ra 1e6, eta = 1/(1/eta_T + 2 edot_II/tau_y), eta_T = exp(-ln(1e3) T).
Two Stokes solvers on the same mesh and the same T: ordinary component free slip
(Dirichlet on the normal component) and rotated free slip, both direct (MUMPS),
tolerance 1e-4. Lockstep: every step both start from the same guess (the component
solver's previous answer; zero at step 0), T is advected with the component velocity.
usage: box.py [steps] [tau_y] [mode: lockstep|own]"""
import sys, json
import numpy as np, sympy, underworld3 as uw

print("uw3:", uw.__file__, flush=True)
NSTEP = int(sys.argv[1]) if len(sys.argv) > 1 else 30
TAUY = float(sys.argv[2]) if len(sys.argv) > 2 else 1e4
MODE = sys.argv[3] if len(sys.argv) > 3 else "lockstep"
RA = 1e6

mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0), cellSize=0.04, regular=False)
x, y = mesh.X
T = uw.discretisation.MeshVariable("T", mesh, 1, degree=2)


def stokes(name, rotated):
    v = uw.discretisation.MeshVariable(f"V{name}", mesh, 2, degree=2)
    p = uw.discretisation.MeshVariable(f"P{name}", mesh, 1, degree=1)
    st = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
    st.constitutive_model = uw.constitutive_models.ViscousFlowModel
    e = st.strainrate
    edot = sympy.sqrt(sum(e[i, j] ** 2 for i in range(2) for j in range(2)) / 2 + 1e-12)
    etaT = sympy.exp(-sympy.log(1e3) * T.sym[0])
    st.constitutive_model.Parameters.shear_viscosity_0 = 1 / (1 / etaT + 2 * edot / TAUY)
    st.petsc_use_pressure_nullspace = True
    st.bodyforce = RA * T.sym[0] * sympy.Matrix([0, 1])
    st.tolerance = 1e-4
    if rotated:
        st._rotated_use_lu = True
        for w in ("Left", "Right", "Bottom", "Top"):
            st.add_rotated_freeslip_bc(0.0, w)
    else:
        st.petsc_options["pc_type"] = "lu"
        st.petsc_options["pc_factor_mat_solver_type"] = "mumps"
        st.add_dirichlet_bc((0.0, None), "Left")
        st.add_dirichlet_bc((0.0, None), "Right")
        st.add_dirichlet_bc((None, 0.0), "Bottom")
        st.add_dirichlet_bc((None, 0.0), "Top")
    return st, v, p


sc, vc, pc = stokes("c", False)
sr, vr, pr = stokes("r", True)

adv = uw.systems.AdvDiffusion(mesh, u_Field=T, V_fn=vc.sym)
adv.constitutive_model = uw.constitutive_models.DiffusionModel
adv.constitutive_model.Parameters.diffusivity = 1.0
adv.add_dirichlet_bc(1.0, "Bottom")
adv.add_dirichlet_bc(0.0, "Top")
X = np.asarray(T.coords)
T.array[:, 0, 0] = np.clip(1 - X[:, 1] + 0.05 * np.sin(np.pi * X[:, 1]) * np.cos(np.pi * X[:, 0]), 0, 1)


def comp_report():
    h = sc.snes.getConvergenceHistory()[0]
    c = sc._convergence_reference
    return dict(its=int(sc.snes.getIterationNumber()), conv=bool(sc.snes.getConvergedReason() > 0),
                reason=int(sc.snes.getConvergedReason()), hist=[float(a) for a in h],
                F_x0=c["F_x0"], F_0=c["F_0"], target=c["target"],
                ls=sc.snes.getLineSearch().getType(), snes=sc.snes.getType())


def rot_report():
    i = sr._rotated_freeslip_info
    return dict(its=int(i["nonlinear_iterations"]), conv=bool(i["converged"]), hist=[float(a) for a in i["rnorm_history"]],
                ref=float(i["ref"] or 0), alpha=[None if a is None else float(a) for a in (i.get("line_search_alpha") or [])],
                phase_switch=i.get("switch_iteration"))


for k in range(NSTEP):
    if MODE == "lockstep":
        G_u, G_p = np.asarray(vc.array).copy(), np.asarray(pc.array).copy()
        vr.array[...] = G_u
        pr.array[...] = G_p
    sc.solve(zero_init_guess=(k == 0))
    a = comp_report()
    sr.solve(zero_init_guess=(k == 0))
    b = rot_report()
    uc, ur = np.asarray(vc.array).ravel(), np.asarray(vr.array).ravel()
    print(json.dumps(dict(step=k, comp=a, rot=b, du=float(np.linalg.norm(ur - uc) / np.linalg.norm(uc)),
                          umax=float(np.abs(uc).max()))), flush=True)
    dt = adv.estimate_dt()
    adv.solve(timestep=float(dt))
