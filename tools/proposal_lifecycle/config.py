"""提案生命周期账本配置。

纪律：所有阈值/超时/判据来自配置，代码零字面量。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

from tools.proposal_gate.config import ConfigError, GateConfig, repo_root


@dataclass(frozen=True)
class LifecycleConfig:
    """提案生命周期模块配置。"""

    data: Mapping[str, Any]
    path: Path | None = None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any], path: Path | None = None) -> "LifecycleConfig":
        cfg = cls(data=dict(data), path=path)
        cfg._require(
            "funnel.match_threshold",
            "funnel.timeout_days",
            "revival.kpi_keys",
            "revival.acceptance_pattern",
            "revival.consumer_pattern",
        )
        return cfg

    @classmethod
    def load(cls, path: str | Path | None = None) -> "LifecycleConfig":
        p = Path(path) if path is not None else default_config_path()
        if not p.exists():
            raise ConfigError(f"配置不存在：{p}")
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ConfigError(f"配置不是合法 JSON：{p}: {exc}") from exc
        return cls.from_dict(data, path=p)

    def get(self, dotted: str, default: Any = None) -> Any:
        cur: Any = self.data
        for part in dotted.split("."):
            if not isinstance(cur, Mapping) or part not in cur:
                return default
            cur = cur[part]
        return cur

    def need(self, dotted: str) -> Any:
        sentinel = object()
        value = self.get(dotted, sentinel)
        if value is sentinel:
            raise ConfigError(f"缺配置项：{dotted}")
        return value

    def _require(self, *keys: str) -> None:
        for k in keys:
            self.need(k)

    @property
    def match_threshold(self) -> float:
        return float(self.need("funnel.match_threshold"))

    @property
    def timeout_days(self) -> int:
        return int(self.need("funnel.timeout_days"))

    @property
    def kpi_keys(self) -> tuple[str, ...]:
        return tuple(self.need("revival.kpi_keys"))

    @property
    def acceptance_pattern(self) -> str:
        return str(self.need("revival.acceptance_pattern"))

    @property
    def consumer_pattern(self) -> str:
        return str(self.need("revival.consumer_pattern"))


def default_config_path() -> Path:
    return repo_root() / "config" / "proposal_lifecycle.json"


def load_config(path: str | Path | None = None) -> LifecycleConfig:
    return LifecycleConfig.load(path)
