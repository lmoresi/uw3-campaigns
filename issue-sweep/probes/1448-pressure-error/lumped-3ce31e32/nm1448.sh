#!/bin/bash
# Does numbering inside the estimate matter at this head? VE and snapshot cases, check on, under the mutant.
H=$HYPERION_WORK; WT=$H/wt-h7-b90
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
SP=$WT/.pixi/envs/dev/lib/python3.12/site-packages/underworld3; F=$SP/utilities/pressure_error.py
R=$H/h7-stress/r1423; TD=$H/cache/h7-1448l-transcripts; cd $R
cp $R/pe.lumped.orig.py $F
python3 - "$F" <<'PY'
import sys; p=sys.argv[1]; s=open(p).read()
o='''    with _outside_the_numbering():
        reason = skip_reason(solver)'''
o2='''            with _outside_the_numbering():
                estimate, relative_to'''
assert s.count(o)==1 and s.count(o2)==1
s=s.replace(o,'''    with contextlib.nullcontext():
        reason = skip_reason(solver)''').replace(o2,'''            with contextlib.nullcontext():
                estimate, relative_to''')
open(p,'w').write(s)
PY
for c in ve snap; do
  timeout 1200 taskset -c 87 pixi run --manifest-path $WT/pixi.toml -e dev python p1448.py $c on $TD > nm1448_${c}_on.txt 2>&1; echo "rc=$? $c"
  cp l1448_${c}_off.txt nm1448_${c}_off.txt 2>/dev/null || cp p1448_${c}_off.txt nm1448_${c}_off.txt
  python3 cmp1448.py $c nm1448
done
cp $R/pe.lumped.orig.py $F; cd $WT; git show 3ce31e32:src/underworld3/utilities/pressure_error.py | cmp - $F && echo RESTORED
