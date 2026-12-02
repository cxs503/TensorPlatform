-- ============================================================================
-- m29250 记忆回路四环 SQL 时间线·独立复算脚本（纯 SQL，零 Python）
-- 用法: psql -h 127.0.0.1 -U postgres -d tensorplatform -f recompute_timeline.sql
-- 对象: 真实教训 negk:loop:28940（来源失败单 m28940，kb_key=lesson:m28940）
-- 判据: 四环每环=表+行+时刻原文；时延=真实时刻相减；覆盖率=注入单/总单（当日）
-- ============================================================================

\echo '=== 环① 写入：来源失败单（tensor_dev_missions 行 28940）==='
SELECT id, status, fail_stage, created_at, finished_at
FROM tensor_dev_missions WHERE id = 28940;

\echo '=== 环① 写入：negative_knowledge_ledger 行（entry_id=negk:loop:28940）==='
SELECT id, entry_id, title, failure_kind, registered_at, status
FROM negative_knowledge_ledger WHERE entry_id = 'negk:loop:28940';

\echo '=== 环① 写入：knowledge_base 行（kb_key=lesson:m28940）==='
SELECT id, kb_key, ktype, created_at, injected_count, cited_count,
       last_hit_at, last_cited_at
FROM knowledge_base WHERE kb_key = 'lesson:m28940';

\echo '=== 环② 注入：knowledge_injections 全部行（按 injected_at 升序）==='
SELECT injection_id, mission_id, kb_id, kb_key, source,
       injected_at, cited_at, citation_count, citation_ref
FROM knowledge_injections
WHERE injection_id LIKE '%lesson:m28940%' OR kb_key = 'negk:loop:28940'
ORDER BY injected_at;

\echo '=== 环③ 命中：引用计数（kb 行 cited_count/last_cited_at + 注入行 citation_count）==='
SELECT kb.cited_count, kb.last_cited_at,
       (SELECT count(*) FROM knowledge_injections ki
        WHERE (ki.injection_id LIKE '%lesson:m28940%' OR ki.kb_key = 'negk:loop:28940')
          AND ki.cited_at IS NOT NULL) AS cited_injection_rows
FROM knowledge_base kb WHERE kb.kb_key = 'lesson:m28940';

\echo '=== 回路时延：教训产生 → 首次注入 → 首次引用（真实时刻相减）==='
SELECT
  (SELECT created_at FROM knowledge_base WHERE kb_key = 'lesson:m28940')            AS lesson_created_at,
  (SELECT min(injected_at::timestamptz) FROM knowledge_injections
     WHERE injection_id LIKE '%lesson:m28940%' OR kb_key = 'negk:loop:28940')        AS first_injected_at,
  (SELECT min(cited_at::timestamptz) FROM knowledge_injections
     WHERE (injection_id LIKE '%lesson:m28940%' OR kb_key = 'negk:loop:28940')
       AND cited_at IS NOT NULL)                                                     AS first_cited_at,
  extract(epoch FROM
    (SELECT min(injected_at::timestamptz) FROM knowledge_injections
       WHERE injection_id LIKE '%lesson:m28940%' OR kb_key = 'negk:loop:28940')
    - (SELECT created_at FROM knowledge_base WHERE kb_key = 'lesson:m28940')
  ) AS write_to_inject_s,
  extract(epoch FROM
    (SELECT min(cited_at::timestamptz) FROM knowledge_injections
       WHERE (injection_id LIKE '%lesson:m28940%' OR kb_key = 'negk:loop:28940')
         AND cited_at IS NOT NULL)
    - (SELECT min(injected_at::timestamptz) FROM knowledge_injections
       WHERE injection_id LIKE '%lesson:m28940%' OR kb_key = 'negk:loop:28940')
  ) AS inject_to_cite_s;

\echo '=== 覆盖率口径（当日）：注入单/总单 ==='
SELECT
  (SELECT count(DISTINCT mission_id) FROM knowledge_injections
     WHERE injected_at::date = CURRENT_DATE)                                        AS injected_missions,
  (SELECT count(*) FROM tensor_dev_missions
     WHERE created_at::date = CURRENT_DATE)                                         AS total_missions,
  round(
    (SELECT count(DISTINCT mission_id) FROM knowledge_injections
       WHERE injected_at::date = CURRENT_DATE)::numeric /
    nullif((SELECT count(*) FROM tensor_dev_missions
       WHERE created_at::date = CURRENT_DATE), 0), 4)                               AS coverage;
