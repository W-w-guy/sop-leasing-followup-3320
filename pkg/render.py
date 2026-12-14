"""渲染 3320 的三份交付物：跟进节奏表、例外处理表、跟进话术。

★ 表格里每个格都是服务端渲染进 HTML / 写进 CSV 的，不靠 JS。
★ 折扣档位与公海条件既在表格里展示，也在正文里逐条列明。
"""
from __future__ import annotations
import csv
import json
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
DOCS = os.path.join(ROOT, "docs")

# 明确禁止出现的具体价格模式（本单要求「不写价格」只针对挽留措施；3320 里折扣以百分比表达，不出现金额）
PRICE_PATTERNS = [r"¥\s*\d", r"￥\s*\d", r"\d+\s*元", r"\d+\s*万元",
                  r"\d+\s*/\s*月", r"\d+\s*/\s*天"]

FOLLOW_FIELDS = ["天数", "节点名称", "触发时点", "渠道", "关键动作（逐条）", "责任人",
                 "记录要求", "升级/转出条件", "配套话术"]
EXC_FIELDS = ["编号", "例外情形", "触发条件", "处理责任人", "处理步骤（逐条）",
              "禁止事项（逐条）", "时限", "留痕要求"]


def load():
    with open(os.path.join(ROOT, "data", "sop.json"), encoding="utf-8") as f:
        return json.load(f)


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def follow_rows(sop):
    out = []
    for f in sop["followups"]:
        out.append({
            "天数": "第 %d 天" % f["day"],
            "节点名称": f["name"],
            "触发时点": f["trigger"],
            "渠道": f["channel"],
            "关键动作（逐条）": "① " + " ② ".join(f["actions"]) if False else
                          " / ".join("%d) %s" % (i + 1, a) for i, a in enumerate(f["actions"])),
            "责任人": f["owner"],
            "记录要求": f["record"],
            "升级/转出条件": f["escalate"],
            "配套话术": f["script_id"],
        })
    return out


def exc_rows(sop):
    out = []
    for e in sop["exceptions"]:
        out.append({
            "编号": e["id"],
            "例外情形": e["name"],
            "触发条件": e["trigger"],
            "处理责任人": e["handler"],
            "处理步骤（逐条）": " / ".join("%d) %s" % (i + 1, s) for i, s in enumerate(e["steps"])),
            "禁止事项（逐条）": " / ".join("%d) %s" % (i + 1, s) for i, s in enumerate(e["forbidden"])),
            "时限": e["sla"],
            "留痕要求": e["record"],
        })
    return out


def write_csv(path, rows, fields):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})


