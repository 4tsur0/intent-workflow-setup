# MCPの最小構成

標準は全ロール0。追加が必要な場合は管理対象と目的を固定し、作業者・レビュアーのホームではなく **調査専用** のプロファイルで既製CLIを使う。

```sh
# 人間が確認・起動。既存プロフィール／プロジェクトに適用しない。
export CODEX_HOME="$HOME/.local/state/intent-workflow-v5/manual-docs-codex"
export CLAUDE_CONFIG_DIR="$HOME/.local/state/intent-workflow-v5/manual-docs-claude"
mkdir -p -m 700 "$CODEX_HOME" "$CLAUDE_CONFIG_DIR"
codex mcp add openai-docs --url https://developers.openai.com/mcp
claude mcp add --scope user --transport http openai-docs https://developers.openai.com/mcp
codex mcp list --json
claude mcp list
```

一括配布する場合は、空の設定用ディレクトリに固定台帳からJSONとTOMLを生成できます。対応するCLIの設定に人間が明示的に読み込ませます。上書きしません。標準roleには読み込ませません。

```sh
python3 scripts/tool_catalog.py mcp --enable openai-docs
python3 scripts/tool_catalog.py mcp --enable openai-docs --project /path/to/config-export --apply
python3 scripts/tool_catalog.py mcp-status --enable openai-docs --project /path/to/config-export
```

生成した `mcp.claude.json` は専用の `claude --strict-mcp-config --mcp-config /path/to/config-export/mcp.claude.json` で使えます。Codexは専用 `CODEX_HOME` の `config.toml` へ、未登録のブロックだけ目視でマージします（上の公式CLIコマンドでも可）。上のMCP監視コマンドは配布ファイルを検査するだけで、実際に読み込んだサーバーは各CLIで確認してください。

公式MCPを登録する例。Claude の `mcp list` は到達性確認を行うことがあるので、ネットワークを使わない棚卸しには使わない。通常のroleは別プロフィールで設定を読み込まない。HTTP応答だけでツール実行・認証成功とは判定しない。追加候補は明示的なレビューを経て台帳へ。バッチ化する場合も任意コマンドや `npx latest` を実行させず、承認されたサーバーとロック済みパッケージに限定する。

- ローカル監視: CLIとスキルのバージョン・差分・MCP台帳、設定ファイルの予期せぬ変更。
- 到達性監視: 必要になった登録だけ、認証済み実行とは分け、送信先・頻度・通知先を明示してセットアップする。このZIPには自動登録や外部通知は含まない。
- 公式: [Codex MCP](https://developers.openai.com/codex/mcp) / [Claude Code MCP](https://code.claude.com/docs/en/mcp) / [OpenAI Docs MCP](https://developers.openai.com/resources/docs-mcp)
