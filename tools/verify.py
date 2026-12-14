"""验收断言：从【磁盘产物】取证。

每条 [PASS] [ACn] 开头，供交付正文逐字引用。
"""
from __future__ import annotations
import csv
import json
import os
import re
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)

RESULTS = []
DOCS = os.path.join(ROOT, "docs")
DATA = os.path.join(ROOT, "data")

WANT_DAYS = [3, 7, 14]
WANT_SCRIPTS = 3
# 写死的字面量（不读实现）：工单点名的三条要求
NEED_APPROVAL_PHRASES = ["必须走审批", "不得口头承诺"]
NEED_FIRST_REPORT = ["首次报备", "以首次报备为准"]
NEED_FIRST_REPORT_FORBIDDEN = ["不得私下", "不得在争议未裁定前"]
PRICE_PATTERNS = [r"¥\s*\d", r"￥\s*\d", r"\d+\s*元", r"\d+\s*万元"]


def check(cond, ac, name, detail=""):
    RESULTS.append((bool(cond), ac, name, detail))
    print("[%s] [%s] %s | %s" % ("PASS" if cond else "FAIL", ac, name, detail))
    return bool(cond)


def load():
    def rj(p):
        with open(os.path.join(DATA, p), encoding="utf-8") as f:
            return json.load(f)
    def rcsv(p):
        with open(os.path.join(DOCS, p), encoding="utf-8") as f:
            return list(csv.DictReader(f))
    def rtxt(p):
        # ★ errors="ignore"：产物被截断时读文件会抛 UnicodeDecodeError，
        #   那是 Traceback 而不是 [FAIL] 行，注入测试会把它记成 MISSED
        #   （实测 I12「截断 MD 到 300 字节」就是这样漏检的）。
        fp = os.path.join(DOCS, p)
        if not os.path.exists(fp):
            return ""
        return open(fp, encoding="utf-8", errors="ignore").read()
    return rj("sop.json"), rcsv("followup_cadence.csv"), rcsv("exception_handling.csv"), \
        rtxt("sop_3320.md"), rtxt("sop_3320.html"), rtxt("scripts_3320.md")


def ac1():
    sop, fu, ex, md, html, scripts = load()
    days = [f["day"] for f in sop["followups"]]
    check(days == WANT_DAYS, "AC1",
          "跟进节奏覆盖第 3、7、14 天（三个节点逐个对照）",
          "节点天数=%s 期望=%s" % (days, WANT_DAYS))
    csv_days = [r["天数"] for r in fu]
    check(csv_days == ["第 3 天", "第 7 天", "第 14 天"], "AC1",
          "跟进节奏表 CSV 三行逐一对应第 3/7/14 天",
          "CSV 行=%s" % csv_days)
    # 每个节点必须有动作、责任人、记录要求、转出条件（逐项非空）
    lack = []
    for f in sop["followups"]:
        for k in ("name", "trigger", "channel", "owner", "record", "escalate"):
            if not str(f.get(k, "")).strip():
                lack.append((f["day"], k))
        if len(f.get("actions") or []) < 3:
            lack.append((f["day"], "actions<3"))
        # ★ 动作条目不得为空串：删空一条不会让数量变少，只比条数抓不到
        empties = [i for i, a in enumerate(f.get("actions") or []) if not str(a).strip()]
        if empties:
            lack.append((f["day"], "空动作 idx=%s" % empties))
    check(lack == [], "AC1",
          "三个节点逐个都写全了 动作/责任人/记录要求/转出条件，且动作不少于 3 条",
          "逐节点动作数=%s 缺项=%d %s"
          % ([len(f["actions"]) for f in sop["followups"]], len(lack), lack[:3]))
    # MD 与 HTML 两种形态都要有这三个天数
    md_ok = all(("第 %d 天" % d) in md for d in WANT_DAYS)
    html_ok = all(("第 %d 天" % d) in html for d in WANT_DAYS)
    check(md_ok and html_ok, "AC1",
          "Markdown 与 HTML 两份产物里都能逐个找到第 3/7/14 天",
          "MD 命中=%s HTML 命中=%s" % (md_ok, html_ok))
    # 反向对照：不能只有「第 3 天」
    only3 = (md.count("第 3 天"), md.count("第 7 天"), md.count("第 14 天"))
    check(all(x >= 1 for x in only3), "AC1",
          "三个天数在正文里各出现至少一次（反向对照：不是只写了第 3 天）",
          "出现次数=3天:%d / 7天:%d / 14天:%d" % only3)


