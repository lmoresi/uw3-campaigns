import json, sys
for f in sys.argv[1:]:
    n = 0
    for l in open(f):
        if not l.startswith('{'): continue
        r = json.loads(l); n += 1
        if 'ref_check_1e11_vs_1e12' in r: print(f"  [{r['cfg']} c={r['contrast']:.0e} ref 1e-11 vs 1e-12: {r['ref_check_1e11_vs_1e12']:.1e}, ref conv {r['ref_converged']}]"); continue
        if r['cfg'] == 'cost': print(r); continue
        lum = r['lumped'] if isinstance(r['lumped'], str) else format(r['lumped'], '.2e')
        print(f"{r['cfg']:7s} c={r['contrast']:.0e} tol={r['tol']:.0e} true={r['true']:.2e} est={r['est']:.2e} lump={lum} ratio={r['ratio'] if r['ratio'] is None else format(r['ratio'],'.2f')} rel={r['rel_to'][:3]} warn={str(r['warned'])[0]} FA={str(r['false_alarm'])[0]} conv={str(r['converged'])[0]} its={r['its']}")
    if n == 0:
        print(f, "NO ROWS"); print(''.join(open(f).readlines()[-6:])[:1500])
