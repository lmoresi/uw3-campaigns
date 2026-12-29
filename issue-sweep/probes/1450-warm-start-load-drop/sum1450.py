"""Summarise rules1450 ROW lines: per case, per rule: worst error, Newton steps,
Krylov iterations, failures, solves started from zero."""
import sys, json, collections
rows = []
for f in sys.argv[1:]:
    for line in open(f):
        if line.startswith("ROW "):
            rows.append(json.loads(line[4:]))
def key(r):
    c = r["case"]
    if c == "drop":
        return f'{r["route"]:8s} drop {r["rheo"]}' + (f' tau{r["tau"]}' if r["rheo"] == "yield" else "") + f' {r["kind"]}'
    if c == "steps":
        return f'{r["route"]:8s} 12 steps {r["rheo"]}' + (f' tau{r["tau"]}' if r["rheo"] == "yield" else "")
    if c == "hyield":
        return f'box yield ys{r["ys"]} emin{r["emin"]} cap{r["cap"]} (11 loads)'
    return f'box anomaly g{r["gamma"]} dt{r["dt"]} (11 steps)'
agg = collections.OrderedDict()
for r in rows:
    a = agg.setdefault(key(r), collections.OrderedDict()).setdefault(
        r["rule"], dict(err=0.0, newton=0, krylov=0, fail=0, z=0, n=0, tf=0))
    a["err"] = max(a["err"], r["err"]) if not r["fail"] else a["err"]
    a["newton"] += r["newton"]; a["krylov"] += r["krylov"]; a["fail"] += int(r["fail"])
    a["z"] += int(r["from_zero"]); a["n"] += 1; a["tf"] += int(r.get("tight_fail", False))
print("| case | " + " | ".join(f"{x} err / N / K / fail" for x in ("A", "B", "C", "C'")) + " | B from zero |")
print("|---|---|---|---|---|---|")
for k, d in agg.items():
    cells = []
    for rule in ("A", "B", "C", "Cp"):
        a = d.get(rule)
        cells.append("—" if a is None else f'{a["err"]:.1e} / {a["newton"]} / {a["krylov"]} / {a["fail"]}')
    b = d.get("B", {})
    tf = max(a["tf"] for a in d.values())
    print(f"| {k}{' (tight failed ×%d)' % tf if tf else ''} | " + " | ".join(cells) + f' | {b.get("z", 0)}/{b.get("n", 0)} |')
