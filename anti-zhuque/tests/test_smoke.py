# -*- coding: utf-8 -*-
"""anti-zhuque skill 离线冒烟测试：确定性分析 + CLI，不依赖真实大模型。"""

import sys
import json
from pathlib import Path

# 技能的 src/ 加入 sys.path，与项目根路径无关（自包含）
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from anti_zhuque_tool.analyzer import analyze, is_acceptable
from anti_zhuque_tool.models import DiagnosisReport, RiskItem


def test_split_sentences_and_paragraphs():
    from anti_zhuque_tool.analyzer import split_sentences, split_paragraphs
    text = "第一句话很短。\n第二句稍微长一些一点点。！\n\n第三段的内容在这里。"
    assert len(split_sentences(text)) >= 3
    assert len(split_paragraphs(text)) == 3


def test_is_acceptable():
    ok = DiagnosisReport(score=85, risks=[RiskItem(name="x", value=0, threshold=0, risk_level="低")])
    bad = DiagnosisReport(score=70, risks=[RiskItem(name="x", value=0, threshold=0, risk_level="中")])
    high = DiagnosisReport(score=90, risks=[RiskItem(name="x", value=0, threshold=0, risk_level="高")])
    assert is_acceptable(ok) is True
    assert is_acceptable(bad) is False
    assert is_acceptable(high) is False


def test_analyze_returns_six_risks():
    text = "此外，首先，我们深入探讨赋能与助力的重要性，这至关重要。其次，这不仅仅是A而是B。"
    report = analyze(text, 'article')
    assert len(report.risks) == 6
    assert report.score <= 100
    # 命中词应被收集
    assert "此外" in report.hit_transition_words
    assert len(report.hit_ai_buzzwords) >= 1


def test_analyze_ai_flavored_text_not_acceptable():
    text = (
        "首先，技术至关重要。其次，它不断演变，具有深远影响。最后，我们深入探讨其底层逻辑。\n\n"
        "此外，这不仅仅是工具，而是生态。另外，它赋能百业，助力增长，奠定基础。\n\n"
        "总之，技术彰显价值，具有重要意义，是核心地位的关键角色。"
    )
    report = analyze(text, 'article')
    assert report.score < 80
    assert is_acceptable(report) is False


def test_analyze_is_deterministic():
    text = "此外，首先，深入探讨赋能，这至关重要。这不仅仅是A而是B。"
    r1 = analyze(text, 'article')
    r2 = analyze(text, 'article')
    assert r1.score == r2.score
    assert r1.hit_ai_buzzwords == r2.hit_ai_buzzwords
    assert r1.hit_transition_words == r2.hit_transition_words


def test_cli_json_single_file(tmp_path, capsys):
    from anti_zhuque_cli import main
    src = tmp_path / "doc.md"
    src.write_text("此外，首先，深入探讨赋能，这至关重要。", encoding="utf8")
    rc = main([str(src), "--json"])
    out = capsys.readouterr().out
    data = json.loads(out)
    assert isinstance(data, list) and len(data) == 1
    assert data[0]["file"].endswith("doc.md")
    assert "acceptable" in data[0]
    assert len(data[0]["risks"]) == 6
    assert rc in (0, 1)


def test_cli_skips_anti_output(tmp_path, capsys):
    from anti_zhuque_cli import main, _list_input_files
    (tmp_path / "a.md").write_text("# a\n", encoding="utf8")
    (tmp_path / "a_anti.md").write_text("x", encoding="utf8")
    (tmp_path / "note.txt").write_text("x", encoding="utf8")
    fnames = _list_input_files(str(tmp_path), recur=False)
    base = [Path(f).name for f in fnames]
    assert "a.md" in base
    assert "a_anti.md" not in base
    assert "note.txt" not in base

    rc = main([str(tmp_path), "--json"])
    data = json.loads(capsys.readouterr().out)
    assert all(d["file"].endswith(".md") and not d["file"].endswith("_anti.md") for d in data)


def test_cli_exit_code(tmp_path, capsys, monkeypatch):
    import anti_zhuque_cli
    from anti_zhuque_tool.models import DiagnosisReport, RiskItem

    bad = tmp_path / "bad.md"
    bad.write_text("首先，技术至关重要。其次，不断演变。最后，深入探讨。", encoding="utf8")

    # 未达标 -> 退出码 1（真实分析）
    assert anti_zhuque_cli.main([str(bad), "--json"]) == 1

    # 达标 -> 退出码 0（用可控的分析结果验证退出码契约）
    good_report = DiagnosisReport(
        score=90, risks=[RiskItem(name="x", value=0, threshold=0, risk_level="低")]
    )
    monkeypatch.setattr(anti_zhuque_cli, "analyze", lambda text, mode: good_report)
    assert anti_zhuque_cli.main([str(bad), "--json"]) == 0


def test_cli_excluding_regex(tmp_path):
    from anti_zhuque_cli import _list_input_files
    (tmp_path / "keep.md").write_text("a", encoding="utf8")
    (tmp_path / "skip_me.md").write_text("b", encoding="utf8")
    fnames = _list_input_files(str(tmp_path), recur=False, excluding_re="skip")
    base = [Path(f).name for f in fnames]
    assert "keep.md" in base
    assert "skip_me.md" not in base