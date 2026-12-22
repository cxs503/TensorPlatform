-- 134_capability_cascade.sql —— 跨仓能力依赖图与验证级联 (P336W3-N04)
-- 幂等 DDL; 与 backend/services/capability_cascade/store.py::ensure_schema 同构。

-- 依赖图边 (审计留痕; graph_version 区分提取规则版本)
create table if not exists capability_dependency_edges (
    id            bigserial primary key,
    src_slug      text not null,
    dst_slug      text not null,
    src_repo      text not null,
    dst_repo      text not null,
    kind          text not null default 'slug_ref',
    weight        integer not null default 1,
    evidence      text,
    cross_repo    boolean not null default false,
    graph_version text not null default 'v1-r1',
    created_at    timestamptz not null default now(),
    unique (src_slug, dst_slug, graph_version)
);
create index if not exists idx_capdep_edges_src on capability_dependency_edges (src_slug);
create index if not exists idx_capdep_edges_dst on capability_dependency_edges (dst_slug);

-- 上游变更事件 (commit/verdict; (repo, kind, ref) 幂等)
create table if not exists cascade_trigger_events (
    id         bigserial primary key,
    repo       text not null,
    kind       text not null default 'commit',
    ref        text not null,
    payload    jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    unique (repo, kind, ref)
);
create index if not exists idx_cascade_events_created on cascade_trigger_events (created_at);

-- 验证队列 (级联生成的下游重验证任务; task_key 全局幂等)
create table if not exists cascade_verification_queue (
    id              bigserial primary key,
    task_key        text not null unique,
    capability_slug text not null,
    repo            text not null,
    upstream_repo   text not null,
    upstream_ref    text not null,
    trigger_kind    text not null,
    depth           integer not null default 1,
    priority        integer not null default 0,
    state           text not null default 'queued',
    job_spec        jsonb not null default '{}'::jsonb,
    result          jsonb,
    created_at      timestamptz not null default now(),
    started_at      timestamptz,
    finished_at     timestamptz
);
create index if not exists idx_cascade_queue_state on cascade_verification_queue (state, depth, priority);
create index if not exists idx_cascade_queue_cap on cascade_verification_queue (capability_slug);
