# -*- coding: utf-8 -*-
from PIL import Image, ImageDraw, ImageFont

W, H = 2000, 1120
BG = (245, 247, 250)
INK = (33, 43, 54)
MUTED = (100, 116, 139)
GREEN = (46, 125, 50)
ORANGE = (239, 108, 0)
BLUE = (21, 101, 192)
CARD = (255, 255, 255)
BORDER = (219, 225, 234)

FONT_DIR = "C:/Windows/Fonts/"
def f(name, size):
    return ImageFont.truetype(FONT_DIR + name, size)

TITLE = f("msyhbd.ttc", 54)
SUB = f("msyh.ttc", 22)
CARD_H = f("msyhbd.ttc", 28)
GROUP = f("msyhbd.ttc", 23)
BODY = f("msyh.ttc", 20)
SMALL = f("msyh.ttc", 18)

img = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(img)

d.rectangle([0, 0, W, 128], fill=(31, 58, 95))
d.text((48, 28), "RiskCase 数据盘点", font=TITLE, fill=(255, 255, 255))
d.text((50, 92), "湖南裕能 301358.SZ｜截至 2026-11-11｜57 个文件 / 6.8 MB｜导师检查版", font=SUB, fill=(203, 213, 225))
d.rounded_rectangle([W-290, 36, W-48, 92], radius=12, fill=(255, 255, 255))
d.text((W-266, 50), "数据收集阶段", font=f("msyhbd.ttc", 22), fill=(31, 58, 95))

def wrap(text, font, max_w):
    lines, cur = [], ""
    for ch in text:
        if ch == "\n":
            lines.append(cur); cur = ""; continue
        test = cur + ch
        if d.textlength(test, font=font) <= max_w:
            cur = test
        else:
            lines.append(cur); cur = ch
    if cur:
        lines.append(cur)
    return lines

def draw_bullet(x, y, text, max_w, bullet_color=GREEN):
    d.ellipse([x, y+10, x+8, y+18], fill=bullet_color)
    lines = wrap(text, BODY, max_w - 22)
    for ln in lines:
        d.text((x+22, y), ln, font=BODY, fill=INK)
        y += 29
    return y + 9

def draw_group(x, y, title, color):
    d.rounded_rectangle([x, y+2, x+6, y+28], radius=3, fill=color)
    d.text((x+16, y), title, font=GROUP, fill=color)
    return y + 42

def card(x, y, w, h, header, color):
    d.rounded_rectangle([x, y, x+w, y+h], radius=18, fill=CARD, outline=BORDER, width=2)
    d.rounded_rectangle([x, y, x+w, y+78], radius=18, fill=color)
    d.rectangle([x, y+58, x+w, y+78], fill=color)
    d.text((x+26, y+20), header, font=CARD_H, fill=(255, 255, 255))
    return y + 78

# card 1
x1, y1, cw, ch = 40, 165, 620, 900
cy = card(x1, y1, cw, ch, "01  已收集｜4 组 12 类", GREEN)
cx = x1 + 28
mw = cw - 56
cy += 24
cy = draw_group(cx, cy, "财务与经营", GREEN)
cy = draw_bullet(cx, cy, "财务摘要、利润表、资产负债表、现金流量表：2021—2025 + 2026Q3", mw)
cy = draw_bullet(cx, cy, "主营构成：产品/地区/行业，2021—2025 + 2026H1", mw)
cy = draw_bullet(cx, cy, "前五大客户/供应商：2021—2025（金额、占比；关联方待补）", mw)
cy += 10
cy = draw_group(cx, cy, "套保与公司", GREEN)
cy = draw_bullet(cx, cy, "2023—2026 套保公告、可行性分析、核查意见", mw)
cy = draw_bullet(cx, cy, "套期保值业务管理制度（2025-11-27）", mw)
cy = draw_bullet(cx, cy, "证券与衍生品投资专项报告 2023—2025", mw)
cy = draw_bullet(cx, cy, "碳酸锂交割厂库申请 / 获批公告", mw)
cy += 10
cy = draw_group(cx, cy, "市场数据", GREEN)
cy = draw_bullet(cx, cy, "LC 主力连续 + 8 个合约日行情：2023-07 至 2026-11-09", mw)
cy = draw_bullet(cx, cy, "广期所全部期权 2026-11-10（含 LC2701，未清洗）", mw, bullet_color=ORANGE)
cy = draw_bullet(cx, cy, "四川电池级碳酸锂现货：2022-05 至 2026-11-09", mw)
cy = draw_bullet(cx, cy, "碳酸锂产量：2009—2025，年频（待清洗）", mw)
cy = draw_bullet(cx, cy, "碳酸锂进出口：1995—2026-09，月频（待清洗）", mw)
cy = draw_bullet(cx, cy, "宏观：LPR 1Y/5Y、SHIBOR 1M/3M、USD/CNY、1Y 国债", mw)

