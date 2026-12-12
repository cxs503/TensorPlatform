"""ETag 条件轮询客户端。

基于 urllib.request（零新增重依赖）调用 https://api.github.com。
- 优先读 GITHUB_EXCHANGE_TOKEN 环境变量（支持专用 PAT）
- 为每个 GET URL 持久化 ETag（SQLite 状态库）
- 收到 304 Not Modified 直接返回缓存数据，不消耗 GitHub API 配额
- 解析 X-RateLimit-Remaining / X-RateLimit-Reset 响应头
- 当剩余配额低于阈值（默认 300）时跳过非紧急轮询并打结构化告警
"""

from __future__ import annotations

import gzip
import http.client
import json
import logging
import os
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .redact import redact

logger = logging.getLogger(__name__)

# 默认配额阈值：低于此值跳过非紧急轮询
DEFAULT_QUOTA_THRESHOLD = 300
# 默认轮询间隔（秒）
DEFAULT_POLL_INTERVAL = 45
# 指数退避基础秒数
BACKOFF_BASE = 2
# 最大退避秒数
BACKOFF_MAX = 300
# 重试次数
MAX_RETRIES = 3


@dataclass
class RateLimitInfo:
    """GitHub API 配额信息。"""
    remaining: int
    limit: int
    reset_at: float  # Unix timestamp
    used: int = 0
    # 生效的配额阈值（来自客户端配置）；匿名配额上限 60/h 时须显式下调，
    # 否则 remaining < 300 恒成立 → 客户端会拒绝一切后续请求。
    threshold: int = DEFAULT_QUOTA_THRESHOLD

    @property
    def is_low(self) -> bool:
        return self.remaining < self.threshold

    def to_dict(self) -> dict:
        return {
            "remaining": self.remaining,
            "limit": self.limit,
            "reset_at": self.reset_at,
            "used": self.used,
            "threshold": self.threshold,
            "is_low": self.is_low,
        }


@dataclass
class APICallResult:
    """API 调用结果。"""
    status_code: int
    headers: dict[str, str]
    body: Optional[str] = None
    etag: Optional[str] = None
    rate_limit: Optional[RateLimitInfo] = None
    from_cache: bool = False
    error: Optional[str] = None

    @property
    def is_not_modified(self) -> bool:
        return self.status_code == 304

    @property
    def is_success(self) -> bool:
        return 200 <= self.status_code < 300

    def to_dict(self) -> dict:
        return {
            "status_code": self.status_code,
            "from_cache": self.from_cache,
            "etag": self.etag,
            "rate_limit": self.rate_limit.to_dict() if self.rate_limit else None,
            "error": self.error,
        }


