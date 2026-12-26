import json, sys
c = sys.argv[1]
def load(m):
    rows, other = [], {}
    for l in open(f"p1448_{c}_{m}.txt"):
        if l.startswith("ROW "): rows.append(json.loads(l[4:]))
        for k in ("TRANSCRIPT", "WARNINGS", "PETSC_OPTIONS"):
            if l.startswith(k + " "): other[k] = l[len(k) + 1:].strip()
    return rows, other
(a, oa), (b, ob) = load("on"), load("off")
bad = []
if len(a) != len(b): bad.append(f"row count {len(a)} vs {len(b)}")
for ra, rb in zip(a, b):
    for k in sorted(set(ra) | set(rb)):
        if k == "est": continue
        if ra.get(k) != rb.get(k): bad.append(f"{ra.get('tag')}.{k}: on={ra.get(k)} off={rb.get(k)}")
if oa.get("TRANSCRIPT") != ob.get("TRANSCRIPT"): bad.append(f"transcript on={oa.get('TRANSCRIPT','')[:300]} off={ob.get('TRANSCRIPT','')[:300]}")
print(f"== {c}: {'IDENTICAL' if not bad else 'DIFFERS'}  options on/off {oa.get('PETSC_OPTIONS')}/{ob.get('PETSC_OPTIONS')}  warnings on {len(json.loads(oa.get('WARNINGS','[]')))}")
print("   est:", [ (r['tag'], r.get('est')) for r in a if 'est' in r])
for x in bad: print("   ", x[:400])
