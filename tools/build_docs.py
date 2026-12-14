"""从 verify.py 的真实输出生成 ACCEPTANCE.md。"""
from __future__ import annotations
import os
import re
import subprocess
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)

AC_TEXT = {
    "AC1": "跟进节奏覆盖第 3、7、14 天",
    "AC2": "写明超出折扣权限必须走审批、不得口头承诺",
    "AC3": "撞单处理写明以首次报备为准",
}
AC_HOW = {
    "AC1": ("跟进节奏覆盖第 3、7、14 天——"
            "路径一读 data/sop.json 的 followups 数组取三个节点的 day 字段，断言恰为 [3,7,14]；"
            "路径二（不同源）读磁盘上的 docs/followup_cadence.csv，逐行核对「天数」列是否为"
            "第 3 天 / 第 7 天 / 第 14 天，再在 Markdown 与 HTML 两份产物里逐个查找这三个字符串。"
            "压边界与全称覆盖：三个节点逐个检查七项是否写全（节点名/触发时点/渠道/责任人/记录要求/"
            "转出条件/配套话术），且每个节点的关键动作不少于 3 条；三个天数在正文里各自出现至少一次，"
            "反向确认不是只写了第 3 天。"
            "反向对照：只断言「有第 3 天」抓不到漏掉 7 和 14，所以必须三个都查；"
            "另有一条断言专查间隔是 4 天与 7 天而非等距——把节奏改成 3/6/9 会立刻变红。"
            "反证：把第 14 天节点的 day 改成 15（变异 M01），三个天数那条必须变红。"),
    "AC2": ("写明超出折扣权限必须走审批、不得口头承诺——"
            "路径一取 id=E1 那条例外，检查 steps 里出现「审批」、forbidden 里出现「口头承诺」；"
            "路径二（不同源）转去查三份产物：Markdown、HTML、例外处理 CSV 都必须同时出现"
            "「审批」与「口头承诺」两个词，排除「只在 JSON 里写了但没渲染出去」的情况。"
            "压边界与全称覆盖：四级折扣档位逐个列出（业务员 5% / 主管 10% / 总监 15% / 总经理一事一批），"
            "并逐个核对角色名顺序；另断言「不得跳级」出现在正文里。"
            "反向对照：只写「必须走审批」而没写「不得口头承诺」，本条会红——这两个是不同层面的要求，"
            "前者约束流程、后者约束嘴上说什么；反过来只写「不得口头承诺」而不给审批路径，"
            "业务员就没有可执行的动作，所以两条都要。"
            "反证：把 E1 的 forbidden 里「口头承诺」删掉（变异 M02），本条必须变红。"),
    "AC3": ("撞单处理写明以首次报备为准——"
            "路径一取 id=E2 那条例外，检查 trigger 或 steps 里出现「首次报备」；"
            "路径二（不同源）在三份产物里逐个查找该词，并核对 record 字段是否写明以报备时间戳为判据。"
            "压边界与全称覆盖：E2 的五个步骤逐条检查，其中必须至少两步提到「裁定」；"
            "禁止事项不得少于 2 条（逐个列出），防止「先报备者赢」被用成抢单工具。"
            "反向对照：只写「先报备者获得跟进权」而不给争议裁定通道，遇到能证明已实质接触的后报备者"
            "就无法处置——所以本条同时断言裁定步骤存在。"
            "反证：把 E2 的 trigger 里「以首次报备为准」删掉（变异 M03），本条必须变红。"),
}
AC_CMD = {
    "AC1": "python tools/verify.py   （看 [AC1] 行；或 cat docs/followup_cadence.csv）",
    "AC2": "python tools/verify.py   （看 [AC2] 行；或 grep -n 口头承诺 docs/sop_3320.md）",
    "AC3": "python tools/verify.py   （看 [AC3] 行；或 grep -n 首次报备 docs/sop_3320.md）",
}


def run_verify():
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "verify.py")],
                       cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="ignore", timeout=900)
    return r.returncode, (r.stdout or "")


def main():
    rc, out = run_verify()
    lines = [l for l in out.splitlines()
             if l.startswith("[PASS]") or l.startswith("[FAIL]")]
    by = {}
    for l in lines:
        m = re.match(r"\[(PASS|FAIL)\] \[(AC\d+|范围)\]", l)
        if m:
            by.setdefault(m.group(2), []).append(l)
    parts = ["# 验收说明（ACCEPTANCE）", "",
             "本文件由 `tools/build_docs.py` 从 `tools/verify.py` 的真实输出生成，",
             "下面每条「实际输出原文」都是那次运行的逐字输出，没有手工改写。", "",
             "复跑：`python tools/gen.py && python tools/verify.py`", "",
             "【验收证据（四元组）】", ""]
    for ac in ("AC1", "AC2", "AC3"):
        parts.append("%s 原文：%s" % (ac, AC_TEXT[ac]))
        parts.append("判定方式：%s" % AC_HOW[ac])
        parts.append("复核命令：%s" % AC_CMD[ac])
        parts.append("实际输出原文：")
        for l in by.get(ac, []):
            parts.append(l)
        parts.append("")
    parts.append("## 范围类证据（非 AC，属交付物完整性）")
    parts.append("")
    parts.append("复核命令：python tools/verify.py   （看 [范围] 行）")
    parts.append("实际输出原文：")
    for l in by.get("范围", []):
        parts.append(l)
    parts.append("")
    parts.append("## 附录：产物同源说明")
    parts.append("")
    parts.append("两份 CSV、两份 Markdown 与一份 HTML 全部由 `pkg/render.py` 从 `data/sop.json` 渲染，")
    parts.append("改一处五处同步，不会出现「表格改了文档没改」。复跑：`python tools/gen.py`。")
    parts.append("")
    with open(os.path.join(ROOT, "ACCEPTANCE.md"), "w", encoding="utf-8",
              newline="\n") as f:
        f.write("\n".join(parts))
    rc2, out2 = run_verify()
    fails = [l for l in out2.splitlines() if l.startswith("[FAIL]")]
    summ = [l for l in out2.splitlines() if l.startswith("SUMMARY")]
    print("first_rc=%d evidence_lines=%d" % (rc, len(lines)))
    print("final_rc=%d %s" % (rc2, summ[0] if summ else ""))
    for l in fails:
        print(l)
    return 0 if rc2 == 0 else rc2


if __name__ == "__main__":
    sys.exit(main())
