"""Real PostgreSQL integration fixtures; no shared or production database access."""
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile

try:
    import pgserver
except ModuleNotFoundError:  # 可选重依赖，缺失时整目录显式 skip
    pgserver = None
import pytest

# 注意：缺失 pgserver 时**不能**在 conftest 层调用 pytest.skip(allow_module_level=True)。
# conftest 的导入发生在 initial-conftest 阶段，此时 pytest 还没有 Items，抛 Skipped 会
# 变成 "Skipped during conftest import" 硬错误（pytest 9：退出码 1、整目录 ERROR），
# 而不是「整目录跳过」。正确的 WITHHELD 路径是下面的 pytest_collection_modifyitems：
# 收集完成后再给每个 item 打 skip 标记，门禁看到的是 skipped（退出码 0）。

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

def pytest_collection_modifyitems(config, items):
    if pgserver is not None:
        return
    reason = ("WITHHELD: pgserver 未安装 —— 真实 PostgreSQL 集成夹具不可用；pip install pgserver 后重跑")
    mark = pytest.mark.skip(reason=reason)
    for item in items:
        item.add_marker(mark)


if pgserver is not None:
    RUNTIME = tempfile.TemporaryDirectory(prefix="factory-project-tests-")
    runtime = Path(RUNTIME.name)
    transport = os.getenv("FACTORY_TEST_PG_TRANSPORT", "pgserver").strip().lower()
    if transport == "tcp":
        from factory_postgres_tcp import TemporaryTcpPostgres

        postgres = TemporaryTcpPostgres(
            runtime / "pg", binaries=Path(pgserver.__file__).parent / "pginstall" / "bin")
    elif transport == "pgserver":
        postgres = pgserver.get_server(runtime / "pg", cleanup_mode="stop")
    else:
        raise ValueError("FACTORY_TEST_PG_TRANSPORT must be pgserver or tcp")
    os.environ["DATABASE_URL"] = postgres.get_uri().replace("postgresql://", "postgresql+psycopg2://", 1)
    os.environ["JWT_SECRET_KEY"] = secrets.token_hex(32)
    os.environ["REFRESH_SECRET_KEY"] = secrets.token_hex(32)
    profile = json.loads((ROOT / "config/factory.example.json").read_text())
    profile["state_root"] = str(runtime / "agent")
    profile["projects"]["factory-project"]["path"] = str(ROOT)
    profile_file = runtime / "profile.json"
    profile_file.write_text(json.dumps(profile))
    os.environ["FACTORY_PROFILE"] = str(profile_file)

    from database.config import engine, SessionLocal
    from services.factory_bootstrap import bootstrap_development_database
    from sqlalchemy import text
    from utils.jwt_utils import create_token_pair, get_password_hash
    from fastapi.testclient import TestClient
    from factory_app import app

    bootstrap_development_database(engine)
    PASSWORD = secrets.token_urlsafe(24)
    HASH = get_password_hash(PASSWORD)


    @pytest.fixture()
    def factory():
        with engine.begin() as db:
            db.execute(text("TRUNCATE organizations, tensor_reports RESTART IDENTITY CASCADE"))
            db.execute(text("INSERT INTO organizations (id,name) VALUES (1,'TensorPlatform'),(2,'Other')"))
            for ident, name, role, org in ((1, "admin", "ADMIN", 1), (2, "engineer", "ENGINEER", 1),
                                          (3, "agent", "AGENT", 1), (4, "agent2", "AGENT", 1),
                                          (5, "viewer", "VIEWER", 1), (6, "other_agent", "AGENT", 2),
                                          (7, "other_admin", "ADMIN", 2)):
                db.execute(text("""INSERT INTO users
                    (id,username,email,hashed_password,role,organization_id)
                    VALUES (:id,:name,:email,:password,:role,:org)"""),
                           {"id": ident, "name": name, "email": name+"@factory.local",
                            "password": HASH, "role": role, "org": org})
        with TestClient(app) as client:
            def headers(ident):
                return {"Authorization": "Bearer " + create_token_pair({"user_id": ident})["access_token"]}
            yield {"client": client, "headers": headers, "password": PASSWORD,
                   "runtime": runtime, "sessions": SessionLocal, "engine": engine}


    def pytest_sessionfinish(session, exitstatus):
        engine.dispose()
        postgres.cleanup()
        RUNTIME.cleanup()
