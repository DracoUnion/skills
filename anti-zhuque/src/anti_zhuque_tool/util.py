# -*- coding: utf-8 -*-
"""anti-zhuque 精简工具函数：仅保留文件读写与扩展名判断（纯本地，无大模型相关）。"""

import os
import re
from os import path


def extname(fname: str) -> str:
    m = re.search(r'\.(\w+)$', fname)
    return m.group(1) if m else ''


def read_text(fname: str) -> str:
    """以 UTF-8 读取 fname 的文本内容；文件不存在返回 None。"""
    if not path.isfile(fname):
        return None
    text = open(fname, encoding='utf8').read()
    chs = set(text)
    if len(chs) == 1 and '\x00' in chs:
        text = ""
    return text


def write_text(fname: str, text: str, append: bool = False) -> None:
    """将 text 以 UTF-8 写入 fname（自动创建父目录）。"""
    parent = path.dirname(fname)
    if parent:
        os.makedirs(parent, exist_ok=True)
    open(fname, 'a' if append else 'w', encoding='utf8').write(text)