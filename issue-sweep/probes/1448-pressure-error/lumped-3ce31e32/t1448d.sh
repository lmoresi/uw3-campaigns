#!/bin/bash
# #1448 lumped head 3ce31e32: branch tests, then each mutant of the installed copy.
H=$HYPERION_WORK; WT=$H/wt-h7-b90
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
SP=$WT/.pixi/envs/dev/lib/python3.12/site-packages/underworld3; F=$SP/utilities/pressure_error.py
R=$H/h7-stress/r1423; cd $WT
cmp src/underworld3/utilities/pressure_error.py $F && echo "installed copy matches head"
taskset -c 87 pixi run -e dev python -c "import underworld3; print('uw3:', underworld3.__file__)"
run() { echo "=== $1"; taskset -c 87 pixi run -e dev python -m pytest -p no:cacheprovider --basetemp=$H/cache/h3/pytest/h7-1448l-$1 -q --tb=line -p no:warnings tests/test_1448_stokes_pressure_error_estimate.py 2>&1 | grep -E "^/|passed|failed|error" | sed 's|^/[^ ]*/tests/||' | cut -c1-220; }
run BASE
cp $F $R/pe.lumped.orig.py
fm() { cp $R/pe.lumped.orig.py $F; python3 - "$F" "$2" "$3" <<'PY' || { echo "=== $1 MUTANT NOT APPLIED"; return; }
import sys; p,o,n=sys.argv[1:]; s=open(p).read(); assert s.count(o)==1,(o,s.count(o)); open(p,'w').write(s.replace(o,n))
PY
run $1; }
fm M_demean '            error -= _global_sum(error.sum()) / count' '            pass'
fm M_refresh '    if cache is None or cache[0] != state:' '    if cache is None:'
fm M_key_no_coords '    digest.update(np.ascontiguousarray(mesh.X.coords))' '    pass'
fm M_grad_skip_off '    if gradient:' '    if False:'
fm M_no_deriv_check '        if isinstance(e, (UnderworldAppliedFunctionDeriv, sympy.Derivative)):' '        if isinstance(e, sympy.Derivative):'
fm M_expr_not_followed '            stack.append(inner)
            continue' '            continue'
fm M_doubt_reads_clean '        if not isinstance(e, sympy.Basic):
            return True' '        if not isinstance(e, sympy.Basic):
            continue'
fm M_scale_1 'LUMPED_SCALE = 2.0' 'LUMPED_SCALE = 1.0'
fm M_scale_4 'LUMPED_SCALE = 2.0' 'LUMPED_SCALE = 4.0'
fm M_no_penalty '    eta = eta + solver._grad_div_coefficient()' '    eta = eta'
fm M_no_constraint '    if g0 is not None:' '    if False:'
fm M_history_stale '        history[-1] = updated' '        pass'
fm M_report_not_attached '    solver._solve_report = updated' '    pass'
fm M_rewarn_every '    if last is not None and estimate < REWARN_FACTOR * last:' '    if False:'
fm M_warn_unconverged '    if estimate is None or not solver._last_solve_converged:' '    if estimate is None:'
fm M_dgp_not_skipped '    if not p.continuous and p.degree >= 1 and solver.mesh.isSimplex:' '    if False:'
fm M_inertia_not_skipped '    if getattr(solver.Unknowns, "DuDt", None) is not None:' '    if False:'
fm M_dynamic_always '            if dynamic > float(solver.tolerance) * total:' '            if True:'
fm M_total_always '            if dynamic > float(solver.tolerance) * total:' '            if False:'
fm M_numbered_inside '            with _outside_the_numbering():
                estimate, relative_to' '            with contextlib.nullcontext():
                estimate, relative_to'
fm M_failure_escapes '        except Exception as exc:
            failure = exc' '        except ZeroDivisionError as exc:
            failure = exc'
fm M_failure_said_every '            if not solver._pressure_error_failure_said:' '            if True:'
fm M_off_switch_ignored '    if not getattr(solver, "check_pressure_error", True):' '    if False:'
fm M_threshold_10x 'PRESSURE_ERROR_WARNING_THRESHOLD = 1.0e-2' 'PRESSURE_ERROR_WARNING_THRESHOLD = 1.0e-1'
cp $R/pe.lumped.orig.py $F; git show 3ce31e32:src/underworld3/utilities/pressure_error.py | cmp - $F && echo RESTORED