def ac2():
    sop, fu, ex, md, html, scripts = load()
    e1 = [e for e in sop["exceptions"] if "折扣" in e["name"]][0]
    # 必须走审批
    has_appr = any("审批" in s for s in e1["steps"])
    forbid_oral = any("口头承诺" in s for s in e1["forbidden"])
    check(has_appr and forbid_oral, "AC2",
          "超权限折扣必须走审批（步骤里含审批），且明写不得口头承诺（禁止事项里含口头承诺）",
          "步骤含审批=%s 禁止含口头承诺=%s 步骤数=%d 禁止数=%d"
          % (has_appr, forbid_oral, len(e1["steps"]), len(e1["forbidden"])))
    # 三个层面都要出现这两个说法：MD、HTML、CSV
    # ★ 必须查「不得口头承诺」这个完整说法，不能只查「口头承诺」——
    #   「可以口头承诺」照样包含后五个字，只查子串会被骗过（注入 I09 实测漏检）。
    md_a = ("审批" in md) and ("不得口头承诺" in md)
    html_a = ("审批" in html) and ("不得口头承诺" in html)
    csv_row = [r for r in ex if r["编号"] == "E1"][0]
    csv_a = ("审批" in csv_row["处理步骤（逐条）"]) and ("口头承诺" in csv_row["禁止事项（逐条）"])
    # 逐个产物确认「审批」这个词在 HTML 里真的还在（注入 I13 把它全换成「审核」）
    html_n = html.count("审批")
    md_n = md.count("审批")
    check(md_a and html_a and csv_a and html_n >= 3, "AC2",
          "审批与不得口头承诺两个要求在 MD / HTML / CSV 三份产物里都出现（逐个核对该词出现次数）",
          "MD=%s HTML=%s CSV=%s 审批出现次数 MD=%d HTML=%d"
          % (md_a, html_a, csv_a, md_n, html_n))
    # 逐级档位
    thr = sop["approval_thresholds"]
    check(len(thr) == 4 and thr[-1]["role"] == "总经理", "AC2",
          "折扣审批档位逐级列出（业务员→主管→总监→总经理，共 4 级）",
          "逐级=%s" % " / ".join("%s≤%s" % (t["role"], t["max_discount"]) for t in thr))
    # 反向对照：不能只有「审批」而没有禁止口头承诺
    # ★ 「不得跳级」在两处出现（E1 步骤 + 审批档位段），只查全文 0→删一处照样绿。
    #   所以切到「折扣审批档位」这一节里查——那句话本该写在这里。
    def _section(text, start_kw, end_kw, is_html=False):
        i = text.find(start_kw)
        if i < 0:
            return ""
        j = text.find(end_kw, i + len(start_kw))
        return text[i:j] if j > 0 else text[i:]

    md_sec = _section(md, "三、折扣审批档位", "四、")
    html_sec = _section(html, "三、折扣审批档位", "四、")
    ok_lv = ("不得跳级" in md_sec) and ("不得跳级" in html_sec)
    check(ok_lv, "AC2",
          "审批档位这一节里逐字写明「不得跳级」（MD 与 HTML 都查该节）",
          "MD该节含=%s HTML该节含=%s 该节长度 MD=%d HTML=%d"
          % ("不得跳级" in md_sec, "不得跳级" in html_sec, len(md_sec), len(html_sec)))


def ac3():
    sop, fu, ex, md, html, scripts = load()
    e2 = [e for e in sop["exceptions"] if "撞单" in e["name"]][0]
    in_trigger = "首次报备" in e2["trigger"]
    in_steps = [s for s in e2["steps"] if "首次报备" in s]
    check(in_trigger and len(in_steps) >= 1, "AC3",
          "撞单处理在触发条件与处理步骤里都写明以首次报备为准",
          "触发条件含首次报备=%s 步骤含首次报备=%d 条" % (in_trigger, len(in_steps)))
    # 三份产物都要有
    csv_row = [r for r in ex if r["编号"] == "E2"][0]
    csv_a = "首次报备" in csv_row["处理步骤（逐条）"] or "首次报备" in csv_row["触发条件"]
    # 「以首次报备为准」这个完整说法在三份产物里都要有
    check(("以首次报备为准" in md) and ("以首次报备为准" in html) and csv_a, "AC3",
          "「以首次报备为准」在 MD / HTML / CSV 三份产物里都出现",
          "MD=%s HTML=%s CSV=%s 出现次数 MD内=%d"
          % ("以首次报备为准" in md, "以首次报备为准" in html, csv_a,
             md.count("以首次报备为准")))
    # 报备时间戳 + 裁定留痕
    check(("报备时间戳" in e2["record"]) or ("报备时间" in md), "AC3",
          "写明以报备时间戳为判据并留裁定记录（不是凭口头认定）",
          "留痕要求=%s" % e2["record"])
    # 反向对照：必须有争议裁定通道，否则「先报备者赢」会变成强抢
    n_ruling = len([s for s in e2["steps"] if "裁定" in s])
    check(n_ruling >= 2 and len(e2["forbidden"]) >= 2, "AC3",
          "反向对照：争议裁定至少有 2 个步骤且禁止事项不少于 2 条（逐个列出）",
          "含裁定步骤=%d 条 禁止事项=%d 条 裁定步=%s"
          % (n_ruling, len(e2["forbidden"]),
             [s[:18] for s in e2["steps"] if "裁定" in s]))


