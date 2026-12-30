import numpy as np, json, underworld3 as uw
q = uw.quantity
print("uw3:", uw.__file__)
uw.reset_default_model()
uw.get_default_model().set_reference_quantities(domain_depth=q(500, "km"), material_viscosity=q(1e21, "Pa*s"),
    plate_velocity=q(5, "cm/yr"), temperature_difference=q(1000, "K"))
mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(q(0, "km"), q(0, "km")), maxCoords=(q(500, "km"), q(500, "km")),
                                         cellSize=q(100, "km"), qdegree=3)
T = uw.discretisation.MeshVariable("T", mesh, 1, degree=1, units="K")
T.array[...] = q(300, "K")
def t(l, f):
    try: r = f(); print("CASE", json.dumps(dict(what=l, got=str(r)[:200])))
    except Exception as e: print("CASE", json.dumps(dict(what=l, error=f"{type(e).__name__}: {str(e)[:200]}")))
def iadd(): T.array[...] = q(300, "K"); T.array += q(10, "K"); return T.array[:2]
def imul(): T.array[...] = q(300, "K"); a = T.array; a *= 2; return T.array[:2]
def add():  T.array[...] = q(300, "K"); T.array[...] = T.array + q(10, "K"); return T.array[:2]
t("K field: T.array += 10 K", iadd); t("K field: T.array *= 2", imul); t("K field: T.array[...] = T.array + 10 K", add)
T.array[...] = q(300, "K")
for h in ("min", "max", "mean"): t(f"K field 300 K: T.{h}()", getattr(T, h))
