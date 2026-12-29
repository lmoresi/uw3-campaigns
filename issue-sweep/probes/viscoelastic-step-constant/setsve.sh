#!/bin/bash
H=$HYPERION_WORK; WT=$H/wt-h7-b90; TAG=$1
export PATH=$WT/.pixi/envs/dev/bin:$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
cd $WT; .pixi/envs/dev/bin/python -c "import underworld3; print('uw3:', underworld3.__file__)"; git log -1 --format=%h
echo "=== elastic and solid-law files, $TAG"
timeout 6900 taskset -c 87 .pixi/envs/dev/bin/python -m pytest -q -p no:cacheprovider --basetemp=$H/cache/h3/pytest/h7-ve-$TAG tests/test_140*.py tests/test_141*.py -rfE 2>&1 | grep -E "passed|failed|FAILED|ERROR"
