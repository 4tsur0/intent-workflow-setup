---
title: Claude Code・Codex相互呼び出しと最小起動の検証（2026-12-12）
status: observed
checked_at: 2026-12-12
source: このマシンでの実行結果（下記）。生ログはGit外の作業用ディレクトリにあり、追跡しない
applies_to: Claude Code 2.1.345 / Codex CLI 0.177.1 / codex-plugin-cc v1.0.6 (db52e28) / SSH Term stagent 0.33.0 / Orca 1.4.308 / macOS arm64
---
# Claude Code・Codex相互呼び出しと最小起動の検証

この環境repoで管理する1台のmacOSでの観測。一般化した知見は[Claude Code・Codexの連携、最小起動、worktreeでの受け渡し](../harness/claude-codex-collaboration.md)にまとめた。

## 1. Claude→Codexが230秒止まった原因（観測）

- 症状: Codexから起動した `claude -p --tools Bash` が230秒でタイムアウトした。Orca端末からの同じ操作は、`permission_denials=1` で3.5秒で終わった。
- 根拠: stagentのイベントログ。22:30:39に `approval_requested`（harness=claude、Bash: `child.py native ...`）がCodexのstagentセッション宛てに出て、22:34:35に `cancelled` になった。Orca側の `claude` にはstagentのセッションIDが無かった。
- 原因: `~/.claude/settings.json` のPermissionRequestフックが `stagent hook claude`（timeout 604800）だった。子の `claude -p` が親の `STAGENT_SESSION_ID` を引き継いだため、承認依頼がSSH Termアプリへ送られて、人の応答を待ち続けた。stagentの故障ではない。

## 2. stagentの連携解除（実施）

- 公式手順: `stagent integrate -apply -remove claude,codex,shell-wrapper,statusline,terminal`（`stagent uninstall -level stop|unhook|purge` もある）。実行前に `-plan -json` で確認し、`.zshrc` の差分がstagentの追記部分だけであることを確かめた。対象の設定は `~/.claude/backups/pre-stagent-uninstall-20261212/` に退避した。
- 確認: `.zshrc`、`~/.claude/settings.json`、`~/.claude.json`、`~/.codex/config.toml`、`~/.codex/hooks.json` に `ssh-term` は0件。`claude mcp list` は空。rtk、Orca、herdrのフックは残り、`config.toml` は正しく読み込める。
- 残作業: `stagent uninstall -level purge`（デーモン、PTY holder、`~/.ssh-term` の削除）。当時このセッション自体がstagentのholder配下で動いていたため、セッションを閉じた後に人が実行する。

## 3. 解除後の双方向テスト（観測）

| 経路 | コマンドの要点 | 結果 |
|---|---|---|
| Claude→Codex | `codex exec --ephemeral --sandbox read-only -m gpt-6.2-sol -c model_reasoning_effort="low"` | `CDX-118\|3`、rc=0 |
| →Claude | `claude -p --model claude-sonnet-5-5 --effort low --tools ''` | `CLA-226\|7`、rc=0、拒否0件 |
| 入れ子の `claude -p` がBashを要求 | 同上、`--tools Bash` | 3秒で拒否（BLOCKED）、rc=0。止まらない |
| 独立レビュー（新しく起動） | `codex exec --ephemeral`、文脈なし | `NONE\|FAIL`。過去の文脈を持たない |

「→Claude」は、Codexが実行するのと同じコマンドをシェルから直接実行したもので、Codexのセッションの中からではない。認証はClaudeが `authMethod: claude.ai`、Codexが `Logged in using ChatGPT`。`-p` のJSONにある `total_cost_usd` は定価による見積もり（`costBasis: list`）で、請求額ではない。

## 4. codex-plugin-cc（観測）

- レビュー: Apache-2.0、実行時の依存パッケージなし。`approvalPolicy: never`、レビューは `read-only`、`--write` を付けたときだけ `workspace-write`。Stopフックのreview gateは初期OFF。
- 導入: `claude plugin marketplace add 'https://github.com/openai/codex-plugin-cc.git#db52e28…'`、`claude plugin install codex@openai-codex --scope user`。キャッシュの中身はレビューしたソースと一致した。
- 動作: `setup` は `ready: true`（ChatGPTログイン）。`review --wait` は合成リポジトリの `n+1→n-1` をP1として25秒で検出した。`task --fresh --model gpt-6.2-sol --effort low` は `RSC-905|4` と答え、Codexのセッション記録に `model: gpt-6.2-sol`、`effort: low` が残った。
- 限界: 本体スクリプト `codex-companion.mjs` を直接動かして確認した。対話セッションで `/codex:*` を打つ操作そのものは未確認。

## 5. 新しいセッションの最小起動（観測）

`claude -p --output-format stream-json --verbose` のinitで測った。

| | Skill | プラグイン | MCP | 起動時の入力トークン |
|---|---|---|---|---|
| 変更前 | 22（`anthropic-skills:*` 13個、codex 6個など） | 6 | 0 | 約16.2k |
| 変更後 | 2（`design`、`doctor`） | 4（agents-md、privacy、verbs、orca-agent-view） | 0 | 約12.5k |

設定: `syncClaudeAiSkills:false`、`syncClaudeAiPlugins:false`、`codex@openai-codex:false`、`cc-plugin-plugin-authoring@builtin:false`（既存の `ENABLE_CLAUDEAI_MCP_SERVERS=false`、`autoMemoryEnabled:false` に追加）。`--settings '{"enabledPlugins":{"codex@openai-codex":true}}'` を付けたときだけ、`codex:*` のSkill 6個とサブエージェント `codex:codex-rescue` が出ることを確認した。

## 6. Claudeから見たCodexへの委譲経路の比較（観測）

同じ課題（`main` のdocs・wiki・configを全部読み、矛盾・重複・古い参照を15行以内で報告。書き込み無し）を、`gpt-6.3-astra` Mediumで3経路に渡した。

| 経路 | 結果 | 時間 | Claudeが受け取った量 |
|---|---|---|---|
| Orcaのworker（`worker-start --agent codex --model gpt-6.3-astra --effort medium --spec-file`） | 成功、14件 | 約96秒（非同期。`worker_done` で通知） | 約0.8KBの要約 |
| `codex exec --ephemeral --sandbox read-only -o` | 成功、14件（Orcaと大部分が同じ指摘） | 79秒（同期）、Codex側で41,898トークン | 約2.1KB |
| codex-plugin-cc `task --fresh`（本体スクリプトを直接） | 失敗、0件 | 17秒 | 約0.9KB |

- プラグインが失敗した原因: 読むだけのサンドボックスで、git（rtk経由）の一時キャッシュへの書き込みがmacOSに拒否され、Codexが拒否時に止まる方針どおり停止した。`codex exec` は同じサンドボックスでgitを呼ばずに完了した。
- 判断: 既定はOrcaのworker、短い照会は `codex exec`、プラグインは対話中のレビューだけ（[03の分担](../../docs/03-HUMAN-AND-MICRO.md#予算に応じた分担2026-12-12時点の設定)）。

## 次に確認すること

- purgeの後、新しい対話セッションで `/codex:review` を1回試す。
- Orcaのworker（`orca orchestration worker-start --agent codex --model … --effort …`）でClaude→Codexを1回試し、承認がOrcaの画面に出ることを確かめる。
