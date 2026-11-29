"""Rule (B) as a classifier over the 107 adversarial rows, against the shift rule's
ground truth. Plain SymPy symbols stand for the named expressions (UWexpression is
a SymPy Symbol, so the trees are built and auto-simplified alike)."""
import itertools, random, sys
import sympy as sp

R = lambda n: sp.Symbol(n, real=True)
# offset points (unit), kelvin constants, contrasts, deltas, other constants
P = {n: "degC" for n in ("T1", "T2", "T3", "Ts", "Tm", "T0", "T40")}
P["TF"] = "degF"
T1, T2, T3, Ts, Tm, T0, T40, TF = (R(n) for n in ("T1", "T2", "T3", "Ts", "Tm", "T0", "T40", "TF"))
TK, DK = R("TK"), R("DK")                      # kelvin constants (absolute or contrast)
dT, dF = R("dT"), R("dF")                      # delta quantities
a, b, c, k, z, one, rga, kap, eta0, Ea, Rg = (R(n) for n in
    ("alpha", "b", "c", "k", "z", "one", "rga", "kap", "eta0", "Ea", "Rg"))
x, y, gx = R("x"), R("y"), R("gx")             # coordinates, a gradient
TfU, TfK, TfC, Tg, C = R("TfU"), R("TfK"), R("TfC"), R("Tg"), R("C")   # fields
FIELD = {"TfU": "unitless", "TfK": "K", "TfC": "degC", "Tg": "K", "C": "unitless"}
KCONST = {"TK", "DK"}
POINT_SYMS = {sp.Symbol(n, real=True) for n in P} | {TfC}

def unit_of(s):
    if s.name in P: return P[s.name]
    if s.name == "TfC": return "degC"
    return None

# ---------- ground truth: the shift rule, sampled -------------------------------
def truth(e):
    syms = sorted(e.free_symbols, key=str)
    pts = [s for s in syms if s in POINT_SYMS]
    if not pts:
        return "no point"
    kc = [s for s in syms if s.name in KCONST]
    kf = [s for s in syms if FIELD.get(s.name) == "K"]
    uf = [s for s in syms if FIELD.get(s.name) == "unitless"]
    rnd = random.Random(7)
    def subsets(xs):
        out = []
        for r in range(len(xs) + 1):
            out += [frozenset(c) for c in itertools.combinations(xs, r)]
        return out
    for sk in subsets(kc):
        for sf in subsets(kf):
            for su in subsets(uf):
                shifting = set(pts) | sk | sf | su
                allk = (sk == frozenset(kc)) and (sf == frozenset(kf))
                ok0 = oks = True
                for trial in range(10):
                    base = {s: (sp.Rational(rnd.randint(-700, 4200), 7) if (s in pts or s.name in KCONST or s.name in FIELD) else sp.Rational(rnd.randint(2, 17), 10)) for s in syms}
                    for sv in (sp.Rational(373, 10), sp.Rational(-119, 10)):
                        moved = {s: (base[s] + sv if s in shifting else base[s]) for s in syms}
                        try:
                            v0 = complex(e.xreplace(base).evalf(30)); v1 = complex(e.xreplace(moved).evalf(30))
                        except Exception:
                            return "undefined"
                        d = v1 - v0; scale = max(abs(v0), abs(v1), 1e-300)
                        tol = 1e-12 * min(abs(float(sv)), scale)
                        if abs(d) > tol: ok0 = False
                        if abs(d - float(sv)) > tol: oks = False
                if ok0 or (oks and allk):
                    return "taken"
    return "refused"

# ---------- rule (B) --------------------------------------------------------------
def rule_b(e, fields_pair):
    """An offset point may appear only (i) as the whole value, or (ii) as one side
    of a direct difference with another point of the same offset unit (variant
    'fields': or with a temperature field) -- anywhere, before expansion."""
    if e in POINT_SYMS:
        return "taken"
    pairable = lambda q, unit: (q in POINT_SYMS and unit_of(q) == unit) or (
        fields_pair and q.name in FIELD and FIELD[q.name] in ("unitless", "K", "degC"))
    def difference_side(add, p):
        if not isinstance(add, sp.Add) or len(add.args) != 2:
            return False
        u, v = add.args
        neg = lambda t: t.could_extract_minus_sign() and (-t)
        for left, right in ((u, v), (v, u)):
            if left == p and right.could_extract_minus_sign():
                q = -right
                if q.is_Symbol and pairable(q, unit_of(p)): return True
            if left.could_extract_minus_sign() and -left == p:
                if right.is_Symbol and pairable(right, unit_of(p)): return True
        return False
    ok = True
    def walk(node, parent):
        nonlocal ok
        if node in POINT_SYMS:
            # p itself (as +p), or -p as Mul(-1, p) whose parent is the Add
            if parent is not None and difference_side(parent, node):
                return
            ok = False
            return
        if isinstance(node, sp.Mul) and len(node.args) == 2 and node.args[0] == -1 and node.args[1] in POINT_SYMS:
            if parent is not None and difference_side(parent, node.args[1]):
                return
            ok = False
            return
        for arg in node.args:
            walk(arg, node)
    walk(e, None)
    return "taken" if ok else "refused"

