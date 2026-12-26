#!/bin/bash
H=$HYPERION_WORK; WT=$H/wt-h7-b90
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
export PYTHONPATH=$H/h7-stress/r1423/plugins
F=$WT/.pixi/envs/dev/lib/python3.12/site-packages/underworld3/swarm.py
cd $WT
T="tests/test_1443_proxy_amplification_gate.py tests/test_1403_swarm_proxy_empty.py"
run() { echo "=== $1"; taskset -c 87 pixi run -e dev python -m pytest -p no:cacheprovider -p mut1443 --basetemp=$H/cache/h3/pytest/h7-1443-$1 -q --tb=line -p no:warnings $T 2>&1 | grep -E "^/|passed|failed|mut1443" | cut -c1-220; }
MUT= run base
for m in M1 M2 M3 M6; do MUT=$m run $m; done
cp $F $H/h7-stress/r1423/swarm.orig.py
python3 - "$F" <<'PY'
import sys; p=sys.argv[1]; s=open(p).read()
old="""                        amplification_limit=(rbf_stencil.PROXY_AMPLIFICATION_LIMIT
                                             if full_order == 1 else None),"""
assert s.count(old)==1; open(p,'w').write(s.replace(old,"                        amplification_limit=None,"))
PY
MUT= run M4_empty_path_ungated
cp $H/h7-stress/r1423/swarm.orig.py $F
git show 7b39c732:src/underworld3/swarm.py | cmp - $F && echo RESTORED
