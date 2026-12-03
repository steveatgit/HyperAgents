#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export MPLCONFIGDIR="${TMPDIR:-/tmp}/hyperagents-matplotlib"
# Use the active Docker context, including Docker Desktop on macOS.
export DOCKER_HOST="$(docker context inspect --format '{{.Endpoints.docker.Host}}')"
PYTHON=.venv/bin/python
run_id="${1:-codex_$(date +%Y%m%d_%H%M%S)}"
mkdir -p outputs
"$PYTHON" -u scripts/codex_bridge.py > "outputs/${run_id}_bridge.log" 2>&1 &
bridge_pid=$!
trap 'kill "$bridge_pid" 2>/dev/null || true' EXIT
for split in train val; do
  name="initial_paper_review_filtered_100_${split}_0"
  "$PYTHON" -m domains.harness --domain paper_review \
    --subset "_filtered_100_${split}" --num_samples 2 --num_workers 1 --run_id "$name"
  "$PYTHON" -m domains.report --domain paper_review --dname "outputs/$name"
done
"$PYTHON" -u generate_loop.py --domains paper_review --max_generation 1 \
  --eval_samples 2 --eval_workers 1 --skip_staged_eval --run_id "$run_id"
"$PYTHON" - "$run_id" <<'PY'
import json
from pathlib import Path
import sys
root = Path('outputs') / ('generate_' + sys.argv[1]) / 'gen_1'
metadata = json.loads((root / 'metadata.json').read_text())
assert metadata.get('parent_agent_success'), metadata
assert metadata.get('valid_parent'), metadata
patches = metadata['curr_patch_files']
assert patches and all(Path(p).stat().st_size for p in patches)
for split in ('paper_review_eval', 'paper_review_eval_val'):
    report = json.loads((root / split / 'report.json').read_text())
    assert report['total'] == 2, report
print('Verified one generation: model-produced patch, evaluation, archive metadata')
PY