# ---------- rows ------------------------------------------------------------------
ROWS = [
 # test_0799 taken (round 2-6)
 ("point", T1), ("difference", T2 - T1), ("difference*2", (T2 - T1) * 2), ("0.5*difference", 0.5 * (T2 - T1)),
 ("difference/1300", (T2 - T1) / 1300), ("Mul(2,difference)", sp.Mul(2, T2 - T1)), ("alpha*difference", a * (T2 - T1)),
 ("average", sp.Add(T1, T2) * sp.Rational(1, 2)), ("alpha*delta", a * dT), ("TK-T1", TK - T1), ("T1-TK", T1 - TK),
 ("ratio of differences", (T3 - T1) / (T2 - T1)), ("difference squared", (T2 - T1) ** 2), ("Abs", sp.Abs(T1 - T2)),
 ("sqrt", sp.sqrt(T2 - T1)), ("Max", sp.Max(T1, T2)), ("Min", sp.Min(T1, T2)), ("average of three", (T1 + T2 + T3) / 3.0),
 ("exp of a difference", sp.exp(-(T2 - T1) / 1000)), ("difference/DK", (T2 - T1) / DK), ("TK*difference/DK", TK * (T2 - T1) / DK),
 ("(T1+TK)/2", (T1 + TK) / 2), ("tanh", sp.tanh((T2 - T1) / 10)), ("erf", sp.erf((T2 - T1) / 10)),
 ("rational in a difference", (T2 - T1) / (1 + (T2 - T1) ** 2)),
 ("Piecewise in exp", sp.exp(sp.Piecewise((T2 - T1, T2 > T1), (0, True)) / 100)),
 ("1.1*T2-0.1*T3-T1", 1.1 * T2 - 0.1 * T3 - T1), ("T1+dT (point plus delta)", T1 + dT), ("T1-dT", T1 - dT),
 ("TF+dF", TF + dF), ("alpha*(T2-TK)/DK", a * (T2 - TK) / DK), ("TK*T2/TK", TK * T2 / TK),
 ("alpha*(T2-TK)*Tg", a * (T2 - TK) * Tg),
 # coordinates
 ("Piecewise points on x", sp.Piecewise((T1, x < 0.5), (T2, True))), ("x*T1+(1-x)*T2", x * T1 + (1 - x) * T2),
 ("sin2 T1 + cos2 T2", sp.sin(x) ** 2 * T1 + sp.cos(x) ** 2 * T2), ("x*(T2-T1)", x * (T2 - T1)),
 # fields
 ("rga*(TfU-T0)", rga * (TfU - T0)), ("rga*(TfK-T0)", rga * (TfK - T0)), ("rga*(TfC-T0)", rga * (TfC - T0)),
 ("c*(TfK-T0)/DK", c * (TfK - T0) / DK), ("c*DK*(TfK-T0)/DK", c * DK * (TfK - T0) / DK),
 ("C*(T2-T1) unitless C", C * (T2 - T1)), ("TfU+T1 (unitless)", TfU + T1),
 ("FK exp(-b*(TfU-T0))", sp.exp(-b * (TfU - T0))), ("FK exp(-b*(TfK-T0))", sp.exp(-b * (TfK - T0))),
 ("kap*(1+b*(TfK-T0))*(1+x)", kap * (1 + b * (TfK - T0)) * (1 + x)), ("kap*(1+b*(T1-T0))*(1+x)", kap * (1 + b * (T1 - T0)) * (1 + x)),
 ("mixed: exp(-Ea/(R*TfK))*(1+b*(T1-T0))", sp.exp(-Ea / (Rg * TfK)) * (1 + b * (T1 - T0))),
 ("Arrhenius on K field + c*(T2-T1)", sp.exp(-Ea / (Rg * TfK)) + c * (T2 - T1)),
 ("tanh((TfK-T0)/10)", sp.tanh((TfK - T0) / 10)), ("Piecewise on TfK>T0", sp.Piecewise((TfK - T0, TfK > T0), (0, True))),
 ("Max(0, TfK-T0)", sp.Max(0, TfK - T0)), ("sqrt(Abs(TfK-T0))", sp.sqrt(sp.Abs(TfK - T0))),
 ("VEP yield 0.3+1e-3*(T2-T1)", 0.3 + 1e-3 * (T2 - T1)), ("VEP yield 0.3*(1+b*(T1-T0))", 0.3 * (1 + b * (T1 - T0))),
 # H1's r6 false-refusal battery: expanded forms
 ("1 + k*TfU - k*T0", 1 + k * TfU - k * T0), ("1 + k*TfK - k*T0", 1 + k * TfK - k * T0),
 ("k*TfK - k*T0", k * TfK - k * T0), ("alpha*T2 - alpha*T1", a * T2 - a * T1),
 ("sum of 5 k_i*(Tf-T0) factored", sum(R(f"k{i}") * (TfK - T0) for i in range(5))),
 ("sum of 5 (k_i*Tf - k_i*T0) expanded", sum(R(f"k{i}") * TfK - R(f"k{i}") * T0 for i in range(5))),
 ("product of 3 (1+k_i*(Tf-T0))", sp.Mul(*[1 + R(f"k{i}") * (TfK - T0) for i in range(3)])),
 ("product of 3 (1+k_i*Tf-k_i*T0)", sp.Mul(*[1 + R(f"k{i}") * TfK - R(f"k{i}") * T0 for i in range(3)])),
 ("(T2-T1)*(T3-T1)", (T2 - T1) * (T3 - T1)), ("T2-T1 + T3-Ts", T2 - T1 + T3 - Ts),
 ("(T-Ts)/(Tm-Ts)", (T1 - Ts) / (Tm - Ts)), ("T1*T2 - T2*T1", T1 * T2 - T2 * T1), ("T1 + 0*T2", T1 + 0 * T2),
 ("sin2*T1+cos2*T2 point", sp.sin(x) ** 2 * T1 + sp.cos(x) ** 2 * T2), ("Heaviside(T2-T1)", sp.Heaviside(T2 - T1)),
 ("T40 - T1 (point less point)", T40 - T1), ("TF - T1 (degF less degC)", TF - T1),
 ("gx*(T2-T1)", gx * (T2 - T1)), ("(TfK-T0)*TK/DK", (TfK - T0) * TK / DK),
 ("exp(-Ea/(R*TK))*(T2-T1)", sp.exp(-Ea / (Rg * TK)) * (T2 - T1)),
 # refused (should be)
 ("2*T", 2 * T1), ("alpha*T", a * T1), ("T*T", T1 * T2), ("T**2", T1 ** 2), ("1/T", 1 / T1), ("exp(T)", sp.exp(T1 / 1000)),
 ("sin(T)", sp.sin(T1)), ("Arrhenius degC", sp.exp(-Ea / (Rg * T1))), ("alpha*(T1+dT)", a * (T1 + dT)),
 ("-T", -T1), ("condition T1>300", sp.Piecewise((1.0, T1 > 300), (0.0, True))), ("T1+TK", T1 + TK),
 ("one*T1", one * T1), ("z*T1", z * T1), ("log(T1-10)", sp.log(T1 - 10)), ("sqrt(T1-400)", sp.sqrt(T1 - 400)),
 ("acos(T1/300)", sp.acos(T1 / 300)), ("sin(16 pi T)", sp.sin(16 * sp.pi * T1)), ("1e15+2T", 1e15 + 2 * T1),
 ("difference under condition on point", sp.Piecewise((T2 - T1, T1 > 25), (0, True))),
 ("regional scaled point", c * sp.Piecewise((T3 - T1, x < 0.5), (T1, True))), ("taper", sp.Max(0, x - 0.9) * T1),
 ("(x-0.6)*T", (x - 0.6) * T1), ("one branch scaled", sp.Piecewise((2 * T1, x < 0.5), (T1, True))),
 ("Max(T1,25)", sp.Max(T1, 25)), ("T1*(1+1e-9)", T1 * (1 + 1e-9)), ("TfU*T0", TfU * T0), ("TfK*T1/TK", TfK * T1 / TK),
 ("T1+TfK", T1 + TfK), ("(1+b*TfK)*(TfK-T0)", (1 + b * TfK) * (TfK - T0)), ("exp(-Ea/(R*TfC))", sp.exp(-Ea / (Rg * TfC))),
 ("gx*T1", gx * T1), ("VEP yield 0.3*(1+b*T0)", 0.3 * (1 + b * T0)), ("VEP viscosity 1+b*T0", 1 + b * T0),
 ("T1*TK/DK", T1 * TK / DK), ("2*T1-T2", 2 * T1 - T2), ("T1+T2-T3", T1 + T2 - T3),
]

if __name__ == "__main__":
    import collections
    out = []
    for name, e in ROWS:
        t = truth(e)
        bs, bf = rule_b(e, False), rule_b(e, True)
        out.append((name, str(e)[:60], t, bs, bf))
    w = sys.stdout.write
    w("| # | Form | As SymPy builds it | Truth | (B) strict | (B) fields |\n|---|---|---|---|---|---|\n")
    for i, (n, s, t, bs, bf) in enumerate(out, 1):
        w(f"| {i} | {n} | `{s}` | {t} | {bs} | {bf} |\n")
    for col, label in ((3, "strict"), (4, "fields")):
        cnt = collections.Counter((r[2], r[col]) for r in out)
        w(f"\n{label}: " + ", ".join(f"truth {t} -> {v}: {n}" for (t, v), n in sorted(cnt.items())) + "\n")
