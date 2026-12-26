import json, sys
for f in sys.argv[1:]:
    for l in open(f):
        if not l.startswith('{'): continue
        r = json.loads(l)
        F0 = r['F0'] or 0.0
        fr = r.get('fnorm')
        print(f"{r['route'][:3]} {r['case']:22s} {r['rule']:7s} trig={str(r['B_triggers'])[0]} refok={str(r['ref_conv'])[0]} conv={str(r['conv'])[0]} N={r['newton']:2d} lin={r['lin']:5d} t={r['t']:6.2f} eu={r['err_u']:.1e} ep={r['err_p']:.1e} fn/F0={(fr/F0 if fr is not None and F0 else float('nan')):.1e} Fx0/F0={(r['Fx0']/F0 if F0 else float('inf')):.1e}")
