# 文风蒸馏参考合同

## 1. 公开作者研究档案（`cwf-public-style-profile/v2`）

- `schema_version: cwf-public-style-profile/v2`
- `mode`: `public_author_research` 或 `personal`
- `id`、`version`、`scope`
- `sources`：来源、作品家族、开发/留出范围和取得方式
- `rules`：指令、功能、范围、证据、边界和误用
- `expression_guides`：至少一份匹配体裁的完整表达说明，覆盖有证据的整篇推进、叙述关系或语言选择
- `author_confirmation`：公开作者不得伪造为本人确认

## 2. 本人建档出口合同（`cwf-personal-style-profile/v2`）

- `status`：`proposed`（未确认草案，`confirmed_by_user: false`、`confirmation_ref: null`）或 `confirmed`（本人逐条确认，`confirmed_by_user: true`、非空 `confirmation_ref`）
- `source_checks` 与 `source_guard`：记录语料与档案边界检查结果（`passed: true`、`issues: []`、`utility_claim: false`）及与 `source_rules` 一致的规则计数
- `language_dna`（6 维显式结构，样本不支持时写 `status: "insufficient_evidence"` + `gap_reason` + `next_evidence_needed`，严禁编造）：
  1. `composition`（切入、推进链条、转折回扣、收尾）
  2. `narrator`（视角与切换、读者距离、立场与情绪、语气轴 `tone_axes`、相邻特征区分 `adjacent_distinctions`）
  3. `rhetoric`（修辞手段名称、机制与误用边界）
  4. `lexicon_and_allusion`（语域分层、搭配规则、跨体裁尺度）
  5. `syntax_and_rhythm`（句式节奏与 `quantitative_observations`，强制 `scope: "development_only"` 且 `usage_policy: "observation_only"`，禁止作为仿写配额）
  6. `boundaries_and_taboos`（仅收 `counterevidence` 或 `user_preference` 支撑的真实边界，禁止编造禁词）
- `transfer_policy`：
  - `anti_ai_contamination`：`eligible_authorship` 仅允许 `human_original` / `human_heavy_edit`，且 `holdout_isolated: true`
  - 区分 `common`、`source_genre_specific`、`target_track_adaptation` 三层与显式 `negative_transfer_redlines`
  - `operation_rule_bindings` ∪ `excluded_source_rules` 必须精确覆盖全部 `source_rules`
- `expression`：包含 `composition`、`narrator`、`language` 全部三层 `sections`，每层显式绑定非空 `operation_ids` 与功能匹配的 `example_ids`；每条 `synthetic_examples` 须同时包含 `普通` / `适量` / `过量` 三档对照

## 3. 个人文风库索引合同（`cwf-personal-style-library/v1`）

- 顶层：`schema_version: "cwf-personal-style-library/v1"`、`library_id`、`updated_at`（`YYYY-MM-DD`）、`default_policy: "explicit_selection_or_none"`、`entries[]`
- 单条目 13 项必填：`profile_id`、`display_name`、`version`、`mode`、`status`、`applicable_genres`、`target_templates_compatibility`（`compatible`/`incompatible`/`notes`）、`profile_path`、`expression_path`、`content_sha256`、`summary`、`transfer_redlines`（`confirmed` 时非空）、`limitations`；可选 `expression_sha256`、`preview_path`、`updated_at`
- 安全边界：私有语料与个人文风库仅存放在用户授权目录；索引路径强制相对路径且禁止符号链接逃逸

## 证据边界

作品节选、转载和同一作品的不同页面不能自动计为独立样本。统计仅用于定位与只读基线观测，不能代替表达功能解释或设为配额。示范必须是原创合成句或明确标记的合法短例，不把作者的专属比喻、人物经历和长段原文搬进公共 Skill。
