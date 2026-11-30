# -*- coding: utf-8 -*-
"""anti-zhuque 精简工具函数（自包含副本，移植自 BookerMarkdownTool/util.py 的子集）。"""

import os
import re
import json
import hashlib
from os import path
from pydantic import BaseModel, parse_obj_as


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
    os.makedirs(path.dirname(fname), exist_ok=True)
    open(fname, 'a' if append else 'w', encoding='utf8').write(text)


def render_prompt(prompt: str, **kw) -> str:
    """把提示词中的 {占位符} 替换为 kw 中的值。"""
    return re.sub(r"{(\w+)}", lambda g: kw.get(g.group(1), g.group(0)), prompt)


def ext_cont_block(s: str) -> str:
    """提取 [content]...[/content] 之间的内容。"""
    return re.search(r'\[content\]([\s\S]+)\[/content\]', s).group(1)


def md5(text: str) -> str:
    return hashlib.md5(text.encode('utf8')).hexdigest()


def json_dump_model(obj) -> str:
    """将对象（含 pydantic 模型/列表）序列化为 JSON 字符串。"""
    if isinstance(obj, BaseModel):
        obj = obj.model_dump()
    elif isinstance(obj, list):
        obj = [it.model_dump() if isinstance(it, BaseModel) else it for it in obj]
    return json.dumps(obj, ensure_ascii=False)


def gen_objs_md5(*args) -> str:
    args = [o if isinstance(o, str) else json_dump_model(o) for o in args]
    return '_'.join(md5(o) for o in args)


def json_load_model(text: str, model):
    """将 JSON 文本解析为指定 pydantic 模型；失败返回 None。"""
    try:
        return parse_obj_as(model, json.loads(text))
    except Exception:
        return None