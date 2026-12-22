"""P465W2-N08 平台三契约源机器可裁契约测试（任务词表/事件流 schema/登记词表）。

判据（与 docs/m34333/results.json 一一对应，零手抄）：
  (a) 任务词表一致性：生产者输出 vs 消费者期望 diff=0（100 个任务类型，0 差异）
  (b) 任务词表变更检出：注入 1 个任务类型字段变更，检出率 100%（负控）
  (c) 事件流 schema 稳定性：v2 事件被 v1 消费者解析，缺失字段用默认值，成功率 100%
  (d) 事件流 schema 漂移检出：注入 1 个事件字段类型变更，检出率 100%（负控）
  (e) 登记词表完整性：所有能力声明均有证据等级，孤儿声明数 = 0
  (f) 登记词表变更检出：注入 1 个能力声明无证据等级，检出率 100%（负控）
  (g) pytest ≥15 例、API 3 端点、非法输入 422

负控语义：消费者期望冻结在原始契约上，注入的漂移发生在生产者输出/事件/声明侧——
真实世界的漂移形态（生产者先改、消费者未跟上），diff 引擎必须逐项点名。
"""
from __future__ import annotations

import copy
import random
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from api.domain.contract_sources import (  # noqa: E402
    CANONICAL_PARAM_TYPES,
    ContractViolation,
    EventConsumer,
    RegistryCompletenessChecker,
    SchemaDriftError,
    TaskVocabularyConsumer,
    capability_registry_contract,
    diff_event_schemas,
    diff_registry,
    diff_task_vocabulary,
    event_schema_contract,
    task_vocabulary_contract,
)
from api.domain.status_contracts import session_event_contract  # noqa: E402

SEED = 20261222  # 固定种子：负控/事件生成可复现


def _value_for(ptype: str) -> object:
    return {"string": "x", "integer": 1, "number": 1.5,
            "boolean": True, "object": {}, "array": []}[ptype]


def _valid_spec(entry: dict) -> dict:
    return {name: _value_for(t) for name, t in entry["params"]["required"].items()}


def _make_v2_event(rng: random.Random, omit: tuple[str, ...] = ()) -> dict:
    kinds = session_event_contract()["kinds"]
    ev = {
        "seq": rng.randint(1, 10**6),
        "ts": f"2026-12-22T00:{rng.randint(0, 59):02d}:{rng.randint(0, 59):02d}Z",
        "kind": rng.choice(kinds),
        "session_id": rng.randint(0, 50),
        "actor": rng.choice(["system", "agent", "human"]),
        "payload": {"k": rng.randint(0, 100)},
        "trace_id": f"tr-{rng.randint(0, 10**6):06d}",
        "org_id": rng.randint(0, 5),
    }
    for name in omit:
        ev.pop(name, None)
    return ev


# ---------------------------------------------------------------------------
# (a) 任务词表一致性：100 类型，生产者 vs 消费者 diff=0
# ---------------------------------------------------------------------------

