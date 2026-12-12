"""JSON 配置与试点模板。

支持 JSON 配置，内置 TensorArchitect 试点模板配置示例。
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class ExchangeConfig:
    """GitHub Exchange 配置。"""
    # GitHub
    github_repo: str = "TensorPlatform/TensorArchitect"
    github_token: Optional[str] = None
    github_token_file: Optional[str] = None
    etag_db: str = "github_exchange_etags.db"
    quota_threshold: int = 300

    # 协调器
    mapping_path: str = "github_exchange_mapping.json"
    tensor_api_base: str = "http://127.0.0.1:8010"
    dry_run: bool = False
    poll_interval: int = 45
    max_cycles: Optional[int] = None

    # 回调配置
    verify_timeout: int = 3600  # 验证超时秒数
    retry_count: int = 3

    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=indent)

    @classmethod
    def from_dict(cls, data: dict) -> "ExchangeConfig":
        valid_keys = cls.__dataclass_fields__
        filtered = {k: v for k, v in data.items() if k in valid_keys}
        return cls(**filtered)

    @classmethod
    def from_file(cls, path: str) -> "ExchangeConfig":
        data = json.loads(Path(path).read_text())
        return cls.from_dict(data)


# TensorArchitect 试点模板配置
TENSORARCHITECT_PILOT = {
    "github_repo": "TensorPlatform/TensorArchitect",
    "github_token_file": "/root/.config/github_exchange_token",
    "etag_db": "github_exchange_etags.db",
    "quota_threshold": 300,
    "mapping_path": "github_exchange_mapping.json",
    "tensor_api_base": "http://127.0.0.1:8010",
    "dry_run": True,  # 试点默认 dry-run
    "poll_interval": 45,
    "max_cycles": 10,
    "verify_timeout": 3600,
    "retry_count": 3,
}


def get_pilot_config(pilot_name: str = "tensorarchitect") -> ExchangeConfig:
    """获取试点配置。"""
    pilots = {
        "tensorarchitect": TENSORARCHITECT_PILOT,
    }
    data = pilots.get(pilot_name, TENSORARCHITECT_PILOT)
    return ExchangeConfig.from_dict(data)


def save_pilot_config(config: ExchangeConfig, path: str):
    """保存试点配置到文件。"""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(config.to_json(), encoding="utf-8")
