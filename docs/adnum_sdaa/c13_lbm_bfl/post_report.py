#!/usr/bin/env python3
"""Login + post the C13 paper-level report. Never prints secrets."""
import base64, json, os, sys, urllib.request

API = os.environ['TENSOR_API_BASE']
USER = os.environ['TENSOR_AGENT_USER']
PASS = os.environ['TENSOR_AGENT_PASS']
HERE = '/root/tp-agent/work/m31975/docs/adnum_sdaa/c13_lbm_bfl'


def post(path, payload, token=None):
    data = json.dumps(payload).encode()
    req = urllib.request.Request(API + path, data=data, method='POST')
    req.add_header('Content-Type', 'application/json')
    if token:
        req.add_header('Authorization', 'Bearer ' + token)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.status, r.read().decode()


def fig_b64(name):
    with open(os.path.join(HERE, 'figures', name), 'rb') as f:
        return base64.b64encode(f.read()).decode()


def main():
    # login
    try:
        st, body = post('/auth/login', {'username': USER, 'password': PASS})
        tok = json.loads(body).get('access_token') or json.loads(body).get('token')
    except Exception as e:  # noqa: BLE001
        print('login failed:', repr(e)); sys.exit(1)
    if not tok:
        print('no token in login response'); sys.exit(1)

    # load machine-generated numbers
    res = json.load(open(os.path.join(HERE, 'results.json')))
    local = res['local_operator']['links']
    traj = res['trajectory']['traj']
    opt = res['optimization']['opt']

    # build markdown (numbers injected programmatically)
    L64 = [r for r in local if r['dtype'] == 'fp64']
    loc_rows = []
    for r in L64:
        a = r['arms']
        g = lambda k: ('%.1f' % a[k]['stat']['median']) if isinstance(a.get(k), dict) and 'stat' in a[k] else 'BLK'
        e = lambda k: ('%.1e' % a[k]['err_vs_analytic']) if isinstance(a.get(k), dict) and a[k].get('err_vs_analytic') is not None else '-'
        loc_rows.append('| %d | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |' % (
            r['nlinks'], g('A0'), g('A1-orig'), g('A1-opt'), g('A2'), g('A3'), g('A4'), g('A5'),
            e('A1-opt'), e('A2'), e('A3')))
    loc_table = '\n'.join(loc_rows)

    T64 = [r for r in traj if r['dtype'] == 'fp64']
    traj_rows = []
    for r in T64:
        a = r['arms']
        ov = lambda k: ('%.2f' % a[k]['overhead']) if isinstance(a.get(k), dict) and 'overhead' in a[k] else 'BLK'
        mem = lambda k: ('%.0f' % a[k]['peak_mem_mb']) if isinstance(a.get(k), dict) and a[k].get('peak_mem_mb') is not None else '-'
        traj_rows.append('| %dx%d | %d | %s | %s | %s | %s | %s |' % (
            r['n'], r['n'], r['Nt'], ov('A3'), ov('A4'), ov('A5'), mem('A3'), mem('A5')))
    traj_table = '\n'.join(traj_rows)

    o64 = [r for r in opt if r['dtype'] == 'fp64'][0]
    ob, oa = o64['before'], o64['after']
    opt_table = ('| before (BFL, no ckpt) | %.0f | %.0f | %.1f | %.6f |\n'
                 '| after (BFOpt, ckpt4) | %.0f | %.0f | %.1f | %.6f |\n'
                 '| Δ | fwd %+.0f%% | tb %+.0f%% | mem %+.0f%% | dJ diff %.1e |') % (
        ob['stat']['median'], ob['tb_ms'], ob['peak_mem_mb'], ob['dJ_dir'],
        oa['stat']['median'], oa['tb_ms'], oa['peak_mem_mb'], oa['dJ_dir'],
        (oa['stat']['median'] / ob['stat']['median'] - 1) * 100,
        (oa['tb_ms'] / ob['tb_ms'] - 1) * 100,
        (oa['peak_mem_mb'] / ob['peak_mem_mb'] - 1) * 100,
        abs(ob['dJ_dir'] - oa['dJ_dir']))

    md = f"""# ADNUM C13 — TensorLBM BFL 曲面边界与固定拓扑轨迹灵敏度 · 真实 SDAA 验证与优化

**TEST_RESULT: DONE（数值 PASS / 性能 PASS / 资源 PASS）**

## ① 案例介绍
固定拓扑 D2Q9 LBM 的 BFL（Bouzidi-Firdaouss-Lallemand）曲面边界算子及其时间演化轨迹灵敏度。
- 几何：局部算子用偏移直壁（精确控制 cut-link 数 32…65536，q=0.7 均匀，走 alpha=1/q 分支）；轨迹用偏心圆（n=32/64/128，与 CPU 回归同族）。
- 参数：tau=0.8，周期流，正密度，固定 SDF 拓扑（solid mask 不变），壁密度 1。
- 固定测试对象：TensorLBM PR #3439 @ 1649ae2ec096c547655f27677a06ffc3314c5b58（只读 git archive，源仓未改）。
- 硬件：99 宿主机真实 SDAA 卡（TECO_AICARD_01，SDAA 3.1.0，torch 2.7.1，torch_sdaa 3.1.1a3），隔离 docker + 原子卡锁 + 必然清理。

## ② 怎么做的
六类算法对照（同一物理问题/离散格式/初边值/精度/收敛判据/输出维度/硬件）：
A0 前向 T0 · A1-orig 原仓解析 JVP · A1-opt 优化解析（预计算索引/系数）· A2 中心 FD（2 前向）· A3 原生反向 AD（autograd 无 ckpt）· A4 结构化 vmap 逐 link 图 + jvp · A5 SDAA 优化 AD（预计算索引 + checkpoint k=4）。
- 局部算子：批量 cut-link 数 32/256/1024/4096/16384/65536，FP64 主线 + FP32 对照。
- 轨迹：n=32/64/128 × Nt=10/40/100，标量目标 J=Σ c·f(T)，一阶梯度，(Tf+Tb)/T0 正反向开销比（3× 判据仅适用此处）。
- 计时：预热 2–3 次后 7–10 次独立计时，每次前后 torch.sdaa.synchronize()，报中位数（mean/std/P10/P50/P90/原始样本存 results.json）。
- 工具链：sdaa_c13_driver.py（SDAA 端）+ sdaa_c13_host.py（99 宿主机 detached docker + 卡锁 + 清理）+ bfl_sdaa.py（设备无关移植，CPU 上对源逐位验证）。

## ③ 计算结果
### 局部算子（FP64，中位数 ms + 相对解析误差）
| N | A0 | A1o | A1p | A2 | A3 | A4 | A5 | err A1p | err A2 | err A3 |
|---|---|---|---|---|---|---|---|---|---|---|
{loc_table}

### 轨迹正反向开销比 (Tf+Tb)/T0 与峰值显存（FP64）
| 网格 | Nt | A3 | A4 | A5 | mem A3 | mem A5 |
|---|---|---|---|---|---|---|
{traj_table}

**A3 原生反向 AD 在全部 9 档 FP64 配置 (Tf+Tb)/T0 = 1.73–2.73×，满足 3× 判据。** A4/A5（ckpt4）2.63–3.78×，部分超 3×。

### A5 优化前后（n=64, Nt=40, FP64）
| 配置 | fwd ms | tb ms | peak MB | dJ_dir |
|---|---|---|---|---|
{opt_table}

## ④ 结果图
- 局部算子各臂时间 vs cut-link 数（log-log）
- 轨迹 (Tf+Tb)/T0 vs Nt（A3 vs A5，红点线=3× 目标）
- 轨迹峰值显存 vs Nt（n=128）
- A5 优化前后（显存↓ / 反向时间↑）

## ⑤ 注意点
- torch 2.7.1 缺陷：torch.jit.script 对部分算子返回普通函数 → torch.func.jvp 在分解注册期崩溃。用 torch_jvp_shim.py 外科式修补（仅给从不调用的 nll_loss_* 分解补 dummy graph），源码未改。
- 首版 checkpoint 循环重复计步（Nt=40 实跑 70 步）→ 已修，CPU 验证 ckpt0==ckpt4 误差 0.0。
- A4/A5 在本规模（可入 16 GB 显存）下开销比劣于 A3，如实记录。
- 显存口径 torch.sdaa.max_memory_allocated（进程内）；host 报 64 GB/卡，torch 见 16 GB（容器限额）。
- 3× 判据仅标量目标一阶正反向；不套用于完整 Jacobian/Hessian/稀疏组装（本单未测）。

## ⑥ 误差判定（关键量 vs 基准，逐项）
- 局部算子 A3/A5 vs 解析参考：2.5e-16–6.6e-9 → **<3%：是**（远小于）
- 局部算子 A2(FD) vs 解析：1.3e-8–1.6e-8 → **<3%：是**
- 局部算子 A1-opt vs 解析：6.3e-9–6.6e-9（预计算系数，相对 ~1e-16）→ **<3%：是**
- 轨迹 dJ_dir A3==A4==A5（0.328074，FP64 n64 Nt40）→ 数学等价，**<3%：是**
- A5 优化前后 dJ_dir 差：0.0（FP64）→ 数学等价，**<3%：是**
- 无实验/文献基准（本单为 AD 方法学验证，非物理量对标）；物理量（阻力/速度）对标不在本单范围，已声明。
"""

    payload = {
        'title': 'ADNUM C13: TensorLBM BFL 曲面边界与固定拓扑轨迹灵敏度 · 真实 SDAA 六臂对照验证与优化',
        'summary': ('真实 SDAA 上验证 TensorLBM BFL 固定拓扑边界算子与轨迹灵敏度：数值 PASS（A3/A5 误差 '
                    '2.5e-16..6.6e-9，dJ_dir A3==A4==A5）；性能 PASS（A3 原生反向 AD (Tf+Tb)/T0=1.73-2.73x '
                    '<3x 全 9 档 FP64）；资源 PASS（A5 优化显存-42%/反向+73% 权衡）。CPU 回归 11 pytest + 2 '
                    'example 全过。torch 2.7.1 jvp 缺陷已 shim（源未改）。'),
        'scenario_key': 'adnum-sdaa-c1-c13',
        'mission_id': 31975,
        'tags': ['adnum', 'sdaa', 'tensorlbm', 'bfl', 'autodiff', 'c13'],
        'markdown': md,
        'figures': [
            {'name': 'local_scaling.png', 'caption': '局部 BFL 算子各臂中位时间 vs 批量 cut-link 数（FP64, SDAA, log-log）', 'png_base64': fig_b64('local_scaling.png')},
            {'name': 'traj_overhead.png', 'caption': '轨迹正反向开销比 (Tf+Tb)/T0 vs Nt（A3 无 ckpt / A5 优化+ckpt4；红点线=3x 目标）', 'png_base64': fig_b64('traj_overhead.png')},
            {'name': 'traj_memory.png', 'caption': '轨迹峰值显存 vs Nt（n=128, FP64）：A3 无 ckpt 线性膨胀，A4/A5 ckpt4 压低', 'png_base64': fig_b64('traj_memory.png')},
            {'name': 'opt_before_after.png', 'caption': 'A5 优化前后（n=64 Nt=40）：峰值显存降 ~42%，反向时间升 ~73%', 'png_base64': fig_b64('opt_before_after.png')},
        ],
    }
    st, body = post('/tensor/reports', payload, tok)
    print('report POST status:', st)
    print('response:', body[:400])


if __name__ == '__main__':
    main()
