#!/usr/bin/env bash
# merge_master 常驻守护（机制替身：不依赖任何人类会话，也不依赖任何 AI 协调者会话）
#
# 三种跑法都在本脚本里：
#   ./daemon.sh plan       只判不并（巡检/证据固化）
#   ./daemon.sh execute    真的合并 + 回写（治理动作，需 TP_MM_ALLOW_EXECUTE=1）
#   ./daemon.sh loop       常驻：每 interval 秒一轮，心跳落 heartbeat.json
#
# 为什么是容器/setsid 而不是「某个 agent 会话里的一个进程」：
#   owner 渐退令要求机制在「明天没有人类来」时继续跑。会话会被回收、agent 会
#   换模型，只有脱离会话的 daemon（restart=always + 心跳 + 审计链）才谈得上
#   independent。审计链与回滚规格是本脚本产出的两部分证据。
set -uo pipefail

ROOT="${TP_REPO_ROOT:-$(cd "$(dirname "$0")/../.." && pwd)}"
OUT="${TP_MM_OUTDIR:-$ROOT/artifacts/merge_master}"
INTERVAL="${TP_MM_INTERVAL:-300}"
REPOS="${TP_MM_REPOS:-TensorPlatform}"
MODE="${1:-plan}"

# Treat repository configuration as data, never as additional CLI flags/globs.
if [[ "$REPOS" == *$'\n'* || "$REPOS" == *$'\r'* ]]; then
  echo "refused: TP_MM_REPOS must be a space-separated list of repository names" >&2
  exit 2
fi
read -r -a repo_args <<< "$REPOS"
if [ "${#repo_args[@]}" -eq 0 ]; then
  echo "refused: TP_MM_REPOS contains no repository names" >&2
  exit 2
fi
for repo in "${repo_args[@]}"; do
  if [[ ! "$repo" =~ ^[a-zA-Z0-9_.][a-zA-Z0-9_.-]*$ || "$repo" == "." || "$repo" == ".." ]]; then
    echo "refused: invalid repository name in TP_MM_REPOS" >&2
    exit 2
  fi
done

cd "$ROOT" || exit 14
mkdir -p "$OUT"

common=(--repos "${repo_args[@]}" --outdir "$OUT" --audit "$OUT/audit.jsonl"
        --max-merges "${TP_MM_MAX_MERGES:-3}"
        --max-mutations "${TP_MM_MAX_MUTATIONS:-8}")

# Exact required check names, one per line. Preserve spaces and treat values as data.
if [[ -n "${TP_MM_REQUIRED_CHECKS:-}" ]]; then
  while IFS= read -r check; do
    if [[ ! "$check" =~ [^[:space:]] || "$check" == *$'\r'* ]]; then
      echo "refused: TP_MM_REQUIRED_CHECKS contains an invalid check name" >&2
      exit 2
    fi
    common+=("--required-check=$check")
  done <<< "$TP_MM_REQUIRED_CHECKS"
fi

# Forward the existing per-repository workflow ID manifest to the CLI.
# Use a single quoted argument: paths may contain spaces or start with "-".
# The CLI validates JSON, IDs and repository coverage before evaluation.
if [[ -n "${TP_MM_WORKFLOW_MANIFEST:-}" ]]; then
  if [[ "$TP_MM_WORKFLOW_MANIFEST" == *
  plan)
    exec python3 -m tools.merge_master.cli plan "${common[@]}" \
         --include-recent "${TP_MM_RECENT:-10}" --out plan.json
    ;;
  execute)
    if [ "${TP_MM_ALLOW_EXECUTE:-0}" != "1" ]; then
      echo "refused: 执行合并需显式 TP_MM_ALLOW_EXECUTE=1（治理动作阈值）" >&2
      exit 2
    fi
    exec python3 -m tools.merge_master.cli cycle "${common[@]}" --execute
    ;;
  loop)
    execute_args=()
    if [ "${TP_MM_ALLOW_EXECUTE:-0}" = "1" ]; then
      execute_args=(--execute)
    fi
    exec python3 -m tools.merge_master.cli daemon "${common[@]}" \
         --interval "$INTERVAL" "${execute_args[@]}"
    ;;
  selfcheck)
    exec python3 -m tools.merge_master.cli selfcheck --repos "${repo_args[@]}" \
         --audit "$OUT/audit.jsonl"
    ;;
  verify)
    exec python3 -m tools.merge_master.cli verify-audit --audit "$OUT/audit.jsonl"
    ;;
  *)
    echo "usage: $0 {plan|execute|loop|selfcheck|verify}" >&2
    exit 14
    ;;
esac
\n'* || "$TP_MM_WORKFLOW_MANIFEST" == *
  plan)
    exec python3 -m tools.merge_master.cli plan "${common[@]}" \
         --include-recent "${TP_MM_RECENT:-10}" --out plan.json
    ;;
  execute)
    if [ "${TP_MM_ALLOW_EXECUTE:-0}" != "1" ]; then
      echo "refused: 执行合并需显式 TP_MM_ALLOW_EXECUTE=1（治理动作阈值）" >&2
      exit 2
    fi
    exec python3 -m tools.merge_master.cli cycle "${common[@]}" --execute
    ;;
  loop)
    execute_args=()
    if [ "${TP_MM_ALLOW_EXECUTE:-0}" = "1" ]; then
      execute_args=(--execute)
    fi
    exec python3 -m tools.merge_master.cli daemon "${common[@]}" \
         --interval "$INTERVAL" "${execute_args[@]}"
    ;;
  selfcheck)
    exec python3 -m tools.merge_master.cli selfcheck --repos "${repo_args[@]}" \
         --audit "$OUT/audit.jsonl"
    ;;
  verify)
    exec python3 -m tools.merge_master.cli verify-audit --audit "$OUT/audit.jsonl"
    ;;
  *)
    echo "usage: $0 {plan|execute|loop|selfcheck|verify}" >&2
    exit 14
    ;;
esac
\r'* ]]; then
    echo "refused: TP_MM_WORKFLOW_MANIFEST contains a line break" >&2
    exit 2
  fi
  common+=("--workflow-manifest=$TP_MM_WORKFLOW_MANIFEST")
fi

case "$MODE" in
  plan)
    exec python3 -m tools.merge_master.cli plan "${common[@]}" \
         --include-recent "${TP_MM_RECENT:-10}" --out plan.json
    ;;
  execute)
    if [ "${TP_MM_ALLOW_EXECUTE:-0}" != "1" ]; then
      echo "refused: 执行合并需显式 TP_MM_ALLOW_EXECUTE=1（治理动作阈值）" >&2
      exit 2
    fi
    exec python3 -m tools.merge_master.cli cycle "${common[@]}" --execute
    ;;
  loop)
    execute_args=()
    if [ "${TP_MM_ALLOW_EXECUTE:-0}" = "1" ]; then
      execute_args=(--execute)
    fi
    exec python3 -m tools.merge_master.cli daemon "${common[@]}" \
         --interval "$INTERVAL" "${execute_args[@]}"
    ;;
  selfcheck)
    exec python3 -m tools.merge_master.cli selfcheck --repos "${repo_args[@]}" \
         --audit "$OUT/audit.jsonl"
    ;;
  verify)
    exec python3 -m tools.merge_master.cli verify-audit --audit "$OUT/audit.jsonl"
    ;;
  *)
    echo "usage: $0 {plan|execute|loop|selfcheck|verify}" >&2
    exit 14
    ;;
esac
