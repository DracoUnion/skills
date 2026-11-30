#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""anti-zhuque 分析 CLI：对 md 文件做确定性的 AI 特征诊断（纯本地，不调用大模型）。

本工具只做「分析」：输出 6 维诊断、综合评分、命中的 AI 高频词/过渡词/结构模式，
以及是否达标（无高风险项且评分 >= 80）。是否改写、如何改写由 agent 依据 SKILL.md
的指引完成，本工具不参与任何大模型调用。

用法（任意 cwd，自包含）：

    python <本文件绝对路径> <md文件|目录> [选项]

示例：

    python anti_zhuque_cli.py note.md                # 分析单文件（人类可读）
    python anti_zhuque_cli.py note.md --json         # 分析单文件（JSON，供 agent 解析）
    python anti_zhuque_cli.py ./inbox --json -rc     # 递归分析目录，输出 JSON 数组

退出码：0 全部达标；1 存在未达标文件（便于脚本/agent 判断）。
"""

import argparse
import json
import sys
from pathlib import Path

_SRC_DIR = Path(__file__).resolve().parent
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from anti_zhuque_tool.analyzer import analyze, is_acceptable  # noqa: E402
from anti_zhuque_tool.util import extname, read_text  # noqa: E402


SUPPORTED_EXTS = ('md',)
OUTPUT_MARK = '_anti.md'


def _utf8_stdio() -> None:
    """Windows 控制台默认非 UTF-8，输出中文时容易乱码。"""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="anti-zhuque",
        description="反朱雀 AI 检测·分析器：对 md 文件做确定性 AI 特征诊断，不调用大模型。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("fname", help="md 文件名或其目录")
    p.add_argument(
        "-m", "--mode",
        choices=["article", "novel", "academic"],
        default="article",
        help="场景模式 (默认: article 公众号)，影响 AI 高频词词库",
    )
    p.add_argument("--json", action="store_true", help="以 JSON 输出（供 agent 解析）")
    p.add_argument("-rc", "--recur", action="store_true", help="目录是否递归")
    p.add_argument("-x", "--excluding-re", default='', help="排除文件的正则")
    return p


def _list_input_files(fname: str, recur: bool, excluding_re: str = '') -> list:
    """列出待分析的 md 文件（排除 _anti.md 与 -x 正则）。"""
    import os
    import re
    if Path(fname).is_file():
        fnames = [fname]
    elif Path(fname).is_dir():
        if recur:
            fnames = [
                str(Path(rt) / f)
                for rt, _, fs in os.walk(fname)
                for f in fs
            ]
        else:
            fnames = [str(Path(fname) / f) for f in os.listdir(fname)]
    else:
        fnames = []
    fnames = [
        f for f in fnames
        if extname(f).lower() in SUPPORTED_EXTS and not f.endswith(OUTPUT_MARK)
    ]
    if excluding_re:
        fnames = [f for f in fnames if not re.search(excluding_re, f)]
    return fnames


def _report_to_dict(fname: str, mode: str, report) -> dict:
    d = report.to_dict()
    d["file"] = fname
    d["mode"] = mode
    d["acceptable"] = is_acceptable(report)
    return d


def _print_human(d: dict) -> None:
    flag = "达标" if d["acceptable"] else "未达标"
    print(f"[{flag}] {d['file']}  评分 {d['score']}/100，{d['overall_risk']}")
    for r in d["risks"]:
        if r["risk_level"] != "低":
            print(f"    - {r['name']}（{r['risk_level']}）：{r['detail']}")


def main(argv=None) -> int:
    _utf8_stdio()
    args = build_parser().parse_args(argv)

    fnames = _list_input_files(args.fname, args.recur, args.excluding_re)
    if not fnames:
        if args.json:
            print("[]")
        else:
            print("未找到可分析的 md 文件", file=sys.stderr)
        return 0

    results = []
    for f in fnames:
        text = read_text(f)
        if text is None or not text.strip():
            continue
        report = analyze(text, args.mode)
        results.append(_report_to_dict(f, args.mode, report))

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for d in results:
            _print_human(d)

    return 0 if all(d["acceptable"] for d in results) else 1


if __name__ == "__main__":
    sys.exit(main())