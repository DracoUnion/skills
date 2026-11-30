# anti-zhuque 反朱雀 AI 检测

把 Markdown 文本改写为**更难被朱雀 AI 检测系统标记**的版本。
本技能由 `BookerMarkdownTool` 的 `anti-zhuque` 子命令转写为**自包含** skill：
所有用到的类/函数都以源码副本方式 vendored 到 `src/anti_zhuque_tool/` 下，
**运行时不 import 任何 BookerMarkdownTool 包代码，也不依赖当前工作目录**，可放在任意位置直接运行。

- skill 定义见 `SKILL.md`。
- 第三方依赖：`openai`、`pydantic`（装法见 `requirements.txt`）。

## 安装

```bash
pip install -r requirements.txt
```

## 快速开始

```bash
# 单文件（公众号模式，默认 1 轮）
python d:/src/skills/anti-zhuque/src/anti_zhuque_cli.py note.md

# 目录，最多改写 3 轮
python d:/src/skills/anti-zhuque/src/anti_zhuque_cli.py ./inbox -r 3

# 小说模式 + 递归子目录
python d:/src/skills/anti-zhuque/src/anti_zhuque_cli.py ./novels -m novel -rc
```

API 配置通过参数或环境变量提供：`OPENAI_API_KEY`、`OPENAI_BASE_URL`、`OPENAI_CHAT_MODEL`。

输出与源文件同目录，命名为 `{原名}_anti.md`（例 `note.md` → `note_anti.md`）。
已存在的输出文件会被跳过，支持断点续跑。

## 工作原理

### 朱雀检测的 4 大维度

朱雀 AI 检测系统主要从以下角度判断文本是否 AI 生成：

| 维度 | 说明 | AI 的典型表现 |
|------|------|-------------|
| 突发性 (Burstiness) | 句子长度变化 | 句长均匀，标准差 < 1.5，连续 3 句差异 < 20% |
| 困惑度 (Perplexity) | 用词可预测性 | 词汇选择过于"正确"，缺乏随机性 |
| 结构指纹 | 段落组织方式 | "首先…其次…最后…" 等模板化结构 |
| 跨段一致性 | 全文风格统一度 | 各段风格过于均匀，缺乏自然波动 |

### 本工具的处理流程

```
md 文件（或目录）
   │
   ▼
_list_input_files()            列出 .md，排除 _anti.md 与 -x 正则
   │
   ▼ (按 -t 线程并发，逐文件)
step_process_file()
   │
   ├─ for i in range(--round):   ← 多轮循环
   │    ├── analyze()            确定性诊断 6 维度（纯 Python，不用大模型）
   │    ├── 达标？(评分>=80 且 无高风险项)
   │    │     └── 是 → break，输出当前文本
   │    └── 否 → rewrite()        构建针对性提示词 + 大模型改写，进入下一轮
   │
   ▼
写入 {原名}_anti.md
```

**两个关键设计：**

1. **确定性分析与大模型分离。** 诊断（`agent.analyze`）是纯 Python 的 6 项指标计算，
   可复现、不耗 token；只有改写才调大模型。这让"是否达标"的判断是确定的，
   循环边界清晰。

2. **多轮分析-改写循环。** 默认 `--round 1`：分析一次，有问题就改写一次输出。
   把 `-r` 调大（如 3）则反复"改写 → 复测"，直到诊断达标或耗尽轮次，
   逐步把 AI 特征压下去。

### 6 个诊断维度

| 维度 | 高风险阈值 |
|------|-----------|
| 突发性 (Burstiness) | 句长变异系数 < 0.2 |
| 过渡词密度 | 每千字命中 > 5 |
| AI 高频词密度 | 每千字命中 > 4 |
| AI 结构模式 | 命中 > 3 处 |
| 句式重复率 | > 0.3 |
| 跨段一致性 | > 0.85 |

综合评分 = `100 - 高风险项数×20 - 中风险项数×10`（满分 100，越高越像人写的）。

### 改写提示词

按场景模式（`-m`）选模板（`pmt.py`），把诊断命中的 **AI 高频词**、**过渡词**、
**AI 结构模式** 与 **原文** 填入占位符，指导大模型针对性降 AI 率：

- **article（公众号）**：句长剧烈变化、有机断裂结构、口语化语气、注入"我"与不确定表达。
- **novel（小说）**：动作戏短句/描写戏长句、五感描写替代抽象判断、对话辨识度。
- **academic（学术）**：保留数据/引用/方法严谨性、学术"人味"、减少套话与模板过渡。

改写结果用 `[content]...[/content]` 包裹，由 `ext_cont_block` 提取；
并以 `md5(原文, 模式, 评分)` 为 key 缓存到 `asset/` 目录，命中缓存不重复调模型。

## 目录结构

```text
anti-zhuque/
├── SKILL.md                    # Claude Code skill 定义
├── README.md
├── requirements.txt
├── src/
│   ├── anti_zhuque_cli.py      # 独立 CLI 入口
│   └── anti_zhuque_tool/
│       ├── __init__.py
│       ├── orchestrator.py     # 编排器 + 多轮循环 + 子命令注册
│       ├── agent.py            # 确定性分析 + 大模型改写 + 达标判定
│       ├── pmt.py              # 三场景改写提示词模板
│       ├── models.py           # Pydantic 诊断模型
│       ├── llm.py              # 精简版 OpenAI 对话客户端
│       └── util.py             # 精简版工具函数
└── tests/
    └── test_smoke.py           # 离线冒烟测试
```

## 副本来源

源自 `DracoUnion/BookerMarkdownTool` 的 `anti-zhuque` 子命令，
其分析逻辑又移植自 `DracoUnion/anti-zhuque`（腾讯朱雀 AI 检测反制工具）。

## 免责声明

本工具用于文本风格改写与辅助创作。改写结果是否通过特定检测系统取决于检测器本身，
本工具不保证绕过任何 AI 检测系统。