class TestTaskVocabulary:
    def test_contract_has_exactly_100_types(self):
        doc = task_vocabulary_contract()
        assert len(doc["task_types"]) == 100
        assert len({t["task_type"] for t in doc["task_types"]}) == 100
        assert len(doc["categories"]) == 10
        for t in doc["task_types"]:
            assert t["category"] in doc["categories"]
            for section in ("required", "optional"):
                for ptype in t["params"][section].values():
                    assert ptype in CANONICAL_PARAM_TYPES, (t["task_type"], ptype)

    def test_producer_consumer_diff_zero(self):
        """判据 (a)：生产者输出 vs 消费者期望，100 类型 0 差异。"""
        doc = task_vocabulary_contract()
        consumer = TaskVocabularyConsumer(doc)
        diffs = diff_task_vocabulary(doc, consumer)
        assert diffs == [], diffs[:5]

    def test_behavioral_probe_accepts_exactly_declared(self):
        """行为判据：100 类型逐一探测——合法 spec 必过；缺任一必填/未知参数必拒。"""
        doc = task_vocabulary_contract()
        consumer = TaskVocabularyConsumer(doc)
        for entry in doc["task_types"]:
            tt = entry["task_type"]
            spec = _valid_spec(entry)
            consumer.validate(tt, spec)  # 合法必过
            for name in entry["params"]["required"]:
                bad = {k: v for k, v in spec.items() if k != name}
                with pytest.raises(ContractViolation) as ei:
                    consumer.validate(tt, bad)
                assert any(d["kind"] == "missing_required" and d["param"] == name
                           for d in ei.value.diffs)
            bad = dict(spec, __injected__="x")
            with pytest.raises(ContractViolation) as ei:
                consumer.validate(tt, bad)
            assert any(d["kind"] == "unknown_param" for d in ei.value.diffs)

    def test_injected_field_change_detected_100pct(self):
        """判据 (b) 负控：注入字段变更（消费者期望冻结），检出率 100% 且逐项点名。"""
        orig = task_vocabulary_contract()
        consumer = TaskVocabularyConsumer(orig)  # 冻结的消费者期望
        mutations: list[tuple[str, dict]] = []
        for i, entry in enumerate(orig["task_types"]):
            m = copy.deepcopy(orig)
            target = m["task_types"][i]
            kind = i % 4
            if kind == 0:  # 必填参数类型变更
                name = next(iter(target["params"]["required"]))
                target["params"]["required"][name] = "integer"
                mutations.append((f"type_change[{target['task_type']}.{name}]", m))
            elif kind == 1:  # 必填参数被删
                name = next(iter(target["params"]["required"]))
                del target["params"]["required"][name]
                mutations.append((f"required_removed[{target['task_type']}.{name}]", m))
            elif kind == 2:  # 任务类型被删
                del m["task_types"][i]
                mutations.append((f"type_removed[{target['task_type']}]", m))
            else:  # 类别变更（必须换成另一个类别，否则注入无效）
                target["category"] = "compute" if target["category"] != "compute" else "data"
                mutations.append((f"category_change[{target['task_type']}]", m))
        detected = 0
        for label, mutated in mutations:
            diffs = diff_task_vocabulary(mutated, consumer)
            assert diffs, f"负控未检出：{label}"
            detected += 1
        assert detected == len(mutations) == 100
        # 点名精度：类型变更必须指到具体参数
        m = copy.deepcopy(orig)
        name = next(iter(m["task_types"][0]["params"]["required"]))
        m["task_types"][0]["params"]["required"][name] = "boolean"
        diffs = diff_task_vocabulary(m, consumer)
        assert any(d["kind"] == "param_type_mismatch" and d["param"] == name
                   for d in diffs), diffs


# ---------------------------------------------------------------------------
# (c)(d) 事件流 schema 稳定性 + 漂移负控
# ---------------------------------------------------------------------------

class TestEventStreamSchema:
    def test_v2_is_backward_compatible_superset(self):
        v1, v2 = event_schema_contract(1), event_schema_contract(2)
        assert diff_event_schemas(v1, v2) == []
        assert set(v2["fields"]) - set(v1["fields"]) == {"trace_id", "org_id"}

    def test_v1_consumer_parses_v2_events_100pct(self):
        """判据 (c)：200 个种子化 v2 事件（含省略可选 v1 字段者）被 v1 消费者解析，
        成功率 100%，缺失字段用默认值。"""
        consumer = EventConsumer(event_schema_contract(1))
        rng = random.Random(SEED)
        n, ok = 0, 0
        for i in range(200):
            omit = ()
            if i % 3 == 0:
                omit = ("session_id",)
            elif i % 3 == 1:
                omit = ("actor", "payload")
            ev = _make_v2_event(rng, omit=omit)
            try:
                result = consumer.parse(ev)
            except ContractViolation:
                continue
            ok += 1
            n += 1
            for name in omit:
                assert name in result["defaults_applied"]
            assert "trace_id" in result["ignored_fields"]
            assert "org_id" in result["ignored_fields"]
        assert n == 200 and ok == 200, f"解析成功率 {ok}/{n} != 100%"

    def test_missing_optional_fields_get_declared_defaults(self):
        consumer = EventConsumer(event_schema_contract(1))
        ev = {"seq": 7, "ts": "2026-12-22T00:00:00Z", "kind": "note"}
        result = consumer.parse(ev)
        assert result["parsed"]["session_id"] == 0
        assert result["parsed"]["actor"] == "system"
        assert result["parsed"]["payload"] == {}
        assert sorted(result["defaults_applied"]) == ["actor", "payload", "session_id"]
        # 必填缺失必须拒（默认值只许给可选字段）
        with pytest.raises(ContractViolation) as ei:
            consumer.parse({"ts": "t", "kind": "note"})
        assert any(d["field"] == "seq" for d in ei.value.diffs)

    def test_injected_type_drift_detected_100pct(self):
        """判据 (d) 负控：逐字段注入类型漂移，v1 消费者 100% 检出。"""
        consumer = EventConsumer(event_schema_contract(1))
        rng = random.Random(SEED)
        base = _make_v2_event(rng)
        wrong: dict[str, list] = {
            "seq": ["5", 5.5, True],
            "ts": [5, 5.5, True, []],
            "kind": [5, True],
            "session_id": ["7", 7.5, True],
            "actor": [5, True],
            "payload": ["x", 5, True, []],
        }
        total, detected = 0, 0
        for field, values in wrong.items():
            for value in values:
                ev = dict(base, **{field: value})
                total += 1
                with pytest.raises(SchemaDriftError) as ei:
                    consumer.parse(ev)
                assert ei.value.field == field
                detected += 1
        assert detected == total, f"漂移检出 {detected}/{total} != 100%"
        # schema 级漂移：v2 若改动 v1 字段类型，向后兼容 diff 必须红
        v1, v2 = event_schema_contract(1), copy.deepcopy(event_schema_contract(2))
        v2["fields"]["seq"]["type"] = "string"
        diffs = diff_event_schemas(v1, v2)
        assert any(d["field"] == "seq" and d["kind"] == "base_field_type_changed"
                   for d in diffs), diffs

    def test_unknown_kind_rejected(self):
        consumer = EventConsumer(event_schema_contract(1))
        ev = _make_v2_event(random.Random(SEED))
        ev["kind"] = "not_a_registered_kind"
        with pytest.raises(ContractViolation) as ei:
            consumer.parse(ev)
        assert ei.value.code == "unknown_kind"


