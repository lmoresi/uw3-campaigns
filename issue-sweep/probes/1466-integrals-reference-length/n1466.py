import numpy as np, underworld3 as uw
q = uw.quantity; print("uw3:", uw.__file__)
uw.reset_default_model()
uw.get_default_model().set_reference_quantities(domain_depth=q(500,"km"), material_viscosity=q(1e21,"Pa*s"),
    plate_velocity=q(5,"cm/yr"), temperature_difference=q(1000,"K"), material_density=q(3300,"kg/m**3"))
mesh = uw.meshing.StructuredQuadBox(elementRes=(4,4), minCoords=(0.0,0.0), maxCoords=(q(500,"km"),q(500,"km")))
x = mesh.X[0]
pc = uw.discretisation.MeshVariable("Ppc", mesh, 1, degree=1, units="percent")
pc.array[...] = q(50, "percent")
print("percent stored raw:", np.asarray(pc.data).ravel()[:2])
I = uw.maths.Integral(mesh, pc.sym[0]); r = I._integrate(); e = I.evaluate()
print("percent raw", r, "evaluate", e, "->km2", e.to("km**2"))
# coordinate integrand under #1468
print("evaluate x at (250 km, 250 km):", uw.function.evaluate(x, np.array([[0.5*mesh.CoordinateSystem._length_scale/ mesh.CoordinateSystem._length_scale, 0.5]])) if False else "")
X = mesh.X.coords if hasattr(mesh.X, "coords") else None
print("mesh coord max (model units):", np.asarray(mesh._coords if hasattr(mesh,'_coords') else mesh.data).max())
print("raw Integral(x):", uw.maths.Integral(mesh, x)._integrate(), "raw Integral(1):", uw.maths.Integral(mesh, 1+0*x)._integrate())
try:
    xv = uw.function.evaluate(x, mesh.X.coords[:3]) ; print("evaluate x at first coords:", xv, "coords:", mesh.X.coords[:3])
except Exception as ex: print("evaluate x failed", ex)
