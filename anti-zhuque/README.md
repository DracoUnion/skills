# anti-zhuque 反朱雀 AI 检测

把 Markdown 文本改写为**更难被朱雀 AI 检测系统标记**的版本。

本技能把「**确定性诊断**」与「**改写**」彻底分离：

- **诊断**由本地分析器（纯 Python，不依赖大模型）完成，输出 6 维指标、综合评分、命中词与是否达标。
- **改写**由 agent（你）依据 `SKILL.md` 的指引亲自完成。**代码里不做任何大模型调用。**

- skill 定义见 `SKILL.md`。
- 第三方依赖：仅 `pydantic`（装法见 `requirements.txt`）。

## 安装

```bash
pip install -r requirements.txt
```

## 分析器快速开始

```bash
# 单文件，人类可读摘要
python d:/src/skills/anti-zhuque/src/anti_zhuque_cli.py note.md

# 单文件，JSON 输出（供 agent 解析）
python d:/src/skills/anti-zhuque/src/anti_zhuque_cli.py note.md --json

# 目录，公众号模式
python d:/src/skills/anti-zhuque/src/anti_zhuque_cli.py ./inbox --json -m article

# 递归 + 小说模式
python d:/src/skills/anti-zhuque/src/anti_zhuque_cli.py ./novels --json -m novel -rc
```

退出码：`0` 全部达标；`1` 存在未达标文件。

> 完整的「分析 → 改写 → 复测」多轮循环由 agent 按 `SKILL.md` 执行，分析器只负责诊断。

## 工作原理

### 朱雀检测的 4 大维度

朱雀 AI 检测系统主要从以下角度判断文本是否 AI 生成：

| 维度 | 说明 | AI 的典型表现 |
|------|------|-------------|
| 突发性 (Burstiness) | 句子长度变化 | 句长均匀，标准差 < 1.5，连续 3 句差异 < 20% |
| 困惑度 (Perplexity) | 用词可预测性 | 词汇选择过于"正确"，缺乏随机性 |
| 结构指纹 | 段落组织方式 | "首先…其次…最后…" 等模板化结构 |
| 跨段一致性 | 全文风格统一度 | 各段风格过于均匀，缺乏自然波动 |

### 处理流程（agent 驱动）

```
md 文件（或目录）
   │
   ▼
列出待处理 .md（排除 _anti.md 与 -x 正则）
   │
   ▼  逐文件、最多 N 轮：
   ├── analyze()     分析器确定性诊断 6 维度（纯 Python，不用大模型）
   ├── 达标？(acceptable: true，即评分>=80 且 无高风险项)
   │     └── 是 → 输出当前文本到 {原名}_anti.md
   └── 否 → agent 按 SKILL.md 改写原则重写文本，进入下一轮
   ▼
{原名}_anti.md
```

**两个关键设计：**

1. **确定性分析与改写分离。** 诊断（`analyzer.analyze`）是纯 Python 的 6 项指标计算，
   可复现、不耗 token；改写由 agent 完成。这让"是否达标"的判断是确定的，循环边界清晰。

2. **多轮分析-改写循环。** 默认 1 轮；用户要求"多改几遍/直到达标"时取 3～5 轮，
   反复"改写 → 复测"，直到诊断达标或耗尽轮次，逐步把 AI 特征压下去。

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
**达标条件**：`score >= 80` 且无"高"风险项。

### 改写

改写由 agent 按场景模式（`-m`）执行，模板化要求见 `SKILL.md` 的「改写原则」与「场景模板」：

- **article（公众号）**：句长剧烈变化、有机断裂结构、口语化语气、注入"我"与不确定表达。
- **novel（小说）**：动作戏短句/描写戏长句、五感描写替代抽象判断、对话辨识度。
- **academic（学术）**：保留数据/引用/方法严谨性、学术"人味"、减少套话与模板过渡。

## 目录结构

```text
anti-zhuque/
├── SKILL.md                    # Claude Code skill 定义（含改写原则与多轮循环指引）
├── README.md
├── requirements.txt
├── src/
│   ├── anti_zhuque_cli.py      # 分析器 CLI 入口（只读分析，无大模型调用）
│   └── anti_zhuque_tool/
│       ├── __init__.py
│       ├── analyzer.py         # 确定性 6 维诊断 + 达标判定（纯 Python）
│       ├── models.py           # Pydantic 诊断模型
│       └── util.py             # 文件读写等工具函数
└── tests/
    └── test_smoke.py           # 离线冒烟测试（不依赖大模型）
```

## 副本来源

源自 `DracoUnion/BookerMarkdownTool` 的 `anti-zhuque` 子命令，
其分析逻辑又移植自 `DracoUnion/anti-zhuque`（腾讯朱雀 AI 检测反制工具）。
本技能已将原实现中的大模型调用从代码中剥离，改由 agent 执行。

## 免责声明

本工具用于文本风格改写与辅助创作。改写结果是否通过特定检测系统取决于检测器本身，
本工具不保证绕过任何 AI 检测系统。