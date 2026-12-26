#!/bin/bash
# usage: run_tests.sh <worktree> <tag> [pytest args...]
H=$HYPERION_WORK
WT=$1; TAG=$2; shift 2
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
cd $WT
echo "head $(git log -1 --format=%h) dirty: $(git status --short src | wc -l)"
taskset -c 87 pixi run -e dev python -c "import underworld3; print(underworld3.__file__)"
taskset -c 87 pixi run --manifest-path $WT/pixi.toml -e dev python -m pytest -p no:cacheprovider --basetemp=$H/cache/h3/pytest/h7-1423-$TAG -q "$@" 2>&1 | tail -80
