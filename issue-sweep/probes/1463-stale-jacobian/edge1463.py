import sys, os, time, warnings
if os.environ.get("H7_PLUG"):
    sys.path.insert(0, "plug"); __import__(os.environ["H7_PLUG"])
import underworld3 as uw
warnings.simplefilter("ignore")
print("uw3:", uw.__file__, flush=True)
q = uw.quantity
def t(label, f):
    try: print(f"{label:52s} -> {f()!r}"[:200], flush=True)
    except RecursionError: print(f"{label:52s} -> RecursionError", flush=True)
    except Exception as e: print(f"{label:52s} -> {type(e).__name__}: {str(e)[:100]}", flush=True)
# one level (what #1465 covers)
L = uw.expression("L1", q(2.0, "m"), "a"); P = 2 * L
L.sym = q(3.0, "m"); t("one level, 2*L after L 2->3 m", lambda: P.value)
L.sym = 5.0; t("one level, L reassigned to a plain number", lambda: P.value)
# three deep
c = uw.expression("c3", q(2.0, "Pa"), "c"); b = uw.expression("b3", c, "b"); a = uw.expression("a3", b, "a")
P3 = 2 * a; t("three deep: type of 2*a", lambda: type(P3).__name__); t("three deep: value", lambda: P3.value)
c.sym = q(3.0, "Pa"); t("three deep after c 2->3", lambda: P3.value)
d = uw.expression("d3", q(7.0, "Pa"), "d"); b.sym = d; t("middle b -> other object d (7 Pa)", lambda: P3.value)
b.sym = q(11.0, "Pa"); t("middle b -> plain quantity 11 Pa", lambda: P3.value)
# cycle
x = uw.expression("x4", q(1.0, "Pa"), "x"); y = uw.expression("y4", x, "y")
t("cycle: x.sym = y", lambda: setattr(x, "sym", y))
t("cycle: x.value", lambda: x.value)
t("cycle: 2*x", lambda: type(2 * x).__name__)
t("cycle: (2*x).value", lambda: (2 * x).value)
# cost of a deep chain
for depth in (1, 10, 100, 1000):
    base = uw.expression(f"z0_{depth}", q(1.0, "Pa"), "z"); e = base
    for i in range(depth):
        e = uw.expression(f"z{i+1}_{depth}", e, "z")
    try:
        Pd = 2 * e
        Pd.value
        base.sym = q(2.0, "Pa")
        t0 = time.perf_counter(); n = 200
        for _ in range(n): v = Pd.value
        t1 = time.perf_counter()
        print(f"depth {depth:5d}: type {type(Pd).__name__}, value {v}, {1e6*(t1-t0)/n:.1f} us per .value", flush=True)
    except RecursionError:
        print(f"depth {depth}: RecursionError", flush=True)
    except Exception as ex:
        print(f"depth {depth}: {type(ex).__name__}: {str(ex)[:100]}", flush=True)
