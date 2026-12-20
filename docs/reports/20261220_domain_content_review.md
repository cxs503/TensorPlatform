# 域清单内容变更核验（2026-12-20）

本记录供 owner 复核，仅描述指定版本。现有审批链第 4 条与旧清单匹配。核验未产生新审批记录。

[主线 6892a219](https://github.com/cxs503/TensorPlatform/tree/6892a2196e8ee836ce7932a09b3f11336ecad839) 的 [contract tests](https://github.com/cxs503/TensorPlatform/actions/runs/50577524780/job/156063876775) 在 P162-N10 报告三处 `content_drift`。逐一读回三个 PR 的 base 与当前文件，旧字节与登记摘要一致，合并产物与指定主线一致。

| 文件（backend/api/domain/） | 来源 | 变更目的 |
|---|---|---|
| ship_benchmark.py | [#1463](https://github.com/cxs503/TensorPlatform/pull/1463/files) | 排除不可用比较，防止占位数字被计为科学证据 |
| ship_resistance.py | [#1450](https://github.com/cxs503/TensorPlatform/pull/1450/files) | 拒绝未收敛的摩阻参考值 |
| ship_seakeeping.py | [#1457](https://github.com/cxs503/TensorPlatform/pull/1457/files) | 用 JSON 空值表达未定义的截止频率 |

## 提交给 owner 的范围

仅更新下列 3 份文件的 SHA-256 及清单完整性摘要。40 个模块、56 项依赖登记（61 处引用）、归属、期限、允许次数、政策与历史审批均保持原样。词表检查覆盖 101 个文件、37 个词条，命中 0。词表摘要为 `fc1cb6307c527b5639c9564853c82f9dec1d17cae5adc5415ab7290c86f66705`。

```text
ship_benchmark.py
- ff8f2aea40d50050f307cc597600eb7533a91ab5596ffbf604256e7b58d45ece
+ ac318c7daa2f23c3e0ac657056e7b805d55fae695a85d1c5686ca7b2d0ef6cc0
ship_resistance.py
- b78a30016e1c705eb9b932db6227c0441ab159d8b69c39f7e0062a9b15b9ccd9
+ 2744e117789c1b79a650cb84c58dbb8ccfc58e84fc300d1c671b032732b057c6
ship_seakeeping.py
- 2969ce330ae964982dff10ecda138b4a030c04967572ad3d932e7c7a27cbccd1
+ 65d64c9f39849417b1d83dca5f54ab3b81ad67693f9043a44d83d906b9095abf
manifest.integrity.content_sha256
- 91ef985ef5c5a5ff393bdd54896eff3281584c3e263e10469ee7b5fb82b776b3
+ 7afbdced7f12f6cb8213bbd8d814a948de69a4e661bfe1a0b9506c7d51035e83
```

## 只读复核

使用上述主线版本运行，无需写入配置。部分工作区本地核验覆盖 40 个模块、所有已登记依赖路径和全部扫描目标。全树是否存在新增路径以 GitHub Actions 完整检出结果为准。

```bash
python - <<'PY'
from copy import deepcopy
from tools.audit import domain_surface_manifest as ds

files = ["ship_benchmark.py", "ship_resistance.py", "ship_seakeeping.py"]
check = ds.check(today="2026-12-20")
assert check["reasons"] == ["content_drift"]
assert check["word_scan"]["digest"] == "fc1cb6307c527b5639c9564853c82f9dec1d17cae5adc5415ab7290c86f66705"
candidate = deepcopy(ds.load_manifest())
assert ds.content_digest(candidate) == "91ef985ef5c5a5ff393bdd54896eff3281584c3e263e10469ee7b5fb82b776b3"
entries = {m["path"]: m for m in candidate["modules"]}
paths = ["backend/api/domain/" + name for name in files]
assert sorted(check["surface"]["content_drift"]) == paths
for path in paths:
    entries[path]["sha256"] = ds.sha256_file(ds.ROOT / path)
assert ds.content_digest(candidate) == "7afbdced7f12f6cb8213bbd8d814a948de69a4e661bfe1a0b9506c7d51035e83"
print("Content-only candidate verified")
PY
```

若主线漂移集合变化，请重新核验。只有收到针对该候选摘要的明确 owner 授权后才能使用现有 `bless` 追加实际批准记录，并重新执行完整契约检查。该决定仅适用于清单内容，科学正确性仍依赖独立验收。