# ---------------------------------------------------------------------------
# (e)(f) 登记词表完整性 + 孤儿负控
# ---------------------------------------------------------------------------

class TestCapabilityRegistry:
    def test_orphan_count_zero(self):
        """判据 (e)：所有能力声明均有证据等级，孤儿声明数 = 0。"""
        doc = capability_registry_contract()
        checker = RegistryCompletenessChecker(doc)
        assert checker.orphans() == []
        assert diff_registry(doc, checker) == []

    def test_injected_orphan_detected_100pct(self):
        """判据 (f) 负控：注入无证据等级/非法等级声明，检出率 100% 且点名。"""
        doc = capability_registry_contract()
        checker = RegistryCompletenessChecker(doc)
        mutations = []
        for i, decl in enumerate(doc["declarations"]):
            m = copy.deepcopy(decl)
            if i % 2 == 0:
                m.pop("evidence_level")
                mutations.append((f"missing[{m['capability']}]", m))
            else:
                m["evidence_level"] = "GOLD"
                mutations.append((f"invalid[{m['capability']}]", m))
        detected = 0
        for label, mutated in mutations:
            orphans = checker.orphans([mutated])
            assert orphans, f"负控未检出：{label}"
            assert orphans[0]["capability"] == mutated["capability"]
            detected += 1
        assert detected == len(mutations) == len(doc["declarations"])

    def test_evidence_levels_within_canonical_set(self):
        doc = capability_registry_contract()
        checker = RegistryCompletenessChecker(doc)
        assert checker.evidence_levels == frozenset(
            ["REAL", "MOCK", "STUB", "WITHHELD", "NOT_SUPPORTED"])
        for decl in doc["declarations"]:
            assert decl["evidence_level"] in checker.evidence_levels


# ---------------------------------------------------------------------------
# (g) API 3 端点 + 非法输入 422
# ---------------------------------------------------------------------------

@pytest.fixture
def auth_headers(client):
    """Mint a real access token for a seeded admin user.

    The in-memory test DB has no user seed in app lifespan, so create the
    admin row (same sha256 hash as database/seed.py) and sign a token with
    the platform's own create_access_token — under backend/conftest.py both
    the auth_guard middleware and the require_auth dependency verify with
    the same test JWT_SECRET_KEY, so the token passes both gates."""
    import hashlib

    from utils.jwt_utils import create_access_token
    from database.config import SessionLocal
    from models.core import User, UserRole

    db = SessionLocal()
    try:
        user = db.query(User).filter_by(username="admin").first()
        if not user:
            user = User(username="admin", email="admin@foundation.com",
                        hashed_password=hashlib.sha256(b"CHANGE_ME_ADMIN").hexdigest(),
                        full_name="test-admin", role=UserRole.ADMIN, is_active=True)
            db.add(user)
            db.commit()
            db.refresh(user)
        token = create_access_token(
            {"sub": "admin", "user_id": user.id, "role": "ADMIN"})
    finally:
        db.close()
    return {"Authorization": f"Bearer {token}"}


