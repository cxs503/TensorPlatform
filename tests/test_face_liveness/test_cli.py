"""Tests for face_liveness.cli module."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_face_liveness.synthetic_fixtures import (
    create_synthetic_repo,
    cleanup_repo,
)
from tools.face_liveness.cli import main, build_parser


class TestBuildParser:
    def test_parser_created(self):
        """应创建解析器。"""
        parser = build_parser()
        assert parser is not None
        assert parser.prog == "face_liveness"


class TestMain:
    def test_healthy_repo_exit_0(self, tmp_path):
        """健康仓库应 exit 0。"""
        repo = create_synthetic_repo("healthy", base_dir=tmp_path)
        try:
            out_dir = tmp_path / "output"
            exit_code = main(["--repo", str(repo), "--out", str(out_dir), "--json-only"])
            assert exit_code == 0
            # 检查报告已写入
            report_path = out_dir / "face_liveness_report.json"
            assert report_path.exists()
        finally:
            cleanup_repo(repo)

    def test_dead_import_repo_exit_1(self, tmp_path):
        """死导入仓库应 exit 1（REAL 能力 unmapped）。"""
        repo = create_synthetic_repo("dead_import", base_dir=tmp_path)
        try:
            out_dir = tmp_path / "output"
            exit_code = main(["--repo", str(repo), "--out", str(out_dir), "--json-only"])
            assert exit_code == 1
        finally:
            cleanup_repo(repo)

    def test_invalid_repo_exit_2(self, tmp_path):
        """无效仓库应 exit 2。"""
        out_dir = tmp_path / "output"
        # 使用一个确实不存在的 path
        exit_code = main(["--repo", str(tmp_path / "definitely_not_exists_xyz"), "--out", str(out_dir)])
        assert exit_code == 2

    def test_report_json_valid(self, tmp_path):
        """报告 JSON 应有效。"""
        repo = create_synthetic_repo("healthy", base_dir=tmp_path)
        try:
            out_dir = tmp_path / "output"
            main(["--repo", str(repo), "--out", str(out_dir), "--json-only"])
            report_path = out_dir / "face_liveness_report.json"
            data = json.loads(report_path.read_text())
            assert data["schema"] == "face-liveness-report/1.0"
        finally:
            cleanup_repo(repo)

    def test_markdown_generated(self, tmp_path):
        """应生成 Markdown 文件。"""
        repo = create_synthetic_repo("healthy", base_dir=tmp_path)
        try:
            out_dir = tmp_path / "output"
            main(["--repo", str(repo), "--out", str(out_dir)])
            md_path = out_dir / "report.md"
            assert md_path.exists()
        finally:
            cleanup_repo(repo)

    def test_strict_mode(self, tmp_path):
        """严格模式应更严格。"""
        repo = create_synthetic_repo("healthy", base_dir=tmp_path)
        try:
            out_dir = tmp_path / "output"
            exit_code = main(["--repo", str(repo), "--out", str(out_dir), "--strict", "--json-only"])
            # 健康仓库应通过
            assert exit_code == 0
        finally:
            cleanup_repo(repo)