def render_md(sop):
    L = []
    m = sop["meta"]
    L.append("# %s" % m["title"])
    L.append("")
    L.append("> %s" % m["note"])
    L.append("")
    L.append("| 项 | 内容 |")
    L.append("|---|---|")
    L.append("| 工单编号 | %s |" % m["code"])
    L.append("| 责任人 | %s |" % m["owner"])
    L.append("| 适用范围 | %s |" % m["scope"])
    L.append("| 版本 | %s |" % m["version"])
    L.append("")

    L.append("## 一、跟进节奏表")
    L.append("")
    L.append("方案报价发送后，按**第 3 / 7 / 14 个工作日**三个节点跟进。每个节点都有明确的动作、记录要求与转出条件。")
    L.append("")
    L.append("| 天数 | 节点 | 触发时点 | 渠道 | 关键动作 | 责任人 | 记录要求 | 升级/转出 | 话术 |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for f in sop["followups"]:
        acts = "<br>".join("%d) %s" % (i + 1, a) for i, a in enumerate(f["actions"]))
        L.append("| **第 %d 天** | %s | %s | %s | %s | %s | %s | %s | %s |"
                 % (f["day"], f["name"], f["trigger"], f["channel"], acts,
                    f["owner"], f["record"], f["escalate"], f["script_id"]))
    L.append("")
    L.append("### 节奏要点")
    L.append("")
    L.append("- 三个节点的间隔是 **3 → 7 → 14**，不是等距：前期密集确认接收与疑点，中期深入答疑，后期推决策。")
    L.append("- 每个节点都必须留 CRM 记录，否则视为未跟进——**没有记录的跟进不计入节奏**。")
    L.append("- 任一节点客户明确表示暂不考虑，不跳到下一节点打扰，转入例外处理 E4 的无回应计时。")
    L.append("")

    L.append("## 二、例外处理表")
    L.append("")
    L.append("四类例外：**超权限折扣、撞单、方案变更、长期无回应退回公海**。")
    L.append("")
    for e in sop["exceptions"]:
        L.append("### %s · %s" % (e["id"], e["name"]))
        L.append("")
        L.append("| 项 | 内容 |")
        L.append("|---|---|")
        L.append("| 触发条件 | %s |" % e["trigger"])
        L.append("| 处理责任人 | %s |" % e["handler"])
        L.append("| 时限 | %s |" % e["sla"])
        L.append("| 留痕要求 | %s |" % e["record"])
        L.append("")
        L.append("**处理步骤**")
        L.append("")
        for i, s in enumerate(e["steps"], 1):
            L.append("%d. %s" % (i, s))
        L.append("")
        L.append("**禁止事项**")
        L.append("")
        for s in e["forbidden"]:
            L.append("- ✗ %s" % s)
        L.append("")

    L.append("## 三、折扣审批档位（虚构）")
    L.append("")
    L.append("客户要求的折扣超出当前层级权限时，必须按档位逐级审批，**不得跳级、不得口头承诺**。")
    L.append("")
    L.append("| 层级 | 可批折扣上限 |")
    L.append("|---|---|")
    for t in sop["approval_thresholds"]:
        L.append("| %s | %s |" % (t["role"], t["max_discount"]))
    L.append("")
    L.append("> 超出 15% 的折扣一律一事一批，由总经理审批。**任何层级都不得在审批完成前向客户做出价格承诺。**")
    L.append("")

    L.append("## 四、退回公海条件")
    L.append("")
    L.append("**三条同时满足**才可退回公海：")
    L.append("")
    for i, c in enumerate(sop["public_sea"]["conditions"], 1):
        L.append("%d. %s" % (i, c))
    L.append("")
    L.append("- 判定逻辑：%s" % sop["public_sea"]["logic"])
    L.append("- 退回之后：%s" % sop["public_sea"]["after"])
    L.append("- 防滥用：%s" % sop["public_sea"]["anti_abuse"])
    L.append("")

    L.append("## 五、跟进话术（3 条）")
    L.append("")
    for s in sop["scripts"]:
        L.append("### %s · %s" % (s["id"], s["title"]))
        L.append("")
        L.append("**场景**：%s" % s["scene"])
        L.append("")
        L.append("**开场**：%s" % s["opening"])
        L.append("")
        L.append("**主体**")
        L.append("")
        for b in s["body"]:
            L.append("- %s" % b)
        L.append("")
        L.append("**收尾**：%s" % s["closing"])
        L.append("")
        L.append("**话术禁区**")
        L.append("")
        for a in s["avoid"]:
            L.append("- ✗ %s" % a)
        L.append("")
    return "\n".join(L) + "\n"


CSS = """
*{box-sizing:border-box}
body{margin:0;background:#FAFDFF;color:#1A1C1E;font:14px/1.7 -apple-system,"Segoe UI","Microsoft YaHei",sans-serif}
.wrap{max-width:1180px;margin:0 auto;padding:26px 22px 60px}
h1{font-size:25px;margin:0 0 6px}
h2{font-size:18px;margin:34px 0 12px;padding-bottom:8px;border-bottom:2px solid #E4E7EB}
h3{font-size:15px;margin:22px 0 8px;color:#0253C3}
.note{background:#FFF6EB;border-left:3px solid #F59E0B;padding:10px 13px;border-radius:8px;
 font-size:12.5px;margin:0 0 18px}
table{border-collapse:collapse;width:100%;font-size:12.5px;margin:10px 0 4px}
th,td{border:1px solid #D0D2D6;padding:8px 10px;text-align:left;vertical-align:top}
th{background:#E4E7EB;font-weight:600;white-space:nowrap}
td.day{font-weight:700;color:#0253C3;white-space:nowrap}
ol,ul{margin:6px 0;padding-left:22px}
li{margin:4px 0}
.bad{color:#B91C1C}
.ok{color:#047857}
.kv{margin:8px 0}
.tag{display:inline-block;background:#E9F1FF;color:#0253C3;border-radius:6px;
 padding:2px 9px;font-size:11.5px;margin-right:6px}
.card{background:#fff;border:1px solid #E4E7EB;border-radius:10px;padding:16px 18px;margin:12px 0}
@media (max-width:820px){ .wrap{padding:16px 12px 44px} h1{font-size:20px}
 table{font-size:11.5px} th,td{padding:6px 7px} }
"""


def render_html(sop):
    m = sop["meta"]
    parts = ["<!DOCTYPE html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">",
             "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">",
             "<title>%s</title><style>%s</style></head><body><div class=\"wrap\">"
             % (esc(m["title"]), CSS)]
    parts.append("<h1>%s</h1>" % esc(m["title"]))
    parts.append('<p class="note">%s</p>' % esc(m["note"]))
    parts.append('<div class="kv"><span class="tag">%s</span><span class="tag">责任人：%s</span>'
                 '<span class="tag">%s</span></div>' % (esc(m["code"]), esc(m["owner"]), esc(m["version"])))
    parts.append("<p>%s</p>" % esc(m["scope"]))

    parts.append("<h2>一、跟进节奏表</h2>")
    parts.append("<p>方案报价发送后，按 <b>第 3 / 7 / 14 个工作日</b> 三个节点跟进。每个节点都有明确的动作、记录要求与转出条件。</p>")
    parts.append("<table><tr><th>天数</th><th>节点</th><th>触发时点</th><th>渠道</th>"
                 "<th>关键动作</th><th>责任人</th><th>记录要求</th><th>升级/转出</th><th>话术</th></tr>")
    for f in sop["followups"]:
        acts = "<br>".join("%d) %s" % (i + 1, a) for i, a in enumerate(f["actions"]))
        parts.append('<tr><td class="day">第 %d 天</td><td><b>%s</b></td><td>%s</td><td>%s</td>'
                     "<td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>"
                     % (f["day"], esc(f["name"]), esc(f["trigger"]), esc(f["channel"]),
                        acts, esc(f["owner"]), esc(f["record"]), esc(f["escalate"]), esc(f["script_id"])))
    parts.append("</table>")
    parts.append('<div class="card"><b>节奏要点</b><ul>'
                 '<li>三个节点间隔是 <b>3 → 7 → 14</b>，不是等距：前期密集确认接收与疑点，中期深入答疑，后期推决策。</li>'
                 '<li>每个节点都必须留 CRM 记录，否则视为未跟进——<b>没有记录的跟进不计入节奏</b>。</li>'
                 '<li>任一节点客户明确表示暂不考虑，不跳到下一节点打扰，转入例外处理 E4 的无回应计时。</li>'
                 '</ul></div>')

    parts.append("<h2>二、例外处理表</h2>")
    parts.append("<p>四类例外：<b>超权限折扣、撞单、方案变更、长期无回应退回公海</b>。</p>")
    for e in sop["exceptions"]:
        parts.append('<div class="card"><h3>%s · %s</h3>' % (esc(e["id"]), esc(e["name"])))
        parts.append('<table><tr><th style="width:110px">项</th><th>内容</th></tr>')
        for k, v in (("触发条件", e["trigger"]), ("处理责任人", e["handler"]),
                     ("时限", e["sla"]), ("留痕要求", e["record"])):
            parts.append("<tr><td>%s</td><td>%s</td></tr>" % (esc(k), esc(v)))
        parts.append("</table>")
        parts.append("<b>处理步骤</b><ol>")
        for s in e["steps"]:
            parts.append("<li>%s</li>" % esc(s))
        parts.append("</ol><b>禁止事项</b><ul>")
        for s in e["forbidden"]:
            parts.append('<li class="bad">✗ %s</li>' % esc(s))
        parts.append("</ul></div>")

    parts.append("<h2>三、折扣审批档位（虚构）</h2>")
    parts.append("<p>客户要求的折扣超出当前层级权限时，必须按档位逐级审批，<b>不得跳级、不得口头承诺</b>。</p>")
    parts.append("<table><tr><th>层级</th><th>可批折扣上限</th></tr>")
    for t in sop["approval_thresholds"]:
        parts.append("<tr><td>%s</td><td>%s</td></tr>" % (esc(t["role"]), esc(t["max_discount"])))
    parts.append("</table>")
    parts.append('<p class="note">超出 15% 的折扣一律一事一批，由总经理审批。任何层级都不得在审批完成前向客户做出价格承诺。</p>')

    parts.append("<h2>四、退回公海条件</h2>")
    parts.append("<p><b>三条同时满足</b>才可退回公海：</p><ol>")
    for c in sop["public_sea"]["conditions"]:
        parts.append("<li>%s</li>" % esc(c))
    parts.append("</ol><div class=\"card\">")
    parts.append("<p><b>判定逻辑</b>：%s</p>" % esc(sop["public_sea"]["logic"]))
    parts.append("<p><b>退回之后</b>：%s</p>" % esc(sop["public_sea"]["after"]))
    parts.append('<p class="bad"><b>防滥用</b>：%s</p>' % esc(sop["public_sea"]["anti_abuse"]))
    parts.append("</div>")

    parts.append("<h2>五、跟进话术（3 条）</h2>")
    for s in sop["scripts"]:
        parts.append('<div class="card"><h3>%s · %s</h3>' % (esc(s["id"]), esc(s["title"])))
        parts.append("<p><b>场景</b>：%s</p>" % esc(s["scene"]))
        parts.append("<p><b>开场</b>：%s</p>" % esc(s["opening"]))
        parts.append("<p><b>主体</b></p><ul>")
        for b in s["body"]:
            parts.append("<li>%s</li>" % esc(b))
        parts.append("</ul><p><b>收尾</b>：%s</p>" % esc(s["closing"]))
        parts.append("<p><b>话术禁区</b></p><ul>")
        for a in s["avoid"]:
            parts.append('<li class="bad">✗ %s</li>' % esc(a))
        parts.append("</ul></div>")
    parts.append("</div></body></html>")
    return "".join(parts)


def main():
    sop = load()
    os.makedirs(DOCS, exist_ok=True)
    fr, er = follow_rows(sop), exc_rows(sop)
    write_csv(os.path.join(DOCS, "followup_cadence.csv"), fr, FOLLOW_FIELDS)
    write_csv(os.path.join(DOCS, "exception_handling.csv"), er, EXC_FIELDS)
    with open(os.path.join(DOCS, "sop_3320.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(render_md(sop))
    with open(os.path.join(DOCS, "sop_3320.html"), "w", encoding="utf-8", newline="\n") as f:
        f.write(render_html(sop))
    # 话术单独一份
    L = ["# 跟进话术（3 条）", "", "> %s" % sop["meta"]["note"], ""]
    for s in sop["scripts"]:
        L += ["### %s · %s" % (s["id"], s["title"]), "", "**场景**：%s" % s["scene"], "",
              "**开场**：%s" % s["opening"], "", "**主体**", ""]
        L += ["- %s" % b for b in s["body"]]
        L += ["", "**收尾**：%s" % s["closing"], "", "**话术禁区**", ""]
        L += ["- ✗ %s" % a for a in s["avoid"]]
        L += [""]
    with open(os.path.join(DOCS, "scripts_3320.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L))
    print("followups=%d exceptions=%d scripts=%d" % (len(fr), len(er), len(sop["scripts"])))
    return 0