class TestContractSourcesAPI:
    def test_task_vocab_api_valid_200(self, client, auth_headers):
        doc = task_vocabulary_contract()
        entry = doc["task_types"][0]
        resp = client.post("/api/v1/contract-sources/task-vocabulary/validate",
                           headers=auth_headers,
                           json={"task_type": entry["task_type"],
                                 "params": _valid_spec(entry)})
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["ok"] is True and body["category"] == entry["category"]

    def test_task_vocab_api_unknown_type_422(self, client, auth_headers):
        resp = client.post("/api/v1/contract-sources/task-vocabulary/validate",
                           headers=auth_headers,
                           json={"task_type": "no_such_type", "params": {}})
        assert resp.status_code == 422
        assert resp.json()["detail"]["error"] == "unknown_task_type"

    def test_task_vocab_api_missing_required_422(self, client, auth_headers):
        doc = task_vocabulary_contract()
        entry = doc["task_types"][0]
        spec = _valid_spec(entry)
        spec.pop(next(iter(spec)))
        resp = client.post("/api/v1/contract-sources/task-vocabulary/validate",
                           headers=auth_headers,
                           json={"task_type": entry["task_type"], "params": spec})
        assert resp.status_code == 422
        assert any(d["kind"] == "missing_required"
                   for d in resp.json()["detail"]["diffs"])

    def test_task_vocab_api_wrong_param_type_422(self, client, auth_headers):
        doc = task_vocabulary_contract()
        entry = doc["task_types"][0]
        name = next(iter(entry["params"]["required"]))
        spec = _valid_spec(entry)
        spec[name] = 12345  # 声明为 string 的字段喂整数
        resp = client.post("/api/v1/contract-sources/task-vocabulary/validate",
                           headers=auth_headers,
                           json={"task_type": entry["task_type"], "params": spec})
        assert resp.status_code == 422
        assert any(d["kind"] == "type_mismatch" and d["param"] == name
                   for d in resp.json()["detail"]["diffs"])

    def test_event_api_parse_v2_event_200(self, client, auth_headers):
        ev = _make_v2_event(random.Random(SEED), omit=("actor",))
        resp = client.post("/api/v1/contract-sources/event-schema/parse",
                           headers=auth_headers,
                           json={"event": ev, "consumer_version": 1})
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["ok"] is True
        assert body["parsed"]["actor"] == "system"  # 缺失可选字段用默认值
        assert "actor" in body["defaults_applied"]
        assert "trace_id" in body["ignored_fields"]

    def test_event_api_type_drift_422(self, client, auth_headers):
        ev = _make_v2_event(random.Random(SEED))
        ev["seq"] = "not-an-int"
        resp = client.post("/api/v1/contract-sources/event-schema/parse",
                           headers=auth_headers,
                           json={"event": ev, "consumer_version": 1})
        assert resp.status_code == 422
        detail = resp.json()["detail"]
        assert detail["error"] == "schema_drift"
        assert detail["diffs"][0]["field"] == "seq"

    def test_registry_api_valid_200(self, client, auth_headers):
        resp = client.post("/api/v1/contract-sources/capability-registry/validate",
                           headers=auth_headers,
                           json={"capability": "task_dispatch", "evidence_level": "REAL"})
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["ok"] is True and body["registered"] is True

    def test_registry_api_missing_evidence_level_422(self, client, auth_headers):
        resp = client.post("/api/v1/contract-sources/capability-registry/validate",
                           headers=auth_headers,
                           json={"capability": "task_dispatch"})
        assert resp.status_code == 422
        assert resp.json()["detail"]["error"] == "missing_evidence_level"

    def test_registry_api_invalid_evidence_level_422(self, client, auth_headers):
        resp = client.post("/api/v1/contract-sources/capability-registry/validate",
                           headers=auth_headers,
                           json={"capability": "task_dispatch", "evidence_level": "GOLD"})
        assert resp.status_code == 422
        assert resp.json()["detail"]["error"] == "invalid_evidence_level"

    def test_api_endpoints_require_auth_dependency(self, client):
        """3 端点全部挂 require_auth（结构性判据，不依赖种子账号）。"""
        from api.deps import require_auth
        from main import app

        for path in ("/api/v1/contract-sources/task-vocabulary/validate",
                     "/api/v1/contract-sources/event-schema/parse",
                     "/api/v1/contract-sources/capability-registry/validate"):
            route = next(r for r in app.routes if getattr(r, "path", None) == path)
            assert any(d.dependency is require_auth for d in route.dependencies), path
