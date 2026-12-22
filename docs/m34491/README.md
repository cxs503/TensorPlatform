# P9069W2-N05 · Seakeeping 证据链自动化成熟化

**节点**：P9069W2-N05（依赖 N02）
**仓库**：TensorPlatform
**分支**：agent/m34491
**报告**：id=36383（:8010 /api/v1/tensor/reports）

## 交付物

| 路径 | 说明 |
|---|---|
| `tools/evidence_chain/` | 通用证据链→能力登记管线（零领域语义）：registry/validate/ledger/pipeline/lexicon/cli |
| `config/evidence_chain/` | 域数据注入：`seakeeping_rao_stf.json`（登记规格）+ `domain_lexicon.json`（C7 词表，28 词） |
| `scripts/evidence_chain_seakeeping.py` | 生产入口：消费 N02 工件 → 一键登记 |
| `tests/evidence_chain/test_evidence_chain_pipeline.py` | 7 用例（C1–C7），合成域名夹具 |
| `tests/evidence_chain/fixtures/` | 合成夹具（spec + pass 工件 + fail 工件） |
| `runs/evidence_chain/figures/` | 管线流程图 + 判据结果图 |

## 判据结果（7/7 PASS）

| 判据 | 结果 | 证据 |
|---|---|---|
| C1 自洽检查自动化 | PASS | pytest test_c1 + 登记记录（timestamp+sha256+pass/fail） |
| C2 ITTC 对标自动化 | PASS | pytest test_c2 + 登记记录（error+provenance+pass/fail） |
| C3 能力登记 | PASS（readiness demo） | 真实台账副本端到端：registered=True，21→22 能力 |
| C4 台账更新 violations=0 | PASS | 对账器复跑 violations=0 |
| C5 负控（注入失败→拒绝） | PASS | pytest test_c5：无新条目 + rejection_reason |
| C6 幂等（两次 sha256 一致） | PASS | pytest test_c6：registry+verdict 字节一致 |
| C7 零领域语义（hits=0） | PASS | pytest test_c7：28 词扫描管线代码+测试 hits=0 |

## 诚实边界（honest limitation）

**生产台账的 `seakeeping.rao_stf=REAL` 实际登记被 N02 的 in-flight 状态阻塞**。
P9069W2-N02（mission 34488）的 STF 验证工件尚未落盘。本节点的 C3/C4 用
**真实台账副本 + 合成工件**做了端到端演练（readiness demo），证明管线就绪；
待 N02 工件落盘后跑：

```
python3 scripts/evidence_chain_seakeeping.py \
    --artifact /path/to/n02_stf_artifact.json \
    --clock <UTC> \
    --out runs/evidence_chain/seakeeping_rao_stf
```

即可一键登记 `seakeeping.rao_stf=REAL`（violations=0）。

## 复现

```
python3 -m pytest tests/evidence_chain/test_evidence_chain_pipeline.py -q   # 7/7 PASS
python3 -m tools.evidence_chain.cli lexicon \
    --lexicon config/evidence_chain/domain_lexicon.json \
    --paths tools/evidence_chain tests/evidence_chain                        # hits=0
```
