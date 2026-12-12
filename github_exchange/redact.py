"""GitHub Exchange 专用脱敏工具。

从 Issue/PR 正文、评论、日志中脱敏敏感信息（令牌、内部路径等）。
对齐 harness_gateway/redact.py 的设计哲学：纯文本变换，不解析语法。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# (名称, 正则)。约定：
#   - 若正则含命名组 value，只替换 value；否则整体匹配即敏感值
#   - 若正则含命名组 prefix/suffix，替换时保留前后缀
PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    # 1) GitHub PAT
    ("github_pat", re.compile(r'(?P<value>(?!<REDACTED:)\bghp_[A-Za-z0-9]{20,})')),
    # 2) GitHub App token
    ("github_app_token", re.compile(r'(?P<value>(?!<REDACTED:)\bghs_[A-Za-z0-9]{36})')),
    # 3) GitHub OAuth token
    ("github_oauth", re.compile(r'(?P<value>(?!<REDACTED:)\bgho_[A-Za-z0-9]{36})')),
    # 4) Generic bearer tokens
    ("bearer_token", re.compile(r'(?P<prefix>Bearer\s+)(?P<value>(?!<REDACTED:)[A-Za-z0-9._\-]{16,})')),
    # 5) Internal paths (avoid leaking internal infrastructure)
    ("internal_path", re.compile(r'(?P<prefix>[/\w]*)(?:/srv/tensor|/root/tp-agent|/home/agent)(?P<suffix>[/\w]*)')),
    # 6) Database connection strings
    ("db_conn", re.compile(r'(?P<prefix>(?:postgres|postgresql|mysql)://)(?P<user>\w+):(?P<pass>[^@]+)(?P<suffix>@\S+)')),
)

PLACEHOLDER_PREFIX = "<REDACTED:"


@dataclass
class Finding:
    pattern: str
    line: int
    placeholder: str
    preview: str  # 只保留前 4 字符，绝不回显完整凭据

    def to_dict(self) -> dict:
        return {
            "pattern": self.pattern,
            "line": self.line,
            "placeholder": self.placeholder,
            "preview": self.preview,
        }


@dataclass
class RedactionReport:
    findings: list[Finding] = field(default_factory=list)
    changed: bool = False

    @property
    def count(self) -> int:
        return len(self.findings)

    def to_dict(self) -> dict:
        return {
            "count": self.count,
            "changed": self.changed,
            "findings": [f.to_dict() for f in self.findings],
        }


def _line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def scan(text: str) -> list[Finding]:
    """扫描文本中的敏感信息（不修改文本）。"""
    findings: list[Finding] = []
    for name, pat in PATTERNS:
        for m in pat.finditer(text):
            gd = m.groupdict() or {}
            if "value" in gd:
                value = gd["value"]
                preview = value[:4] + "***"
            else:
                value = m.group(0)
                preview = value[:4] + "***"
            placeholder = ""
            if "prefix" in gd:
                placeholder = f"{gd['prefix']}{PLACEHOLDER_PREFIX}{name}>"
            findings.append(
                Finding(pattern=name, line=_line_of(text, m.start()), placeholder=placeholder, preview=preview)
            )
    findings.sort(key=lambda f: f.line)
    return findings


def redact(text: str) -> tuple[str, RedactionReport]:
    """把敏感信息替换为 ``<REDACTED:pattern>`` 占位符。"""
    report = RedactionReport()
    out = text
    for name, pat in PATTERNS:
        def _sub(m: re.Match[str], _name: str = name) -> str:
            gd = m.groupdict() or {}
            if "prefix" in gd:
                # Has prefix/suffix pattern
                value = gd.get("value", m.group(0))
                report.findings.append(
                    Finding(
                        pattern=_name,
                        line=_line_of(text, m.start()),
                        placeholder=f"{gd['prefix']}{PLACEHOLDER_PREFIX}{_name}>",
                        preview=(value[:4] + "***"),
                    )
                )
                suffix = gd.get("suffix", "")
                return f"{gd['prefix']}{PLACEHOLDER_PREFIX}{_name}>{suffix}"
            else:
                # Simple value pattern
                value = gd.get("value", m.group(0))
                report.findings.append(
                    Finding(
                        pattern=_name,
                        line=_line_of(text, m.start()),
                        placeholder=f"{PLACEHOLDER_PREFIX}{_name}>",
                        preview=(value[:4] + "***"),
                    )
                )
                return f"{PLACEHOLDER_PREFIX}{_name}>"

        out = pat.sub(_sub, out)
    report.findings.sort(key=lambda f: f.line)
    report.changed = out != text
    return out, report


def redact_log(text: str, max_lines: int = 50) -> str:
    """脱敏日志文本，截断到 max_lines 行。"""
    out, _ = redact(text)
    lines = out.split("\n")
    if len(lines) > max_lines:
        return "\n".join(lines[:max_lines]) + f"\n... ({len(lines) - max_lines} more lines redacted)"
    return out


def assert_clean(text: str) -> list[Finding]:
    """返回仍存在的敏感信息发现项（用于门禁 FAIL 判据）。"""
    return scan(text)
