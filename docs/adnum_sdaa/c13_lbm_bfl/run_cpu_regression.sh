#!/usr/bin/env bash
# CPU regression for ADNUM C13 (fixed target: TensorLBM PR #3439 @ 1649ae2ec096).
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE/src"
export PYTHONPATH=src:.
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TORCH_DEVICE_BACKEND_AUTOLOAD=0
LOG="$HERE/cpu_regression.log"
: > "$LOG"
{
  echo "=== ADNUM C13 CPU regression ==="
  echo "date: $(date -u +%FT%TZ)"
  echo "python: $(python -V 2>&1)"
  echo "torch:  $(python -c 'import torch;print(torch.__version__)')"
  echo "sha:    1649ae2ec096c547655f27677a06ffc3314c5b58 (TensorLBM PR #3439)"
  echo
  echo "### [1/3] pytest tests/test_bfl_linearization.py"
  python -m pytest -q tests/test_bfl_linearization.py 2>&1
  echo "PYTEST_EXIT=$?"
  echo
  echo "### [2/3] examples/adnum_c13.py"
  python -c "import torch_jvp_shim; import runpy; runpy.run_module('examples.adnum_c13', run_name='__main__')" 2>&1
  echo "EXAMPLE_C13_EXIT=$?"
  echo
  echo "### [3/3] examples/adnum_c13_diagnostics.py"
  python -c "import torch_jvp_shim; import runpy; runpy.run_module('examples.adnum_c13_diagnostics', run_name='__main__')" 2>&1
  echo "EXAMPLE_DIAG_EXIT=$?"
} >> "$LOG" 2>&1
echo "wrote $LOG"
tail -3 "$LOG"
