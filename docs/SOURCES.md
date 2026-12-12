# 公式資料・根拠

2026-12-09に公開資料を確認。リンク先の動作・版・課金条件は変わり得る。これは読んだ仕様と設計の出典であり、実機成功を示さない。

| 資料 | 確認・設計への反映 |
|---|---|
| [Unhobbling agent harnesses](https://claude.dev/blog/unhobbling-agent-harnesses/)（2026-12-08） | 冗長な再確認、固定手順、強制委譲、資源信号の歪みを減らす。安全境界、完了基準、実験は維持 |
| [Claude Code legal and compliance](https://code.claude.com/docs/en/legal-and-compliance) | 本人の公式CLIログインと第三者による認証仲介を区別 |
| [Claude model configuration](https://code.claude.com/docs/en/model-config) | Fable usage credits、非対話時の課金、ユーザーeffort設定の注意 |
| [Claude settings](https://code.claude.com/docs/en/settings) | 設定の優先順位とmanaged制約 |
| [Codex authentication](https://developers.openai.com/codex/auth/) | ChatGPTログインとAPIキー課金の区別 |
| [Codex config reference](https://developers.openai.com/codex/config-reference/) | 実効model/effortと設定 |
| [Codex plugin for Claude Code](https://github.com/openai/codex-plugin-cc) | 公式委譲、review、rescue、status等 |
| [Antigravity FAQ](https://antigravity.google/docs/faq/) | 公式runtimeのACP/CLI利用と生の推論proxy禁止 |
| [Antigravity ACP](https://antigravity.google/docs/cli/acp/) | agy acp公式接続・認証の再利用 |
| [Antigravity plans](https://www.antigravity.google/docs/plans/) | AI Credit Overages Never、利用枠 |
| [Antigravity setup](https://antigravity.google/docs/getting-started/?tab=cli) | 公式インストーラー、信頼設定 |
| [Antigravity rules](https://antigravity.google/docs/rules-workflows/) | AGENTS.md/GEMINI.mdのglobal・workspace |
| [Orca orchestration](https://orca.dev/docs/cli/orchestration) | 実験的Run/Task/Worker、model/effort、旧CLI制約 |
| [Orca settings](https://orca.dev/docs/settings) | Manual/Auto/Yolo設定、起動バイナリ |
| [Orca Antigravity](https://orca.dev/docs/agents/antigravity) | agyの実行ホストと検出 |
| [Orca Bots](https://orca.dev/docs/bots) / [security](https://orca.dev/docs/bots/security) | automation、look around、memory upkeep、権限 |
| [Paseo Antigravity](https://paseo.sh/docs/supported-providers/antigravity) | ACP、セッション、モデル、SSH/daemon認証差 |
| [Paseo Schedules](https://paseo.sh/docs/schedules) / [CLI](https://paseo.sh/docs/schedules-cli) | ScheduleとHeartbeatの区別 |
| [AionUi ACP](https://github.com/iOfficeAI/AionUi/wiki/acp-setup) / [README](https://github.com/iOfficeAI/AionUi) | 外部CLIとbuilt-in差、Teamのshared workspace |
| [Omnigent](https://github.com/omnigent-ai/omnigent) / [Scheduled Tasks](https://omnigent.ai/docs/build/scheduled-tasks) | native優先、schedule時の権限 |
| [Plannotator repo](https://github.com/backnotprop/plannotator) | installer、注釈、レビュー（Inboxはv1.4で廃止） |
| [Plannotator Claude](https://plannotator.ai/inbox/agents/claude-code/) / [Codex](https://plannotator.ai/inbox/agents/codex/) / [Antigravity](https://plannotator.ai/inbox/agents/antigravity/) | 各接続手順・再開・Windows/one-shot制約 |
| [LLM Wiki plugin](https://github.com/praneybehl/llm-wiki-plugin) | global/project、local runtime、graph、learn/evolveと費用注意 |
| [LLM Wiki comparison](https://github.com/ivankuznetsov/llm-wiki) | 比較候補。統合未検証 |
| [Skills CLI commands](https://github.com/vercel-labs/skills/blob/main/docs/commands.md) / [agents](https://github.com/vercel-labs/skills/blob/main/docs/agents.md) / [releases](https://github.com/vercel-labs/skills/releases) | 固定commit、更新、削除、restore、3社対応、1.9.1の修正 |
| [mise lock](https://mise.jdx.dev/dev-tools/mise-lock.html) / [npm backend](https://mise.jdx.dev/dev-tools/backends/npm) | 実lockfile、lifecycle scripts、既存アプリ依存の維持 |
| [Superpowers](https://github.com/obra/superpowers) | Brainstorming試験候補 |
| [Matt Pocock skills](https://github.com/mattpocock/skills) / [Grill with Docs](https://github.com/mattpocock/skills/blob/main/docs/engineering/grill-with-docs.md) / [Prototype](https://github.com/mattpocock/skills/blob/main/docs/engineering/prototype.md) | 調査・質問・意思決定・試作品。依存Skillと書込範囲 |
| [OMC](https://github.com/Yeachan-Heo/oh-my-claudecode) | Deep Interview試験候補、ランタイム依存に注意 |
| [Cold Read](https://github.com/FBisca/agent-skills) | 独立読解候補 |
| [Ponytail](https://github.com/DietrichGebert/ponytail) | 簡素化Skill、hookを含む導入は別試験 |
| [RTK](https://github.com/rtk-ai/rtk) / [installation](https://github.com/rtk-ai/rtk/blob/develop/docs/guide/getting-started/installation.md) | ログ圧縮。1.3.0のglobal hookを登録済み（条件付き採用、評価継続） |
| [Headroom proxy](https://github.com/headroomlabs-ai/headroom/blob/main/docs/content/docs/proxy.mdx) | proxy再利用、認証・加工の実機確認が必要 |

以前のV5パッチは参考として設計境界を維持した（固定roles、digest、review/cold/buildレーンを簡素化）。この配布物では既存repoを書き換えていない。各候補の最新releaseそのものの取得・実行、全モデルの直接ベンチマーク、課金検証は行っていない。`scripts/releases.py` に初期allowlistを入れたがネットワーク実行は未実施。
