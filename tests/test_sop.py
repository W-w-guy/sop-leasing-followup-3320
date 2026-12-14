"""SOP 内容与产物的单元测试。"""
from __future__ import annotations
import csv
import json
import os
import re
import sys

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
sys.path.insert(0, ROOT)

from pkg.render import (EXC_FIELDS, FOLLOW_FIELDS, exc_rows, follow_rows,  # noqa: E402
                        load, render_html, render_md)


def _md():
    return open(os.path.join(ROOT, "docs", "sop_3320.md"), encoding="utf-8").read()


def _html():
    return open(os.path.join(ROOT, "docs", "sop_3320.html"), encoding="utf-8").read()


# ---------- AC1 跟进节奏 ----------
def test_ac1_three_days():
    assert [f["day"] for f in load()["followups"]] == [3, 7, 14]


@pytest.mark.parametrize("day", [3, 7, 14])
def test_ac1_each_day_in_all_products(day):
    assert "第 %d 天" % day in _md()
    assert "第 %d 天" % day in _html()
    rows = follow_rows(load())
    assert any(r["天数"] == "第 %d 天" % day for r in rows)


@pytest.mark.parametrize("idx,day", [(0, 3), (1, 7), (2, 14)])
def test_ac1_node_completeness(idx, day):
    f = load()["followups"][idx]
    assert f["day"] == day
    for k in ("name", "trigger", "channel", "owner", "record", "escalate"):
        assert str(f[k]).strip(), (day, k)
    assert len(f["actions"]) >= 3


def test_ac1_interval_is_not_uniform():
    """间隔 3→7→14 不是等距，这是节奏设计意图，写进断言防被改成等距。"""
    days = [f["day"] for f in load()["followups"]]
    gaps = [days[i + 1] - days[i] for i in range(len(days) - 1)]
    assert gaps == [4, 7]


# ---------- AC2 折扣审批 ----------
def test_ac2_discount_exception_requires_approval():
    e = [x for x in load()["exceptions"] if "折扣" in x["name"]][0]
    assert any("审批" in s for s in e["steps"])
    assert any("口头承诺" in s for s in e["forbidden"])


def test_ac2_no_leapfrog():
    assert "不得跳级" in _md()
    assert "不得跳级" in _html()


def test_ac2_four_levels():
    thr = load()["approval_thresholds"]
    assert len(thr) == 4
    assert [t["role"] for t in thr] == ["招商业务员", "招商主管", "运营总监", "总经理"]


def test_ac2_phrases_in_all_products():
    for txt in (_md(), _html()):
        assert "审批" in txt and "口头承诺" in txt
    row = [r for r in exc_rows(load()) if r["编号"] == "E1"][0]
    assert "审批" in row["处理步骤（逐条）"]
    assert "口头承诺" in row["禁止事项（逐条）"]


# ---------- AC3 撞单 ----------
def test_ac3_first_report_wins():
    e = [x for x in load()["exceptions"] if "撞单" in x["name"]][0]
    assert "首次报备" in e["trigger"] or any("首次报备" in s for s in e["steps"])


def test_ac3_timestamp_recorded():
    e = [x for x in load()["exceptions"] if "撞单" in x["name"]][0]
    assert "报备时间" in e["record"] or "时间戳" in e["record"]


def test_ac3_has_dispute_channel_and_forbidden():
    e = [x for x in load()["exceptions"] if "撞单" in x["name"]][0]
    assert any("裁定" in s for s in e["steps"])
    assert len(e["forbidden"]) >= 2


def test_ac3_first_report_in_all_products():
    assert "首次报备" in _md()
    assert "首次报备" in _html()
    row = [r for r in exc_rows(load()) if r["编号"] == "E2"][0]
    assert "首次报备" in row["处理步骤（逐条）"] or "首次报备" in row["触发条件"]


# ---------- 话术 ----------
def test_scripts_three():
    assert len(load()["scripts"]) == 3


@pytest.mark.parametrize("sid", ["S1", "S2", "S3"])
def test_script_fields(sid):
    s = [x for x in load()["scripts"] if x["id"] == sid][0]
    for k in ("scene", "opening", "closing"):
        assert str(s[k]).strip(), (sid, k)
    assert len(s["body"]) >= 2
    assert len(s["avoid"]) >= 2


def test_script_day_matches_followup():
    """话术挂的天数必须与引用它的跟进节点一致。"""
    sop = load()
    by_id = {s["id"]: s["day"] for s in sop["scripts"]}
    for f in sop["followups"]:
        assert by_id[f["script_id"]] == f["day"], (f["script_id"], f["day"])


# ---------- 公海与例外 ----------
def test_public_sea_three_conditions():
    ps = load()["public_sea"]
    assert len(ps["conditions"]) == 3
    assert "同时满足" in ps["logic"]


def test_four_exceptions():
    assert len(load()["exceptions"]) == 4


def test_exception_ids_unique():
    ids = [e["id"] for e in load()["exceptions"]]
    assert ids == ["E1", "E2", "E3", "E4"]


# ---------- 无具体金额 ----------
@pytest.mark.parametrize("pat", [r"¥\s*\d", r"￥\s*\d", r"\d+\s*元", r"\d+\s*万元"])
def test_no_amount(pat):
    for txt in (_md(), _html()):
        assert not re.findall(pat, txt), (pat, re.findall(pat, txt)[:3])


# ---------- 渲染幂等 ----------
def test_render_deterministic():
    sop = load()
    assert render_md(sop) == render_md(sop)
    assert render_html(sop) == render_html(sop)