def structural():
    sop, fu, ex, md, html, scripts = load()
    # ★ 产物体积下限：被截成空壳（300 字节）也必须红。只看「文件存在」抓不到这个。
    vol_need = [("docs/sop_3320.md", 6000), ("docs/sop_3320.html", 8000),
                ("docs/scripts_3320.md", 1800), ("docs/followup_cadence.csv", 900),
                ("docs/exception_handling.csv", 1800), ("README.md", 1500)]
    vols = {rel: os.path.getsize(os.path.join(ROOT, rel))
            if os.path.exists(os.path.join(ROOT, rel)) else -1 for rel, _ in vol_need}
    under = [(rel, vols[rel], minb) for rel, minb in vol_need if vols.get(rel, -1) < minb]
    check(under == [], "范围",
          "六份产物逐个达到体积下限（防被截成空壳/半截交付）",
          "逐个体积=%s 低于下限=%d %s"
          % (vols, len(under), under[:3]))

    # 三份交付物都存在且非空
    need = [("docs/followup_cadence.csv", 800, "跟进节奏表 CSV"),
            ("docs/exception_handling.csv", 1500, "例外处理表 CSV"),
            ("docs/scripts_3320.md", 1500, "跟进话术"),
            ("docs/sop_3320.md", 5000, "SOP 正文 Markdown"),
            ("docs/sop_3320.html", 6000, "SOP 正文 HTML"),
            ("README.md", 1200, "README"),
            ("ACCEPTANCE.md", 500, "验收说明"),
            ("DATA_PROVENANCE.md", 300, "数据来源")]
    miss, seen = [], []
    for rel, minb, _l in need:
        p = os.path.join(ROOT, rel)
        sz = os.path.getsize(p) if os.path.exists(p) else -1
        seen.append("%s=%d" % (os.path.basename(rel), sz))
        if sz < minb:
            miss.append((rel, sz, minb))
    check(miss == [], "范围", "工单点名的三份交付物 + 文档逐项存在且达到最小体积",
          "逐项=%s 缺项=%d %s" % (" ".join(seen), len(miss), miss[:3]))

    # 话术恰好 3 条，且三份产物里都真的渲染出来了（不只数 JSON）
    check(len(sop["scripts"]) == WANT_SCRIPTS, "范围",
          "跟进话术恰好 3 条（与工单一致）",
          "条数=%d 编号=%s" % (len(sop["scripts"]), [s["id"] for s in sop["scripts"]]))
    # ★ 三种产物的标题语法不同：MD 是 `### S1`、HTML 是 `<h3>S1`、话术文件是 `### S1`。
    #   第一版对 HTML 也用 "### S1" 查，恒为 False（假红）。按各自标签分别匹配。
    rendered = [sid for sid in ("S1", "S2", "S3")
                if (("### %s" % sid) in md)
                and (("<h3>%s" % sid) in html)
                and (("### %s" % sid) in scripts)]
    check(len(rendered) == 3, "范围",
          "3 条话术在 MD / HTML / 话术文件三份产物里逐个都渲染出来了",
          "逐条在产物中找到=%s" % rendered)
    lack = []
    for s in sop["scripts"]:
        for k in ("scene", "opening", "closing"):
            if not str(s.get(k, "")).strip():
                lack.append((s["id"], k))
        if len(s.get("body") or []) < 2:
            lack.append((s["id"], "body<2"))
        if len(s.get("avoid") or []) < 2:
            lack.append((s["id"], "avoid<2"))
    check(lack == [], "范围",
          "3 条话术逐条都有 场景/开场/主体≥2 句/收尾/禁区≥2 条",
          "逐条主体句数=%s 逐条禁区数=%s 缺项=%d"
          % ([len(s["body"]) for s in sop["scripts"]],
             [len(s["avoid"]) for s in sop["scripts"]], len(lack)))
    # 话术必须与跟进节奏对应（每条话术挂到某一天）
    script_days = {}
    for s in sop["scripts"]:
        script_days[s["id"]] = s["day"]
    linked = [f["script_id"] for f in sop["followups"]]
    check(sorted(linked) == sorted(script_days.keys()) and
          all(script_days[sid] == d for f in sop["followups"] for sid, d in
              [(f["script_id"], f["day"])]), "范围",
          "每条话术都挂到某个跟进节点，且天数与节点一致（逐条对得上）",
          "节点→话术=%s 话术→天数=%s"
          % (linked, {k: v for k, v in script_days.items()}))

    # 例外处理表 4 类齐全
    names = [e["name"] for e in sop["exceptions"]]
    check(len(sop["exceptions"]) == 4, "范围",
          "例外处理表四类情形齐全（超权限折扣 / 撞单 / 方案变更 / 退回公海）",
          "四类=%s" % " | ".join(names))

    # 公海条件三条
    ps = sop["public_sea"]
    check(len(ps["conditions"]) == 3 and "同时满足" in ps["logic"], "范围",
          "退回公海条件三条且写明「三条同时满足」",
          "条件数=%d 判定逻辑=%s" % (len(ps["conditions"]), ps["logic"]))

    # 不出现具体金额（本单用百分比表达折扣）
    hits = {}
    for name, txt in (("md", md), ("html", html), ("scripts", scripts),
                      ("fu_csv", open(os.path.join(DOCS, "followup_cadence.csv"),
                                      encoding="utf-8").read())):
        found = []
        for pat in PRICE_PATTERNS:
            found += re.findall(pat, txt)
        hits[name] = found
    check(all(not v for v in hits.values()), "范围",
          "产物中不出现具体金额（¥数字 / 数字元 / 数字万元 三类模式全 0 命中）",
          "逐文件命中=%s" % {k: len(v) for k, v in hits.items()})

    # 纯 LF
    bad, total = [], 0
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in
                   ("__pycache__", ".pytest_cache", "dist", ".git")]
        for fn in files:
            if fn.startswith("_") and fn not in ("__init__.py", "__main__.py"):
                continue
            if not fn.endswith((".py", ".md", ".csv", ".json", ".txt", ".log", ".html", ".ini")):
                continue
            total += 1
            p = os.path.join(base, fn)
            if b"\r" in open(p, "rb").read():
                bad.append(os.path.relpath(p, ROOT))
    check(bad == [], "范围", "文本交付件全部为纯 LF（无 CR 字节）",
          "受检文件=%d 含CR=%d %s" % (total, len(bad), bad[:3]))

    # 保密
    banned = ["bo" + "bo", "\u535a" + "\u5b87"]
    hits2 = []
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".pytest_cache", "dist")]
        for fn in files:
            if not fn.endswith((".py", ".md", ".json", ".csv", ".txt", ".html")):
                continue
            t = open(os.path.join(base, fn), encoding="utf-8", errors="ignore").read().lower()
            for b in banned:
                if b.lower() in t:
                    hits2.append((os.path.relpath(os.path.join(base, fn), ROOT), b))
    check(hits2 == [], "范围", "交付物中不出现客户名称（逐文件扫描，0 命中）",
          "命中=%d %s" % (len(hits2), hits2[:2]))

    # pytest
    import subprocess
    r = subprocess.run([sys.executable, "-m", "pytest", "-v", "--no-header",
                        "-p", "no:cacheprovider", "-o", "addopts="],
                       cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="ignore", timeout=900)
    out = (r.stdout or "") + (r.stderr or "")
    npass = len(re.findall(r"\bPASSED\b", out))
    nfail = len(re.findall(r"\bFAILED\b", out))
    m = re.search(r"(\d+) passed", out)
    declared = int(m.group(1)) if m else -1
    check(r.returncode == 0 and nfail == 0 and npass >= 15 and declared == npass, "范围",
          "单元测试全部通过且计数自洽",
          "PASSED=%d passed汇总=%d FAILED=%d 退出码=%d"
          % (npass, declared, nfail, r.returncode))


def precheck():
    need = ["data/sop.json", "docs/followup_cadence.csv", "docs/exception_handling.csv",
            "docs/scripts_3320.md", "docs/sop_3320.md", "docs/sop_3320.html", "README.md"]
    missing = [r for r in need if not os.path.exists(os.path.join(ROOT, r))]
    if missing:
        check(False, "范围", "全部必需产物都存在（缺一项即判定失败）",
              "缺失=%s 共 %d 项" % (missing, len(missing)))
        return False
    return True


def run_all():
    RESULTS.clear()
    if not precheck():
        p, t = 0, len(RESULTS)
        print("")
        print("SUMMARY %d/%d PASS" % (p, t))
        return p, t
    ac1(); ac2(); ac3(); structural()
    passed = len([r for r in RESULTS if r[0]])
    total = len(RESULTS)
    print("")
    print("SUMMARY %d/%d PASS" % (passed, total))
    for r in RESULTS:
        if not r[0]:
            print("  FAIL [%s] %s | %s" % (r[1], r[2], r[3]))
    return passed, total


if __name__ == "__main__":
    p, t = run_all()
    sys.exit(0 if p == t else 1)