# card 2
x2 = 690
cy = card(x2, y1, cw, ch, "02  还需收集｜P0 4 项 / P1 6 项", ORANGE)
cx = x2 + 28
mw = cw - 56
cy += 24
cy = draw_group(cx, cy, "P0：阻塞案例", ORANGE)
cy = draw_bullet(cx, cy, "数据清洗：产量/进出口/现货/宏观，表头第 32 行、日期为序列号", mw, bullet_color=ORANGE)
cy = draw_bullet(cx, cy, "广期所仓单日报：库存代理，2023-07 起", mw, bullet_color=ORANGE)
cy = draw_bullet(cx, cy, "招股书 / 问询回复 / IR：采购、定价、套保", mw, bullet_color=ORANGE)
cy = draw_bullet(cx, cy, "广期所 431 号公告原文：厂库、升贴水、发货速度", mw, bullet_color=ORANGE)
cy += 10
cy = draw_group(cx, cy, "P1：增强案例", ORANGE)
cy = draw_bullet(cx, cy, "2021/2022 客户/供应商全名：招股书 / 2022 年报", mw, bullet_color=ORANGE)
cy = draw_bullet(cx, cy, "期权清洗：从全部期权筛 LC2701 的认购/认沽", mw, bullet_color=ORANGE)
cy = draw_bullet(cx, cy, "历史 IV：当前只有 2026-11-10 快照", mw, bullet_color=ORANGE)
cy = draw_bullet(cx, cy, "宏观空白：LPR / 国债近期为空，需填充或补最新", mw, bullet_color=ORANGE)
cy = draw_bullet(cx, cy, "行业库存 / 开工率：Wind 无，标缺口，用仓单代理", mw, bullet_color=ORANGE)
cy = draw_bullet(cx, cy, "同行数据 / 商品报价快照：可选，不进主模型", mw, bullet_color=ORANGE)

# card 2 order box
oy = 760
d.rounded_rectangle([cx, oy, cx+mw, oy+220], radius=12, fill=(255, 248, 236), outline=(255, 204, 128), width=1)
d.text((cx+16, oy+12), "补数顺序", font=f("msyhbd.ttc", 21), fill=ORANGE)
orders = ["清洗产量 / 进出口", "导仓单日报", "下招股书 / 问询 / IR", "下 431 号公告", "清洗 LC2701 期权"]
for i, t in enumerate(orders):
    yy = oy + 48 + i * 32
    d.ellipse([cx+18, yy+3, cx+36, yy+21], fill=ORANGE)
    d.text((cx+22, yy+1), str(i+1), font=f("msyhbd.ttc", 15), fill=(255, 255, 255))
    d.text((cx+48, yy), t, font=SMALL, fill=(120, 70, 20))

# card 3
x3 = 1340
cy = card(x3, y1, cw, ch, "03  现在能做到哪一步", BLUE)
cx = x3 + 28
mw = cw - 56
cy += 24
cy = draw_group(cx, cy, "能完成", BLUE)
cy = draw_bullet(cx, cy, "财务与经营分析：收入、成本、毛利、客户/供应商集中度", mw, bullet_color=BLUE)
cy = draw_bullet(cx, cy, "套保制度/额度/流程：计划—审批—授权—交易—风控—披露", mw, bullet_color=BLUE)
cy = draw_bullet(cx, cy, "期货：价格、收益率、波动率、保证金、基差", mw, bullet_color=BLUE)
cy = draw_bullet(cx, cy, "期权：权利金、IV、Delta、组合策略损益", mw, bullet_color=BLUE)
cy = draw_bullet(cx, cy, "风险：VaR、压力测试、套保比率 0/50%/100% 情景", mw, bullet_color=BLUE)
cy = draw_bullet(cx, cy, "案例特征表：敞口 → 套保 → 风险", mw, bullet_color=BLUE)
cy += 10
cy = draw_group(cx, cy, "不能完成", (120, 120, 120))
cy = draw_bullet(cx, cy, "合同级敞口、定价公式、调价条款", mw, bullet_color=(150, 150, 150))
cy = draw_bullet(cx, cy, "逐笔持仓、实际套保比例、止损线", mw, bullet_color=(150, 150, 150))
cy = draw_bullet(cx, cy, "场外报价、结构条款、确认书", mw, bullet_color=(150, 150, 150))
cy = draw_bullet(cx, cy, "行业社会库存、开工率", mw, bullet_color=(150, 150, 150))
cy = draw_bullet(cx, cy, "2021/2022 客户/供应商全名（只有匿名排名）", mw, bullet_color=(150, 150, 150))
cy += 10
cy = draw_group(cx, cy, "结论", BLUE)
d.rounded_rectangle([cx, cy, cx+mw, cy+150], radius=12, fill=(232, 242, 253), outline=(144, 202, 249), width=1)
lines = wrap("可搭出“湖南裕能 2025 套保案例”的数值骨架；缺口集中在执行层与行业库存。先补 P0，再进入清洗/入库。", SMALL, mw-32)
yy = cy + 16
for ln in lines:
    d.text((cx+16, yy), ln, font=SMALL, fill=(13, 71, 161)); yy += 27

# footer
d.line([40, 1080, W-40, 1080], fill=(203, 213, 225), width=1)
d.text((40, 1092), "数据来源：Wind、巨潮资讯、广期所｜盘点：2026-11-11｜说明：橙色为缺口，灰色为公开不可得", font=f("msyh.ttc", 17), fill=MUTED)
d.text((W-380, 1092), "RiskCase 项目组", font=f("msyhbd.ttc", 17), fill=(31, 58, 95))

img.save("RiskCase_数据盘点_2026-11-11.png", quality=95)
print("saved")
