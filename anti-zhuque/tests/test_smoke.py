# -*- coding: utf-8 -*-
"""anti-zhuque skill 离线冒烟测试：确定性分析 + 多轮循环，不依赖真实大模型。"""

import sys
from pathlib import Path

import pytest

# 技能的 src/ 加入 sys.path，与项目根路径无关（自包含）
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from anti_zhuque_tool.agent import AntiZhuqueAgent
from anti_zhuque_tool.orchestrator import AntiZhuqueOrchestrator
from argparse import Namespace


def _agent(tmp_path, fname):
    abs_fname = str(tmp_path / fname)
    args = Namespace(
        fname=abs_fname,
        model='test-model',
        mode='article',
        recur=False,
        excluding_re='',
        threads=1,
        round=1,
        debug=False,
        key=None, host=None,
        user_agent='x', no_stream=True,
        read_timeout=120, conn_timeout=60,
        repetition_regex='', no_think=False,
        retry=10,
        temp=1, top_p=None, frequency_penalty=None, presence_penalty=None,
        max_tokens=None, extra_body=None,
    )
    return AntiZhuqueAgent(args), args


def test_split_sentences_and_paragraphs():
    from anti_zhuque_tool.agent import split_sentences, split_paragraphs
    text = "第一句话很短。\n第二句稍微长一些一点点。！\n\n第三段的内容在这里。"
    assert len(split_sentences(text)) >= 3
    assert len(split_paragraphs(text)) == 3


def test_is_acceptable(tmp_path):
    from anti_zhuque_tool.models import DiagnosisReport, RiskItem
    agent, _ = _agent(tmp_path, "f.md")
    ok = DiagnosisReport(score=85, risks=[RiskItem(name="x", value=0, threshold=0, risk_level="低")])
    bad = DiagnosisReport(score=70, risks=[RiskItem(name="x", value=0, threshold=0, risk_level="中")])
    high = DiagnosisReport(score=90, risks=[RiskItem(name="x", value=0, threshold=0, risk_level="高")])
    assert agent.is_acceptable(ok) is True
    assert agent.is_acceptable(bad) is False
    assert agent.is_acceptable(high) is False


def test_multi_round_rewrites_until_acceptable(tmp_path, monkeypatch):
    from anti_zhuque_tool.models import DiagnosisReport, RiskItem
    src = tmp_path / "doc.md"
    src.write_text("AI味文本", encoding="utf8")
    agent, args = _agent(tmp_path, str(src))
    args.round = 3
    orch = AntiZhuqueOrchestrator(args)
    orch.agent = agent

    reports = [
        DiagnosisReport(score=40, risks=[RiskItem(name="a", value=0, threshold=0, risk_level="高")]),
        DiagnosisReport(score=60, risks=[RiskItem(name="a", value=0, threshold=0, risk_level="中")]),
        DiagnosisReport(score=90, risks=[RiskItem(name="a", value=0, threshold=0, risk_level="低")]),
    ]
    rewrite_calls = {"n": 0}

    def fake_analyze(text, mode=None):
        return reports[rewrite_calls["n"]]

    def fake_rewrite(text, mode=None):
        rewrite_calls["n"] += 1
        return f"改写第{rewrite_calls['n']}轮"

    monkeypatch.setattr(agent, "analyze", fake_analyze)
    monkeypatch.setattr(agent, "rewrite", fake_rewrite)

    orch.step_process_file(str(src))
    # 2 次改写：第1轮(score40)不达标->改写；第2轮(score60)不达标->改写；第3轮(score90)达标停止
    assert rewrite_calls["n"] == 2
    out = tmp_path / "doc_anti.md"
    assert out.read_text(encoding="utf8") == "改写第2轮"


def test_multi_round_hits_max_round(tmp_path, monkeypatch):
    from anti_zhuque_tool.models import DiagnosisReport, RiskItem
    src = tmp_path / "doc.md"
    src.write_text("AI味文本", encoding="utf8")
    agent, args = _agent(tmp_path, str(src))
    args.round = 2
    orch = AntiZhuqueOrchestrator(args)
    orch.agent = agent

    def fake_analyze(text, mode=None):
        return DiagnosisReport(score=30, risks=[RiskItem(name="a", value=0, threshold=0, risk_level="高")])

    def fake_rewrite(text, mode=None):
        fake_rewrite.n += 1
        return f"改写第{fake_rewrite.n}轮"
    fake_rewrite.n = 0

    monkeypatch.setattr(agent, "analyze", fake_analyze)
    monkeypatch.setattr(agent, "rewrite", fake_rewrite)

    orch.step_process_file(str(src))
    assert fake_rewrite.n == 2
    out = tmp_path / "doc_anti.md"
    assert out.read_text(encoding="utf8") == "改写第2轮"


def test_output_fname_naming(tmp_path):
    """输出文件命名应为 {原名}_anti.md。"""
    src = tmp_path / "foo.md"
    src.write_text("内容", encoding="utf8")
    args = Namespace(
        fname=str(tmp_path), model='m', mode='article',
        recur=False, excluding_re='', threads=1, round=1, debug=False,
        key=None, host=None,
        user_agent='x', no_stream=True,
        read_timeout=120, conn_timeout=60,
        repetition_regex='', no_think=False,
        retry=10,
        temp=1, top_p=None, frequency_penalty=None, presence_penalty=None,
        max_tokens=None, extra_body=None,
    )
    orch = AntiZhuqueOrchestrator(args)
    ext = "md"
    ofname = str(src)[:-(len(ext) + 1)] + '_anti.' + ext
    assert ofname.endswith("foo_anti.md")
    assert "foo_anti.md" == Path(ofname).name


def test_list_input_files_md_only(tmp_path):
    (tmp_path / "a.md").write_text("# a\n", encoding="utf8")
    (tmp_path / "b.md").write_text("# b\n", encoding="utf8")
    (tmp_path / "a_anti.md").write_text("x", encoding="utf8")
    (tmp_path / "note.txt").write_text("x", encoding="utf8")
    agent, args = _agent(tmp_path, str(tmp_path))
    orch = AntiZhuqueOrchestrator(args)
    orch.agent = agent
    fnames = orch._list_input_files()
    base = [Path(f).name for f in fnames]
    assert "a.md" in base
    assert "b.md" in base
    assert "a_anti.md" not in base
    assert "note.txt" not in base


def test_build_rewrite_prompt_fills_sections(tmp_path):
    from anti_zhuque_tool.models import DiagnosisReport, RiskItem
    text = "此外，首先，我们深入探讨赋能与助力的重要性，这至关重要。"
    agent, _ = _agent(tmp_path, "f.md")
    report = agent.analyze(text, 'article')
    prompt = agent.build_rewrite_prompt(text, report, 'article')
    assert '{ai_words_section}' not in prompt
    assert '{patterns_section}' not in prompt
    assert '{text}' not in prompt
    assert '此外' in prompt