class ETagStore:
    """ETag 持久化存储（SQLite）。"""

    def __init__(self, db_path: str = "github_exchange_etags.db"):
        self.db_path = db_path
        self._conn: Optional[sqlite3.Connection] = None
        self._ensure_table()

    def _ensure_table(self):
        conn = sqlite3.connect(self.db_path)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS etags (
                url TEXT PRIMARY KEY,
                etag TEXT,
                last_modified TEXT,
                cached_at REAL,
                cached_body TEXT
            )
        """)
        conn.commit()
        self._conn = conn

    def get(self, url: str) -> Optional[tuple[str, str]]:
        """获取 URL 的 ETag 和缓存 body。"""
        if self._conn is None:
            return None
        row = self._conn.execute("SELECT etag, cached_body FROM etags WHERE url = ?", (url,)).fetchone()
        if row:
            return row[0], row[1]
        return None

    def put(self, url: str, etag: str, body: str, last_modified: str = ""):
        """存储 ETag 和缓存 body。"""
        if self._conn is None:
            return
        self._conn.execute(
            """INSERT OR REPLACE INTO etags (url, etag, last_modified, cached_at, cached_body)
               VALUES (?, ?, ?, ?, ?)""",
            (url, etag, last_modified, time.time(), body),
        )
        self._conn.commit()

    def delete(self, url: str):
        """删除 URL 的缓存。"""
        if self._conn is None:
            return
        self._conn.execute("DELETE FROM etags WHERE url = ?", (url,))
        self._conn.commit()

    def close(self):
        if self._conn:
            self._conn.close()
            self._conn = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class GitHubClient:
    """GitHub API 客户端（ETag 条件轮询 + 配额管理）。"""

    def __init__(
        self,
        token: Optional[str] = None,
        token_file: Optional[str] = None,
        etag_db: str = "github_exchange_etags.db",
        quota_threshold: int = DEFAULT_QUOTA_THRESHOLD,
        base_url: str = "https://api.github.com",
    ):
        self.base_url = base_url
        self.quota_threshold = quota_threshold
        self._token: Optional[str] = None
        self._token_file = token_file

        # 优先使用显式 token
        if token:
            self._token = token
        elif token_file:
            self._token = self._read_token_file(token_file)
        else:
            # 回退到环境变量
            self._token = os.environ.get("GITHUB_EXCHANGE_TOKEN")

        self._rate_limit: Optional[RateLimitInfo] = None
        self._store = ETagStore(etag_db)

    def _read_token_file(self, path: str) -> Optional[str]:
        """读取 token 文件（进程内读取，不记录内容）。"""
        try:
            p = Path(path)
            if p.exists():
                content = p.read_text().strip()
                # 只记录长度和 sha256，不记录内容
                import hashlib
                sha = hashlib.sha256(content.encode()).hexdigest()[:8]
                logger.debug("Token file loaded: %s (sha256[:8]=%s, len=%d)",
                             path, sha, len(content))
                return content
        except Exception as e:
            logger.warning("Failed to read token file %s: %s", path, e)
        return None

    def _cache_key(self, url: str) -> str:
        """ETag 缓存键（写入端与读取端必须一致）。

        历史缺陷：写入用绝对 URL（full_url），读取用调用方传入的相对 URL
        → 键不匹配 → 条件 GET 永不命中 → 每轮轮询都消耗 GitHub 配额，
        "304 Not Modified 零配额" 语义整体失效。
        """
        if url.startswith(("http://", "https://")):
            return url
        return f"{self.base_url}/{url.lstrip('/')}"

    def _get_headers(self, if_none_match: Optional[str] = None) -> dict[str, str]:
        """构建请求头。"""
        headers = {
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "TensorPlatform-GitHubExchange/0.1.0",
            # 99 出口代理会对大响应体压缩/截断（git/trees?recursive=1 ~485KB），
            # 显式要求 identity，避免 gzip 魔数与长度不符导致的解码失败。
            "Accept-Encoding": "identity",
        }
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        if if_none_match:
            headers["If-None-Match"] = if_none_match
        return headers

    def _parse_rate_limit(self, headers: dict[str, str]) -> RateLimitInfo:
        """解析速率限制头。"""
        remaining = int(headers.get("X-RateLimit-Remaining", "0"))
        limit = int(headers.get("X-RateLimit-Limit", "5000"))
        reset_at = float(headers.get("X-RateLimit-Reset", "0"))
        used = limit - remaining
        self._rate_limit = RateLimitInfo(
            remaining=remaining,
            limit=limit,
            reset_at=reset_at,
            used=used,
            threshold=self.quota_threshold,
        )
        return self._rate_limit

    def _check_quota(self) -> bool:
        """检查配额是否足够。"""
        if self._rate_limit is None:
            return True  # 尚未获取配额信息，允许请求
        if self._rate_limit.is_low:
            logger.warning(
                "GitHub API quota low: remaining=%d, threshold=%d, reset in %.0fs",
                self._rate_limit.remaining,
                self.quota_threshold,
                max(0, self._rate_limit.reset_at - time.time()),
            )
            return False
        return True

    def _request(
        self,
        url: str,
        method: str = "GET",
        data: Optional[dict] = None,
        if_none_match: Optional[str] = None,
    ) -> APICallResult:
        """发送 HTTP 请求。"""
        full_url = f"{self.base_url}/{url.lstrip('/')}"
        headers = self._get_headers(if_none_match)

        for attempt in range(MAX_RETRIES):
            try:
                req = Request(full_url, headers=headers, method=method)
                if data:
                    req.data = json.dumps(data).encode("utf-8")
                    headers["Content-Type"] = "application/json"

                with urlopen(req, timeout=30) as resp:
                    body = resp.read().decode("utf-8")
                    resp_headers = dict(resp.headers)
                    etag = resp_headers.get("ETag")

                    # 解析配额
                    self._parse_rate_limit(resp_headers)

                    if resp.status == 304:
                        return APICallResult(
                            status_code=304,
                            headers=resp_headers,
                            etag=etag,
                            rate_limit=self._rate_limit,
                            from_cache=True,
                        )

                    # 缓存成功响应
                    if etag and resp.status == 200:
                        self._store.put(full_url, etag, body, resp_headers.get("Last-Modified", ""))

                    return APICallResult(
                        status_code=resp.status,
                        headers=resp_headers,
                        body=body,
                        etag=etag,
                        rate_limit=self._rate_limit,
                    )

            except HTTPError as e:
                if e.code == 304:
                    return APICallResult(
                        status_code=304,
                        headers=dict(e.headers),
                        from_cache=True,
                    )
                if e.code == 403 and "rate limit" in e.read().decode("utf-8", errors="replace").lower():
                    # 配额耗尽，等待重置
                    reset_at = float(e.headers.get("X-RateLimit-Reset", time.time() + 60))
                    wait = max(1, reset_at - time.time()) + 1
                    logger.warning("Rate limit exceeded, waiting %.0fs", wait)
                    time.sleep(wait)
                    continue
                if e.code == 429:  # Too Many Requests
                    reset_at = float(e.headers.get("X-RateLimit-Reset", time.time() + 60))
                    wait = max(1, reset_at - time.time()) + 1
                    logger.warning("Rate limit (429), waiting %.0fs", wait)
                    time.sleep(wait)
                    continue
                # 其他错误
                return APICallResult(
                    status_code=e.code,
                    headers=dict(e.headers),
                    error=f"HTTP {e.code}: {e.reason}",
                )

            except (URLError, OSError, http.client.HTTPException) as e:
                # http.client.HTTPException 覆盖 IncompleteRead（GitHub 大响应体
                # 截断，如 git/trees?recursive=1 ~470KB 首次读不全）→ 与网络错误同样重试。
                if attempt < MAX_RETRIES - 1:
                    wait = min(BACKOFF_BASE ** (attempt + 1) + (time.time() % 1), BACKOFF_MAX)
                    logger.warning("Network error, retrying in %.1fs: %s", wait, e)
                    time.sleep(wait)
                    continue
                return APICallResult(
                    status_code=0,
                    headers={},
                    error=f"Network error: {e}",
                )

        return APICallResult(
            status_code=0,
            headers={},
            error=f"Max retries ({MAX_RETRIES}) exceeded",
        )

    def get(
        self,
        url: str,
        use_cache: bool = True,
    ) -> APICallResult:
        """GET 请求（带 ETag 缓存）。"""
        # 检查配额
        if not self._check_quota():
            return APICallResult(
                status_code=429,
                headers={},
                error="Quota below threshold, skipping",
                rate_limit=self._rate_limit,
            )

        # 尝试从缓存获取
        if use_cache:
            cached = self._store.get(self._cache_key(url))
            if cached:
                etag, body = cached
                result = self._request(url, if_none_match=etag)
                if result.is_not_modified:
                    logger.debug("304 Not Modified for %s (cached)", url)
                    # 304 不消耗 GitHub 配额；回填缓存体，调用方仍可解析数据
                    return APICallResult(
                        status_code=304,
                        headers=result.headers,
                        body=body,
                        etag=result.etag or etag,
                        rate_limit=result.rate_limit,
                        from_cache=True,
                    )
                # 服务器返回了新数据，继续处理

        return self._request(url)

    def post(self, url: str, data: dict) -> APICallResult:
        """POST 请求。"""
        if not self._check_quota():
            return APICallResult(
                status_code=429,
                headers={},
                error="Quota below threshold, skipping",
                rate_limit=self._rate_limit,
            )
        return self._request(url, method="POST", data=data)

    def put(self, url: str, data: dict) -> APICallResult:
        """PUT 请求。"""
        if not self._check_quota():
            return APICallResult(
                status_code=429,
                headers={},
                error="Quota below threshold, skipping",
                rate_limit=self._rate_limit,
            )
        return self._request(url, method="PUT", data=data)

    def delete(self, url: str) -> APICallResult:
        """DELETE 请求。"""
        if not self._check_quota():
            return APICallResult(
                status_code=429,
                headers={},
                error="Quota below threshold, skipping",
                rate_limit=self._rate_limit,
            )
        return self._request(url, method="DELETE")

    def get_json(self, url: str, use_cache: bool = True) -> tuple[APICallResult, Optional[dict]]:
        """GET 请求并解析 JSON。"""
        result = self.get(url, use_cache=use_cache)
        if result.body and (result.is_success or result.is_not_modified):
            try:
                return result, json.loads(result.body)
            except json.JSONDecodeError:
                return result, None
        return result, None

    def get_rate_limit(self) -> RateLimitInfo:
        """获取当前配额信息。"""
        result = self.get("rate_limit")
        if result.is_success and result.body:
            data = json.loads(result.body)
            return RateLimitInfo(
                remaining=data.get("resources", {}).get("core", {}).get("remaining", 0),
                limit=data.get("resources", {}).get("core", {}).get("limit", 5000),
                reset_at=data.get("resources", {}).get("core", {}).get("reset", 0),
                threshold=self.quota_threshold,
            )
        return RateLimitInfo(remaining=0, limit=0, reset_at=0, threshold=self.quota_threshold)

    def close(self):
        """关闭连接。"""
        self._store.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
