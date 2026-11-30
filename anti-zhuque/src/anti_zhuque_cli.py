#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""anti-zhuque 独立 CLI：对 md 文件做反朱雀 AI 检测处理（降 AI 率改写）。

自包含：只 import 本技能 src/ 下的 ``anti_zhuque_tool`` 副本与第三方 pip 库，
不依赖 BookerMarkdownTool 包，也不依赖当前工作目录。

用法（任意 cwd）：

    python <本文件绝对路径> <md文件|目录> [选项]

示例：

    python anti_zhuque_cli.py note.md                 # 单文件，公众号模式
    python anti_zhuque_cli.py ./inbox -r 3            # 目录，最多改写 3 轮
    python anti_zhuque_cli.py note.md -m novel        # 小说模式
    python anti_zhuque_cli.py ./inbox -rc             # 递归处理子目录

API 配置通过参数或环境变量提供：OPENAI_API_KEY、OPENAI_BASE_URL、OPENAI_CHAT_MODEL。
"""

import argparse
import os
import sys
from pathlib import Path

_SRC_DIR = Path(__file__).resolve().parent
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from anti_zhuque_tool.orchestrator import anti_zhuque_handle  # noqa: E402


def _utf8_stdio() -> None:
    """Windows 控制台默认非 UTF-8，日志输出中文时容易乱码。"""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def build_parser() -> argparse.ArgumentParser:
    openai_key = os.environ.get('OPENAI_API_KEY')
    openai_url = os.environ.get('OPENAI_BASE_URL')
    openai_model = os.environ.get('OPENAI_CHAT_MODEL', 'gpt-3.5-turbo')

    p = argparse.ArgumentParser(
        prog="anti-zhuque",
        description="反朱雀 AI 检测：对 md 文件做降 AI 率改写，保存为 {原名}_anti.md",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    # ── anti-zhuque 参数 ─────────────────────────────────
    p.add_argument("fname", help="md 文件名或其目录")
    p.add_argument("-t", "--threads", type=int, default=4, help="并发处理文件的线程数")
    p.add_argument(
        "-m", "--mode",
        choices=["article", "novel", "academic"],
        default="article",
        help="场景模式 (默认: article 公众号)",
    )
    p.add_argument(
        "-r", "--round", type=int, default=1,
        help="最大改写轮次：每轮先分析，达标则停止；不达标则改写并进入下一轮 (默认 1)",
    )
    p.add_argument("-rc", "--recur", action='store_true', help="目录是否递归")
    p.add_argument("-x", "--excluding-re", default='', help="排除文件的正则")

    # ── 全局 LLM 参数（与 BookerMarkdownTool 全局选项对齐）──
    # 注意：-m 已用于 --mode、-r 已用于 --round，故这里长选项 --model/--retry 不带短选项
    p.add_argument("--model", default=openai_model, help="模型名称")
    p.add_argument("-k", "--key", default=openai_key, help="OpenAI API Key")
    p.add_argument("--retry", type=int, default=1_000_000, help="重试次数")
    p.add_argument("-tm", "--temp", type=float, default=1, help="温度")
    p.add_argument("-tp", "--top-p", type=float, help="top-p")
    p.add_argument("-fp", "--frequency-penalty", type=float, help="频率惩罚")
    p.add_argument("-pp", "--presence-penalty", type=float, help="存在惩罚")
    p.add_argument("-mt", "--max-tokens", type=int, default=None, help="最大 token 数")
    p.add_argument("-H", "--host", default=openai_url, help="API 地址（如 https://host/v1）")
    p.add_argument(
        "-ua", "--user-agent", default='claude-cli/2.1.41 (external, cli)',
        help="HTTP User-Agent 请求头",
    )
    p.add_argument("-ST", "--no-stream", action='store_true', help="关闭流式输出模式")
    p.add_argument("-eb", "--extra-body", help="额外请求体（JSON 字符串）")
    p.add_argument("-ct", "--conn-timeout", type=int, default=60, help="连接超时秒数")
    p.add_argument("-rt", "--read-timeout", type=int, default=120, help="读取超时秒数")
    p.add_argument("-rr", "--repetition-regex", default='', help="重复检测正则")
    p.add_argument("-TN", "--no-think", action='store_true', help="关闭思考模式")
    p.add_argument("-D", "--debug", action='store_true', help="调试模式")
    return p


def main(argv=None) -> None:
    _utf8_stdio()
    args = build_parser().parse_args(argv)
    anti_zhuque_handle(args)


if __name__ == "__main__":
    main()