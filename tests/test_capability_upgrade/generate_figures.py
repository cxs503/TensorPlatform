"""
生成能力审计表和升级路径图

验收判据 A6: pytest + 2 图（能力审计表、升级路径图）
"""

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

# 添加路径
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from test_propeller_open_water_upgrade import upgrade_propeller_open_water
from test_calc_resistance_upgrade import upgrade_calc_resistance
from test_misc_stubs_upgrade import upgrade_misc_stubs


def generate_audit_table_figure(output_dir: Path):
    """生成能力审计表图。"""
    # 获取升级结果
    propeller_result = upgrade_propeller_open_water()
    resistance_result = upgrade_calc_resistance()
    stubs_result = upgrade_misc_stubs()

    # 准备数据
    capabilities = [
        ("propeller.open_water", "MOCK", propeller_result.new_level),
        ("calc.resistance", "MOCK", resistance_result.new_level),
        ("misc.stubs", "STUB", stubs_result.new_level),
        ("calc.stability", "REAL", "REAL"),  # 负控：已 REAL 能力不变
        ("geometry.hydro_curves", "REAL", "REAL"),  # 负控：已 REAL 能力不变
    ]

    # 创建图表
    fig, ax = plt.subplots(figsize=(12, 8))

    # 准备数据
    cap_names = [c[0] for c in capabilities]
    old_levels = [c[1] for c in capabilities]
    new_levels = [c[2] for c in capabilities]

    # 颜色映射
    level_colors = {
        "REAL": "#4CAF50",  # Green
        "MOCK": "#FF9800",  # Orange
        "STUB": "#F44336",  # Red
        "WITHHELD": "#9E9E9E",  # Gray
        "NOT_SUPPORTED": "#616161",  # Dark Gray
    }

    # 绘制条形图
    y_pos = range(len(cap_names))
    bars_old = ax.barh([y - 0.2 for y in y_pos], [1] * len(cap_names), 
                       color=[level_colors.get(l, "#9E9E9E") for l in old_levels],
                       alpha=0.5, label="Before")
    bars_new = ax.barh([y + 0.2 for y in y_pos], [1] * len(cap_names),
                       color=[level_colors.get(l, "#9E9E9E") for l in new_levels],
                       alpha=0.5, label="After")

    # 添加标签
    for i, (cap, old, new) in enumerate(capabilities):
        ax.text(1.1, i - 0.2, old, va='center', ha='left', fontsize=9)
        ax.text(1.1, i + 0.2, new, va='center', ha='left', fontsize=9, fontweight='bold')

    # 设置图表属性
    ax.set_yticks(list(y_pos))
    ax.set_yticklabels(cap_names)
    ax.set_xlabel('Capability')
    ax.set_title('Capability Audit Table: MOCK/STUB → REAL Upgrade')
    ax.set_xlim(0, 2)
    ax.set_xticks([])

    # 添加图例
    ax.legend(loc='lower right')

    # 添加网格
    ax.grid(axis='x', alpha=0.3)

    # 调整布局
    plt.tight_layout()

    # 保存图表
    fig.savefig(output_dir / "audit_table.png", dpi=150, bbox_inches='tight')
    plt.close(fig)

    print(f"Saved audit table figure to: {output_dir / 'audit_table.png'}")


