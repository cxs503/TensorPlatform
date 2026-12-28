# TP-API-ERROR-HANDLING — 统一 API 错误响应信封（m35788）

## 问题

TensorPlatform 的 4xx/5xx 错误响应此前由多套互不一致的代码路径拼装：

| 路径 | 旧响应体 | 问题 |
|---|---|---|
| `middleware/auth_guard.py` 401/403 | `{"detail","error_code","status_code"}` | 无 `request_id` |
| `main.py::http_exception_handler` / `starlette_http_exception_handler` | `{"detail"}` | 缺 `status_code` / `error_code`；未知路径 404、方法不符 405 与鉴权错误格式不同 |
| `main.py::request_validation_exception_handler` | `{"detail":[...]}` | 缺 `status_code` / `error_code` |
| `main.py::global_exception_handler` | `{"detail": str(exc)}` | 缺状态码/错误码；且把内部异常文本直接回显给客户端（信息泄漏） |
| `utils/security_middleware.py::rate_limit_exception_handler` | `{"detail","error_code","retry_after"}` | 缺 `status_code` |
| `utils/security_middleware.py::ErrorResponse` | `{"detail","status_code",...}` | 平台自带信封类，但 `main.py` 已 import 却从未使用 |

结果：客户端按 404 兜底、按 401 兜底、或按 500 兜底时拿到的是不同形状的 JSON，无法用一个解析器稳定取到 `detail`/错误码/请求号。

## 修复（最小改动）

统一信封（所有 4xx/5xx）：

```json
{
  "detail": "<人类可读详情；422 保留 FastAPI 字段错误列表 / 路由自定义 dict>",
  "status_code": 404,
  "error_code": "NOT_FOUND",
  "request_id": "<uuid>"
}
```

改动文件 3 个：

1. `backend/utils/security_middleware.py`
   - 新增 `ERROR_CODES_BY_STATUS`、`error_code_for_status()`（400/401/403/404/405/409/422/429 显式映射，5xx→`INTERNAL_ERROR`、其余 4xx→`HTTP_ERROR`）。
   - 新增 `ensure_request_id(request)`：复用或生成请求 ID，兼容非真实 `Request`（测试 MagicMock）。
   - `ErrorResponse.make_response`：信封固定含 `detail`/`status_code`/`error_code`，`error_code` 缺省由状态码推导；新增 `headers` 参数（保留 `WWW-Authenticate`/`Allow`）。
   - `rate_limit_exception_handler` 改走 `ErrorResponse.make_response`（补 `status_code`、`request_id`，保留 `retry_after`）。
2. `backend/main.py`
   - 四个全局异常处理器（422 校验 / `HTTPException` / `StarletteHTTPException`（404、405 等）/ 未捕获异常 500）全部改走 `ErrorResponse.make_response`。
   - 500 的 `detail` 固定为 `"Internal Server Error"`，完整堆栈只进日志，不再回显 `str(exc)`。
   - `add_request_id_middleware` 复用 `ensure_request_id`，使同一请求在鉴权拦截层与路由层错误上的 `request_id` 一致。
3. `backend/middleware/auth_guard.py`
   - 401/403 三个返回改走 `ErrorResponse.make_response`（补 `request_id`，保留 `WWW-Authenticate` 头）。

既有契约保持：`detail` 字段形状不变（422 仍是字段错误列表；路由以 dict 作 detail 的原样保留）；`WWW-Authenticate: Bearer`、`Allow` 等响应头保留。

## 验证

新增回归测试 `backend/tests/test_api_error_envelope.py`（8 条），对 401/404/405/422/429/500 全部断言：
`application/json`、`detail` 存在、`status_code == HTTP 状态`、`error_code` 非空、`request_id` 非空。

```text
$ python3 -m pytest backend/tests/test_api_error_envelope.py -q
........                                                                 [100%]
8 passed
```

相关既有套件（改动后与 baseline 对比，无新增失败）：

```text
$ python3 -m pytest backend/tests/test_api_error_envelope.py \
    backend/tests/test_auth_guard_figures_regression.py -q
..........................................................s........       [100%]
67 passed, 1 skipped
```

改动前后均 FAIL 的既有环境性失败（与本单无关，已在 `git stash` 基线复跑确认同形）：
- `test_auth_guard.py::TestAuthGuardMiddleware::*`（4 条）：测试用 `MagicMock(spec=Request)` 无 `scope` 属性，`auth_guard.py:227` 读 `request.scope` 报 AttributeError。
- `test_issue27_register_422.py::test_valid_register_not_500`、`test_auth_api.py::test_register_endpoint`：passlib/bcrypt 对 >72 字节密码的版本差异 (`ValueError: password cannot be longer than 72 bytes`)。
- `test_smoke.py::test_api_docs`：`/docs` 307→404 属既有部署路由行为。
- `test_missions_api_boundaries.py` 5 条：创建 mission 422（既有夹具/环境问题）。

## 局限 / 未做

- 部分业务路由以 HTTP 200 返回 `{"error": ...}` 的降级语义（如 `audio_training`、`ocr_api`、`dashboard_proxy` 等 21 个文件）未改：那是业务级"降级结果"契约而非异常路径，改动面大且可能破坏前端既有解析，本单不做。
- 未为每个路由补充 OpenAPI `responses={4xx: ErrorResponse}` 文档声明；错误信封由全局处理器保证。

## 证据等级

- 修复为平台代码级机制改动，验证来自可复跑的 pytest（非 MOCK/STUB）。
- 基准：无物理量基准；判据为信封字段一致性与既有测试无回归（脚本可复算）。
