# マージ用例（自動適用なし）

- Claude: `~/.claude/settings.json`（または既存 `CLAUDE_CONFIG_DIR`）。Opus 5.5を確認して `model`、claude.aiコネクタを既定OFFにする `env.ENABLE_CLAUDEAI_MCP_SERVERS`、同期プラグインを既定OFFにする `enabledPlugins`、自動メモリーを既定OFFにする `autoMemoryEnabled: false`、同期Skill・同期プラグインを止める `syncClaudeAiSkills` / `syncClaudeAiPlugins` をマージ（既存の `env`・hooksは残す。手順と一時的な呼び出しは `docs/05-TOOLS-AND-MODELS.md`）。最新版ではユーザー設定のトップレベル `effortLevel` がOpus 5.5等には効かないため `/effort medium` か `claude --model claude-opus-5-5 --effort medium` を使用。project/local/managed設定の扱いは公式資料参照。
- Codex: `~/.codex/config.toml`（または既存CODEX_HOME）。TOML先頭の既存キーを編集し、重複キーを作らない。自動メモリーOFFの `[features] memories` と `[memories]` は既存のテーブルへマージする。新規スレッドで選択状態確認。既存プロファイル・provider・hooks・組織管理を維持。
- Antigravity: `~/.gemini/config/mcp_config.json` の `mcpServers` にInboxだけを追加。公式 `agy models` と `/config` を使う。必要な場合のみ `agy --sandbox`。既存の強い制約を弱めない。
- `mise-agent-clis.toml.example` は以前のv5で確認したnpm CLIのバージョンを参考として示すだけ。自動ロードされない。現在の公式バイナリを優先し、意図して移行する場合に管理者がバージョン/依存・ビルドスクリプトを確認する。
- Global指示は `../global/instructions.md` を人間が既存ファイルへマージ。絶対パスを指定する。Claude `~/.claude/CLAUDE.md`、Codex `~/.codex/AGENTS.md`、Antigravity `~/.gemini/config/AGENTS.md`（既存のglobal ruleと重複させない）。
