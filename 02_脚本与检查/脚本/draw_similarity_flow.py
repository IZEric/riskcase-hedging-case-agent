# -*- coding: utf-8 -*-
"""画"相似度框架使用流程"示意图，输出 PNG。
用法：python draw_similarity_flow.py
依赖：pip install matplotlib
输出：01_报告与任务单\RiskCase_相似度框架使用流程图_2026-11-22.png
改文字只改下面 BOXES / DIAMONDS / ARROWS 三个表，不用动绘图函数。
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Polygon, Rectangle
from pathlib import Path

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

OUT = Path(r"d:\同步安装包\AI Agent 工程\Week13-风险案例智能体RiskCase Agent"
           r"\01_报告与任务单\RiskCase_相似度框架使用流程图_2026-11-22.png")

# ---- 配色 ----
C_INPUT = "#2f5597"   # 深蓝：输入
C_STEP = "#dce6f2"    # 浅蓝：处理步骤
C_GATE = "#fff2cc"    # 浅黄：判定
C_GOOD = "#d9ead3"    # 浅绿：进包
C_BAD = "#f4cccc"     # 浅红：非成功终态
C_OUT = "#e8e8e8"     # 灰：出局备查
EDGE = "#3c4043"
BAND_FC = "#fafafa"

fig, ax = plt.subplots(figsize=(13, 19), dpi=150)
ax.set_xlim(0, 100)
ax.set_ylim(0, 210)
ax.axis("off")

def box(cx, cy, w, h, text, fc=C_STEP, tc="black", fs=10):
    ax.add_patch(FancyBboxPatch((cx - w / 2, cy - h / 2), w, h,
                 boxstyle="round,pad=0.4", fc=fc, ec=EDGE, lw=1.2))
    ax.text(cx, cy, text, ha="center", va="center", fontsize=fs,
            color=tc, linespacing=1.55)

def diamond(cx, cy, w, h, text, fs=9.5):
    ax.add_patch(Polygon([(cx, cy + h / 2), (cx + w / 2, cy),
                          (cx, cy - h / 2), (cx - w / 2, cy)],
                 closed=True, fc=C_GATE, ec=EDGE, lw=1.2))
    ax.text(cx, cy, text, ha="center", va="center", fontsize=fs, linespacing=1.45)

def arrow(x1, y1, x2, y2, label="", lx=None, ly=None, fs=8.8):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>",
                 mutation_scale=15, color=EDGE, lw=1.3, shrinkA=1, shrinkB=1))
    if label:
        ax.text(lx if lx is not None else (x1 + x2) / 2,
                ly if ly is not None else (y1 + y2) / 2 + 1.2,
                label, fontsize=fs, ha="left" if lx is not None else "center",
                va="center", color="#1a1a1a",
                bbox=dict(fc="white", ec="none", pad=0.4))

# ---- 标题与图例 ----
ax.text(50, 205, "RiskCase 相似度框架使用流程（拿到一份企业输入之后）",
        ha="center", fontsize=15.5, fontweight="bold")
ax.text(50, 200.5, "门槛先于打分 · 缺失不插补 · 每个分数可回溯到 source_id · 全流程与《相似度量化方案》§4 一致",
        ha="center", fontsize=9, color="#666666")
for i, (name, fc) in enumerate([("输入", C_INPUT), ("处理", C_STEP), ("判定", C_GATE),
                                ("进包", C_GOOD), ("非成功终态", C_BAD), ("出局备查", C_OUT)]):
    x = 2 + i * 13.5
    ax.add_patch(Rectangle((x, 196), 3, 2.2, fc=fc, ec=EDGE, lw=0.8))
    ax.text(x + 4, 197.1, name, fontsize=8.5, va="center")

# ---- 三个阶段底色 ----
for (y0, y1, label) in [(148, 190, "阶段一 · 接输入与准入"),
                        (66, 144, "阶段二 · 算目标侧指标并逐案例打分"),
                        (4, 62, "阶段三 · 落位与出包")]:
    ax.add_patch(Rectangle((8, y0), 91, y1 - y0, fc=BAND_FC, ec="#dddddd",
                 lw=1, zorder=0))
    ax.text(5, (y0 + y1) / 2, label, rotation=90, ha="center", va="center",
            fontsize=9.5, fontweight="bold", color="#888888")

# ---- 阶段一 ----
box(38, 186, 46, 8, "企业输入到达\n任务信封（company_id · as_of · generation_id）\n＋ 目标企业材料（公告 · 财报 · 衍生品附注）",
    fc=C_INPUT, tc="white", fs=9.5)
diamond(38, 170, 30, 10, "身份确认\ncompany_id 能唯一确认？")
box(82, 170, 30, 9, "终态 A\nIDENTITY_AMBIGUOUS\n停止企业专属分析", fc=C_BAD, fs=9)
diamond(38, 154, 32, 12, "权限闸门\n必需来源的 model_permission\n全部 ALLOWED？")
box(82, 154, 30, 9, "终态 B\nSOURCE_PERMISSION_UNKNOWN\n未知不默认允许", fc=C_BAD, fs=9)
arrow(38, 182, 38, 175)
arrow(53, 170, 67, 170, "否", lx=57, ly=171.8)
arrow(38, 165, 38, 160, "是", lx=39.5, ly=162.5)
arrow(54, 154, 67, 154, "有 UNKNOWN", lx=56, ly=155.8)
arrow(38, 148, 38, 142, "通过", lx=39.5, ly=145)

# ---- 阶段二 ----
box(38, 138, 46, 8, "算目标侧 15 项指标值 x_t\n期末覆盖率 · 换手覆盖率 · 成本占比 · 相关 ρ …\n（只算目标企业自己，指标对照《字段字典》第 3 章）", fs=9.5)
diamond(38, 124, 32, 11, "相似度最低数据集齐？\n套保披露≥1年 · 主营构成 · 毛利率序列")
box(82, 124, 30, 9, "终态 C\n相似度记 INSUFFICIENT_DATA\ncase_records 为空", fc=C_BAD, fs=9)
box(38, 110, 48, 9, "对案例库逐家循环\n湖南裕能 301358 · 德方纳米 300769 ·\n天赐材料 002709 · 容百科技 688005", fs=9.5)
diamond(38, 97, 26, 8, "G1 商品同链？")
box(82, 97, 30, 9, "出局备查\nband = 出局\n留库不出包", fc=C_OUT, fs=9)
diamond(38, 84, 30, 8, "G2 方向同侧？（同为 INPUT_COST）", fs=9)
box(38, 71, 48, 9, "逐指标算相似度 s（15 项）→ 维度分 S_A…S_E（β 加权）\n数值 exp(-|Δ|/d) · 覆盖率 = 数值接近 + 区间归属一致\n等级型 · 相关系数型 · 分位型 各按公式", fs=9)
box(82, 71, 30, 9, "该案例标 INSUFFICIENT_DATA\n不出 case_records\n缺口进 data_gaps", fc=C_BAD, fs=9)
arrow(38, 134, 38, 129.5, "齐", lx=39.5, ly=132)
arrow(54, 124, 67, 124, "缺关键项", lx=56, ly=125.8)
arrow(38, 118.5, 38, 114.5)
arrow(38, 105.5, 38, 101)
arrow(51, 97, 67, 97, "否", lx=55, ly=98.8)
arrow(38, 93, 38, 88, "是", lx=39.5, ly=90.5)
arrow(53, 84, 67, 94, "否", lx=56, ly=85)
arrow(38, 80, 38, 75.5, "是", lx=39.5, ly=78)
arrow(62, 71, 67, 71, "coverage < 0.6", lx=62.5, ly=73.2)

# ---- 阶段三 ----
diamond(38, 56, 42, 10, "分档：S≥0.75 高 · 0.55–0.75 中 ·\n0.35–0.55 低 · S<0.35 出局", fs=8.5)
box(82, 56, 30, 9, "出局备查\n（S < 0.35）\n留库不出包", fc=C_OUT, fs=9)
box(38, 40, 48, 9, "查红线状态（机械判定）\nred_line_status：hit / clear / unknown\n× 相似度档位 → 采纳矩阵落位", fs=9.5)
box(82, 40, 30, 9, "仅行业背景参考\n不进 case_records", fc=C_OUT, fs=9)
box(20, 24, 26, 8, "正面参考\n进 case_records", fc=C_GOOD, fs=9.5)
box(58, 24, 34, 8, "反面教材（价值最高）\n进 case_records 首位，\n写明不可复制项", fc=C_BAD, fs=9.5)
box(50, 10, 88, 9, "写 case_match_results（逐指标带 source_ids）→ 组装 CaseAnalysisBundle（data_gaps 不许为空）\nschema 校验 + check_chain 35 项 → 交下游 Derivative（仅 outcome = SUCCESS 可被消费）", fs=9)
arrow(38, 66.5, 38, 60.5)
arrow(55, 56, 67, 56, "S < 0.35", lx=57, ly=57.8)
arrow(38, 51.5, 38, 44.5, "高 / 中 / 低相似", lx=39.5, ly=48)
arrow(62, 40, 67, 40, "低相似", lx=62.5, ly=42)
arrow(32, 35.5, 20, 28, "未触红线", lx=17, ly=32)
arrow(44, 35.5, 56, 28, "触红线", lx=58, ly=32)
arrow(20, 20, 32, 14.5)
arrow(56, 20, 48, 14.5)

fig.savefig(OUT, bbox_inches="tight", facecolor="white")
print(f"已输出：{OUT}")
