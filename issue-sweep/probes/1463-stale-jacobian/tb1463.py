import sys, traceback, sympy, underworld3 as uw
from underworld3.function import expressions as E
sys.argv = ["j1463.py", "standard", "units"]
src = open("j1463.py").read(); src = src[:src.index("def dense(")]
print("uw3:", uw.__file__)
seen = set()
for meth in ("__mul__", "__rmul__", "__truediv__", "__rtruediv__"):
    orig = getattr(E.UWexpression, meth)
    def wrap(self, other, _o=orig, _m=meth):
        out = _o(self, other)
        if isinstance(out, E.UWexpression) and out is not self and isinstance(other, (int, float)):
            st = traceback.extract_stack(limit=12)[:-1]
            key = (_m, str(getattr(out, "name", "")), tuple((f.filename.split("underworld3/")[-1], f.lineno) for f in st[-4:]))
            if key not in seen:
                seen.add(key)
                print("SNAPSHOT", _m, repr(other), "->", out.name, "value", getattr(out, "value", None))
                for f in st[-6:]:
                    print("    ", f.filename.split("underworld3/")[-1], f.lineno, f.name, "|", (f.line or "")[:110])
        return out
    setattr(E.UWexpression, meth, wrap)
exec(src)
st, eta = make(1.0, "a")
st.solve(zero_init_guess=True)
