"""Trace where the plain UWexpression '(1*\\eta)' / '(1/\\eta)' are created on 0bdf2113."""
import traceback, sys
import underworld3 as uw
from underworld3.function import expressions as E
_init = E.UWexpression.__init__
seen = set()
FLAG = [False]
def init(self, name, *a, **k):
    n = str(name)
    if (n.startswith("(1*") or n.startswith("(1/")) and type(self) is E.UWexpression and n not in seen and FLAG[0] and n.endswith('eta)'):
        pass
    if (n.startswith("(1*") or n.startswith("(1/")) and FLAG[0] and n.endswith('eta)'):
        print(f"=== {type(self).__name__} {n!r} created; args[0] type={type(a[0]).__name__ if a else None}", flush=True)
        st = traceback.extract_stack()[:-1]
        for fr in st[-22:]:
            if "site-packages/sympy" in fr.filename and "underworld3" not in fr.filename:
                print(f"   sympy {fr.filename.split('site-packages/')[-1]}:{fr.lineno} {fr.name}")
            else:
                print(f"   {fr.filename.split('site-packages/')[-1]}:{fr.lineno} {fr.name}: {fr.line}")
    return _init(self, name, *a, **k)
E.UWexpression.__init__ = init
src = open("why1463.py").read().split("show(\"before\")")[0]
_SA, _SB = src.split("# 2. inside a solver")
exec(_SA)
FLAG[0] = True
exec(_SB)
