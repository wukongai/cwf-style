---
name: cwf-style-distillation
display_name: 文风蒸馏
display_name_zh: 文风蒸馏
display_name_en: CWF Style Distillation
description: Use when you need to study a specified author's or person's writing materials and create, review, or version a reusable writing-style profile.
description_zh: 当用户需要研究指定作者或个人的写作材料，提取、复核或版本化可复用的文风档案时使用。
description_en: Use when studying a specified author or person's writing materials to create, review, or version a reusable writing-style profile.
author: wukongai
version: 0.2.0
---

# 文风蒸馏

这个 Skill 只负责生产可复用的文风档案。它把作品中的材料取舍、整篇推进、叙述关系、6 维语言 DNA、跨体裁分层边界与反例误用整理成固定版本，再交给共用文风库或个人文风库；它不负责改写一篇现成文章，也不以完成一篇文章作为建档条件。

## 适用入口

使用它处理：

- 从明确指定的公开作者作品中研究一种体裁写法；
- 从本人材料中提炼经确认的长期表达档案（支持防 AI 污染筛查、6 维语言 DNA 与跨体裁底色/专属分层）；
- 复核已有档案、补充证据、形成新版本；
- 把完整档案登记到公共 `library/` 或私有个人文风库索引，供文章改写或原创写作读取。

不要因为用户说“按某作者改一下文章”就启动蒸馏；那是 `cwf-article-rewrite` 的任务。没有足够来源时保留缺口（显式写 `insufficient_evidence`），不按作者名字或套话补写规则。

## 固定流程

1. 明确对象、体裁、时期、用途、授权和观察范围。
2. 整理来源并按作品家族去重，划开发、留出和排除材料；本人建档先筛查 `authorship` 纯度，只收 `human_original` 与 `human_heavy_edit`，排除 `ai_generated` / `ai_light_edit`、引文与模板页尾。
3. 先读整篇，再按 6 维结构化语言 DNA 拆解：整篇推进（`composition`）、叙述视角与语气轴及相邻区分（`narrator`）、修辞 DNA（`rhetoric`）、词汇与典故 DNA（`lexicon_and_allusion`）、句式节奏与仅作观测的定量基线（`syntax_and_rhythm`，强制 `observation_only`）、真实边界与禁忌（`boundaries_and_taboos`，仅收有反例或本人确认依据）；缺证据维度显式记 `insufficient_evidence`。
4. 区分跨体裁三层（`common` 本人底色、`source_genre_specific` 源体裁专属、`target_track_adaptation` 目标赛道适配）与负迁移红线，并综合成三层完整表达（`composition` / `narrator` / `language`），每层显式绑定 `operation_ids` 与分功能三档原创对照示范（`【普通】/【适量】/【过量】`）。
5. 独立复核档案范围与证据强度；公开作者保持研究者身份，本人档案区分 `proposed` 草案与 `confirmed` 确认态。
6. 冻结版本、生成文风卡和合成短示范，再登记到共用文风库或私有个人文风库索引。

## 输出

交付完整档案、来源与观察范围、6 维语言 DNA 与缺口声明、跨体裁分层与负迁移红线、分功能三档原创示范、研究/确认状态及版本指纹。私有原文与个人文风库留在授权位置；公共仓库只放可公开的档案与脱敏预览。

## 确定性检查

从仓库根目录运行：

~~~bash
PYTHONPATH=. python3 -B -m shared.cli distill validate --request path/to/request.json
PYTHONPATH=. python3 -B -m shared.cli distill validate-personal --profile examples/personal-profile-synthetic.json
PYTHONPATH=. python3 -B -m shared.cli library validate-personal --index examples/personal-style-library-index-synthetic.json
~~~

请求必须使用 `cwf-style-distillation-request/v1`，至少包含两个独立作品家族，不得出现文章改写的 `rewrite_mode`。本人建档出口与个人文风库索引分别使用 `cwf-personal-style-profile/v2` 与 `cwf-personal-style-library/v1`（可加 `--library-root <目录>` 核验磁盘哈希与路径防逃逸）。工具只核字段与边界，不证明来源真实或档案效果。

## 交接给文风库

文风库接收固定的档案版本、体裁、规则、完整表达、分功能三档示范、模板兼容性、负迁移红线、限制、来源/确认状态和可调用状态。文风库只解析和导出，不为缺失档案补写内容。长期风格反馈形成新蒸馏任务，不从一次改稿自动写回永久档案。
