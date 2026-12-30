"""#1466 delta: restore percent checkpoints written by the old build and the branch.
usage: ck1466.py <ref|noref> <dir>"""
import sys, os, json, numpy as np
import underworld3 as uw
q = uw.quantity
MODE, DIR = sys.argv[1], sys.argv[2]
print("uw3:", uw.__file__, "mode", MODE, flush=True)
uw.reset_default_model()
if MODE == "ref":
    uw.get_default_model().set_reference_quantities(
        domain_depth=q(500, "km"), material_viscosity=q(1e21, "Pa*s"),
        plate_velocity=q(5, "cm/yr"), temperature_difference=q(1000, "K"))
    mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(q(0, "km"), q(0, "km")),
                                             maxCoords=(q(500, "km"), q(500, "km")),
                                             cellSize=q(100, "km"), qdegree=3)
else:
    uw.use_strict_units(False)
    mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0),
                                             cellSize=0.2, qdegree=3)
for src in ("old", "new"):
    for name, unit in (("pc", "percent"), ("pm", "ppm")):
        f = os.path.join(DIR, f"{src}_{MODE}_ck.{name}.00000.h5")
        v = uw.discretisation.MeshVariable(f"{name}_{src}", mesh, 1, degree=1, units=unit)
        try:
            v.read_checkpoint(f, data_name=name)
            a = v.array
            a = f"{np.asarray(getattr(a,'magnitude',a)).ravel()[0]} [{getattr(a,'units','')}]"
            print("CASE " + json.dumps(dict(what=f"read_checkpoint {src}-build {name}", array=a,
                  data=float(v.data[0, 0]), expect="50 percent" if name == "pc" else "200 ppm")), flush=True)
        except Exception as e:
            print("CASE " + json.dumps(dict(what=f"read_checkpoint {src}-build {name}",
                  error=f"{type(e).__name__}: {str(e)[:240]}")), flush=True)
