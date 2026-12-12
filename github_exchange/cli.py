"""命令行入口：python -m github_exchange <cmd> ...

子命令：
    escalate        创建工作包 Issue
    sync-once       单次同步
    watch           持续轮询
    status          查看状态
    init-labels     初始化标签
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from .config import ExchangeConfig, get_pilot_config, save_pilot_config
from .protocol import WorkPackage, StateMachine
from .reconciler import GitHubReconciler, ReconcilerConfig

logger = logging.getLogger("github_exchange")


def _setup_logging(verbose: bool = False):
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def cmd_escalate(args):
    """创建工作包 Issue。"""
    config = _load_config(args)
    config.dry_run = args.dry_run

    # 读取工作包
    wp_file = Path(args.work_package)
    if not wp_file.exists():
        print(f"Error: Work package file not found: {wp_file}", file=sys.stderr)
        return 1

    wp_data = json.loads(wp_file.read_text())
    wp = WorkPackage.from_dict(wp_data)

    reconciler = GitHubReconciler(ReconcilerConfig(
        github_repo=config.github_repo,
        github_token=config.github_token,
        github_token_file=config.github_token_file,
        etag_db=config.etag_db,
        quota_threshold=config.quota_threshold,
        mapping_path=config.mapping_path,
        tensor_api_base=config.tensor_api_base,
        dry_run=config.dry_run,
    ))

    try:
        issue_number = reconciler.escalate_work_package(wp, args.issue_number)
        print(json.dumps({
            "work_package_id": wp.work_package_id,
            "exchange_id": wp.exchange_id,
            "issue_number": issue_number,
            "status": wp.status,
            "dry_run": config.dry_run,
        }, ensure_ascii=False, indent=2))
        # In dry-run mode, issue_number=0 is expected
        if config.dry_run:
            return 0
        return 0 if issue_number else 1
    finally:
        reconciler.close()


def cmd_sync_once(args):
    """单次同步。"""
    config = _load_config(args)
    config.dry_run = args.dry_run

    reconciler = GitHubReconciler(ReconcilerConfig(
        github_repo=config.github_repo,
        github_token=config.github_token,
        github_token_file=config.github_token_file,
        etag_db=config.etag_db,
        quota_threshold=config.quota_threshold,
        mapping_path=config.mapping_path,
        tensor_api_base=config.tensor_api_base,
        dry_run=config.dry_run,
    ))

    try:
        results = reconciler.sync_once()
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return 0 if not results.get("errors") else 1
    finally:
        reconciler.close()


def cmd_watch(args):
    """持续轮询。"""
    config = _load_config(args)
    config.dry_run = args.dry_run

    reconciler = GitHubReconciler(ReconcilerConfig(
        github_repo=config.github_repo,
        github_token=config.github_token,
        github_token_file=config.github_token_file,
        etag_db=config.etag_db,
        quota_threshold=config.quota_threshold,
        mapping_path=config.mapping_path,
        tensor_api_base=config.tensor_api_base,
        dry_run=config.dry_run,
        poll_interval=args.interval,
        max_cycles=args.max_cycles,
    ))

    try:
        reconciler.run_loop(interval_s=args.interval, max_cycles=args.max_cycles)
        return 0
    finally:
        reconciler.close()


def cmd_status(args):
    """查看状态。"""
    config = _load_config(args)

    mapping_path = Path(config.mapping_path)
    if not mapping_path.exists():
        print(json.dumps({"status": "no_mapping", "message": "No mapping file found"},
                         ensure_ascii=False, indent=2))
        return 0

    mapping_data = json.loads(mapping_path.read_text())
    print(json.dumps({
        "mapping": mapping_data,
        "labels": StateMachine.get_all_labels(),
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_init_labels(args):
    """初始化标签。"""
    config = _load_config(args)
    config.dry_run = args.dry_run

    reconciler = GitHubReconciler(ReconcilerConfig(
        github_repo=config.github_repo,
        github_token=config.github_token,
        github_token_file=config.github_token_file,
        etag_db=config.etag_db,
        quota_threshold=config.quota_threshold,
        mapping_path=config.mapping_path,
        tensor_api_base=config.tensor_api_base,
        dry_run=config.dry_run,
    ))

    try:
        labels = reconciler._ensure_labels()
        print(json.dumps({
            "labels": labels,
            "dry_run": config.dry_run,
        }, ensure_ascii=False, indent=2))
        return 0
    finally:
        reconciler.close()


def _load_config(args) -> ExchangeConfig:
    """加载配置。"""
    if hasattr(args, "config") and args.config:
        return ExchangeConfig.from_file(args.config)
    return get_pilot_config()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m github_exchange", description=__doc__)
    ap.add_argument("--config", help="JSON config file")
    ap.add_argument("--dry-run", action="store_true", help="Dry run mode")
    ap.add_argument("-v", "--verbose", action="store_true", help="Verbose logging")

    sub = ap.add_subparsers(dest="cmd", required=True)

    # escalate
    ep = sub.add_parser("escalate", help="创建工作包 Issue")
    ep.add_argument("--work-package", required=True, help="Work package JSON file")
    ep.add_argument("--issue-number", type=int, default=None, help="Update existing issue")

    # sync-once
    sub.add_parser("sync-once", help="单次同步")

    # watch
    wp = sub.add_parser("watch", help="持续轮询")
    wp.add_argument("--interval", type=int, default=45, help="Poll interval (seconds)")
    wp.add_argument("--max-cycles", type=int, default=None, help="Max sync cycles")

    # status
    sub.add_parser("status", help="查看状态")

    # init-labels
    sub.add_parser("init-labels", help="初始化标签")

    args = ap.parse_args(argv)
    _setup_logging(args.verbose)

    if args.cmd == "escalate":
        return cmd_escalate(args)
    elif args.cmd == "sync-once":
        return cmd_sync_once(args)
    elif args.cmd == "watch":
        return cmd_watch(args)
    elif args.cmd == "status":
        return cmd_status(args)
    elif args.cmd == "init-labels":
        return cmd_init_labels(args)

    return 2


if __name__ == "__main__":
    sys.exit(main())
