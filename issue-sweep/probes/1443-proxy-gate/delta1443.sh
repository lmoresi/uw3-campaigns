#!/bin/bash
H=$HYPERION_WORK; WT=$H/wt-h7-b90
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
export PYTHONPATH=$H/h7-stress/r1423/plugins
cd $WT && git checkout -q --detach a07f0e5f && git log -1 --format=%H
touch src/underworld3/cython/*.pyx src/underworld3/function/*.pyx src/underworld3/*.pyx
taskset -c 87 pixi run -e dev build > $H/h7-stress/r1423/delta1443_build.log 2>&1; echo "build rc=$?"
SP=$WT/.pixi/envs/dev/lib/python3.12/site-packages/underworld3
for f in swarm.py adaptivity.py utilities/rbf_stencil.py; do cmp src/underworld3/$f $SP/$f && echo "installed $f matches head"; done
taskset -c 87 pixi run -e dev python -c "import underworld3; print(underworld3.__file__)"
T="tests/test_1443_proxy_amplification_gate.py tests/test_1403_swarm_proxy_empty.py"
run() { echo "=== $1"; taskset -c 87 pixi run -e dev python -m pytest -p no:cacheprovider -p mut1443 --basetemp=$H/cache/h3/pytest/h7-1443d-$1 -q --tb=line -p no:warnings $T 2>&1 | grep -E "^/|passed|failed|mut1443" | sed 's|^/[^ ]*/tests/||' | cut -c1-220; }
echo "=== proxy/adaptivity regression set"
taskset -c 87 pixi run -e dev python -m pytest -p no:cacheprovider --basetemp=$H/cache/h3/pytest/h7-1443d-reg -q -p no:warnings tests/test_1443_proxy_amplification_gate.py tests/test_1403_swarm_proxy_empty.py tests/test_0117_swarm_proxy_weight_cache.py tests/test_0506_swarm_proxy_linear_exact.py $(ls tests/test_*adapt*.py tests/test_*proxy*.py 2>/dev/null | sort -u) 2>&1 | tail -3
MUT= run base
for m in M1 M2 M3 M6; do MUT=$m run $m; done
fmut() { # name file old new
  cp $SP/$2 $H/h7-stress/r1423/fmut.orig
  python3 - "$SP/$2" "$3" "$4" <<'PY'
import sys; p,old,new=sys.argv[1:]; s=open(p).read()
assert s.count(old)==1,(old,s.count(old)); open(p,'w').write(s.replace(old,new))
PY
  MUT= run $1
  cp $H/h7-stress/r1423/fmut.orig $SP/$2; git show a07f0e5f:src/underworld3/$2 | cmp - $SP/$2 && echo "RESTORED $2"
}
fmut D1_mesh2mesh_gated adaptivity.py "_rbf_to_meshVar(meshVar1, gated=False)" "_rbf_to_meshVar(meshVar1, gated=True)"
fmut D2_operator_ignores_gated swarm.py "limit = rbf_stencil.PROXY_AMPLIFICATION_LIMIT if gated and order == 1 else None" "limit = rbf_stencil.PROXY_AMPLIFICATION_LIMIT if order == 1 else None"
fmut D3_empty_path_ignores_gated swarm.py "                                             if gated and full_order == 1 else None)," "                                             if full_order == 1 else None),"
fmut D4_cache_key_drops_limit swarm.py "key = (meshVar.degree, meshVar.continuous, nnn, p, order, limit)" "key = (meshVar.degree, meshVar.continuous, nnn, p, order)"
