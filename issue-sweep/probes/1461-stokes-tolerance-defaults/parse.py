"""Summarise bench1461 output: per marked solve, inner applications, iterations, caps."""
import re, sys
from collections import defaultdict
rx = re.compile(r"fieldsplit_(pressure|velocity)_ solve (?:converged|did not converge) due to (\w+) iterations (\d+)")
cur = None
for line in open(sys.argv[1]):
    if line.startswith("MARK "):
        cur = line.split()[1:3]; stats = defaultdict(lambda: [0, 0, 0, 0]); continue
    m = rx.search(line)
    if m and cur:
        st = stats[m.group(1)]; n = int(m.group(3))
        st[0] += 1; st[1] += n; st[2] += int(m.group(2) == "DIVERGED_ITS" or n >= 200); st[3] = max(st[3], n)
        continue
    if line.startswith("ENDMARK "):
        parts = " ".join(f"{k}: apps={v[0]} its={v[1]} max={v[3]} capped={v[2]}" for k, v in sorted(stats.items()))
        print(line.strip(), "|", parts); cur = None; continue
    if line.startswith("RESULT"):
        print(line.strip())
