"""CLI Entry Point — face_liveness 命令行工具

用法
----
    python3 -m tools.face_liveness.cli --repo /path/to/repo --out artifacts/face_liveness
    python3 -m tools.face_liveness.cli --help

选项
----
--repo        仓库根目录（默认：当前目录）
--out         输出目录（默认：artifacts/face_liveness）
--mission-id  任务 ID（默认：34550）
--git-ref     Git 引用（默认：main）
--timeout     单文件采集超时（秒，默认：30）
--max-files   最大扫描文件数（None=全部）
--json-only   只输出 JSON，不生成 Markdown
--strict      严格模式：任何 dead/unmapped 都 exit 1
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from .report import generate_report, write_report, write_markdown_summary


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="face_liveness",
        description="Face Liveness Inspection: alive/dead/unmapped detection for test modules",
    )
    parser.add_argument("--repo", default=".", help="Repository root directory")
    parser.add_argument("--out", default="artifacts/face_liveness", help="Output directory")
    parser.add_argument("--mission-id", type=int, default=34550, help="Mission ID")
    parser.add_argument("--git-ref", default="main", help="Git reference")
    parser.add_argument("--timeout", type=float, default=30.0, help="Timeout per file (seconds)")
    parser.add_argument("--max-files", type=int, default=None, help="Max files to scan")
    parser.add_argument("--json-only", action="store_true", help="Only output JSON")
    parser.add_argument("--strict", action="store_true", help="Strict mode: any dead/unmapped → exit 1")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)

    repo_root = Path(args.repo).resolve()
    if not repo_root.is_dir():
        print(f"Error: {repo_root} is not a directory", file=sys.stderr)
        return 2

    out_dir = Path(args.out)

    try:
        report = generate_report(
            repo_root=repo_root,
            mission_id=args.mission_id,
            git_ref=args.git_ref,
            timeout_per_file=args.timeout,
            max_files=args.max_files,
        )
    except Exception as e:
        print(f"Error generating report: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 2

    # 写入报告
    report_path = write_report(report, out_dir)
    print(f"Report written to: {report_path}")

    if not args.json_only:
        md_path = write_markdown_summary(report, out_dir)
        print(f"Markdown summary written to: {md_path}")

    # 打印摘要
    summary = report.get("summary", {})
    gate = report.get("gate", {})
    print(f"\n=== Face Liveness Summary ===")
    print(f"Test files: {summary.get('total_test_files', 0)} (alive: {summary.get('alive_count', 0)}, "
          f"dead: {summary.get('dead_count', 0)}, unmapped: {summary.get('unmapped_count', 0)})")
    print(f"Capabilities: {summary.get('total_capabilities', 0)} (mapped: {summary.get('mapped_count', 0)})")
    print(f"Migration issues: {summary.get('migration_issues', 0)}")
    print(f"Gate: {'PASS' if gate.get('passed') else 'FAIL'} (exit {gate.get('exit_code', '?')})")
    print(f"Reason: {gate.get('reason', 'N/A')}")

    if report.get("recommendations"):
        print(f"\nRecommendations:")
        for rec in report["recommendations"]:
            print(f"  - {rec}")

    # 返回退出码
    exit_code = gate.get("exit_code", 0)
    if args.strict:
        # 严格模式：任何 dead/unmapped 都 exit 1
        if summary.get("dead_count", 0) > 0 or summary.get("unmapped_count", 0) > 0:
            exit_code = 1

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