def generate_upgrade_path_figure(output_dir: Path):
    """生成升级路径图。"""
    # 获取升级结果
    propeller_result = upgrade_propeller_open_water()
    resistance_result = upgrade_calc_resistance()
    stubs_result = upgrade_misc_stubs()

    # 准备数据
    upgrade_paths = [
        {
            "capability_id": "propeller.open_water",
            "old_level": "MOCK",
            "new_level": propeller_result.new_level,
            "steps": [
                "使用 ll_kernel 替换 serving hand-fit",
                "运行 6 项结构不变量检查 (I1-I6)",
                "对比 ll_kernel vs serve_kernel_replay",
                "判定升级",
            ],
            "metrics": {
                "structural_pass": f"{propeller_result.structural_pass_count}/{propeller_result.structural_total}",
                "ll_pass": f"{propeller_result.ll_pass_count}/{propeller_result.ll_total}",
                "serve_pass": f"{propeller_result.serve_pass_count}/{propeller_result.serve_total}",
            },
        },
        {
            "capability_id": "calc.resistance",
            "old_level": "MOCK",
            "new_level": resistance_result.new_level,
            "steps": [
                "验证 ITTC-1957 摩擦线",
                "对比 SUBOFF 基准",
                "对比 Holtrop-Mennen 文献值",
                "判定升级",
            ],
            "metrics": {
                "friction_pass": f"{resistance_result.friction_pass_count}/{resistance_result.friction_total}",
                "suboff_pass": f"{resistance_result.suboff_pass_count}/{resistance_result.suboff_total}",
                "hm_pass": f"{resistance_result.hm_pass_count}/{resistance_result.hm_total}",
            },
        },
        {
            "capability_id": "misc.stubs",
            "old_level": "STUB",
            "new_level": stubs_result.new_level,
            "steps": [
                "定义 stub 端点清单",
                "实现 stub 响应",
                "验证端点可访问性",
                "判定升级",
            ],
            "metrics": {
                "endpoints": str(stubs_result.endpoint_count),
                "accessible": str(stubs_result.all_accessible),
                "structured": str(stubs_result.response_valid),
            },
        },
    ]

    # 创建图表
    fig, ax = plt.subplots(figsize=(14, 10))

    # 绘制升级路径
    y_start = 0.9
    y_step = 0.25

    for i, path in enumerate(upgrade_paths):
        y = y_start - i * y_step * 3

        # 绘制能力名称
        ax.text(0.05, y, path["capability_id"], fontsize=14, fontweight='bold', va='top')

        # 绘制等级变化
        level_colors = {"REAL": "#4CAF50", "MOCK": "#FF9800", "STUB": "#F44336"}
        ax.text(0.05, y - 0.05, f"{path['old_level']} → {path['new_level']}",
                fontsize=12, color=level_colors.get(path["new_level"], "#9E9E9E"), va='top')

        # 绘制步骤
        for j, step in enumerate(path["steps"]):
            ax.text(0.1, y - 0.1 - j * 0.08, f"Step {j+1}: {step}",
                    fontsize=10, va='top')

        # 绘制指标
        metrics_y = y - 0.1 - len(path["steps"]) * 0.08 - 0.05
        for k, (metric_name, metric_value) in enumerate(path["metrics"].items()):
            ax.text(0.1, metrics_y - k * 0.06, f"{metric_name}: {metric_value}",
                    fontsize=9, va='top', color='#666666')

        # 绘制连接线
        if i < len(upgrade_paths) - 1:
            ax.plot([0.05, 0.05], [y - 0.3, y - y_step * 3], 'k--', alpha=0.3)

    # 设置图表属性
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis('off')
    ax.set_title('Upgrade Path: MOCK/STUB → REAL', fontsize=16, fontweight='bold', pad=20)

    # 添加图例
    legend_elements = [
        mpatches.Patch(color='#4CAF50', label='REAL'),
        mpatches.Patch(color='#FF9800', label='MOCK'),
        mpatches.Patch(color='#F44336', label='STUB'),
    ]
    ax.legend(handles=legend_elements, loc='upper right')

    # 调整布局
    plt.tight_layout()

    # 保存图表
    fig.savefig(output_dir / "upgrade_path.png", dpi=150, bbox_inches='tight')
    plt.close(fig)

    print(f"Saved upgrade path figure to: {output_dir / 'upgrade_path.png'}")


def main():
    """生成所有图表。"""
    output_dir = Path("/root/tp-agent/work/m34622/artifacts/m34622")
    output_dir.mkdir(parents=True, exist_ok=True)

    generate_audit_table_figure(output_dir)
    generate_upgrade_path_figure(output_dir)

    print(f"\nAll figures saved to: {output_dir}")


if __name__ == "__main__":
    main()
