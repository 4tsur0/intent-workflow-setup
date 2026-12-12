---
title: Claude Code・Codexの連携、最小起動、worktreeでの受け渡し
status: observed
checked_at: 2026-12-12
source: 1台のmacOSでの小規模な実測（合成プロンプト）と公式CLIのhelp・公式リポジトリの確認。詳細は verification/2026-12-12-claude-codex-routes.md
applies_to: Claude Code 2.1.345 / Codex CLI 0.177.1 / openai/codex-plugin-cc v1.0.6 / Orca 1.4.308
---
# Claude Code・Codexの連携、最小起動、worktreeでの受け渡し

## 呼び出し経路（観測）

| 経路 | 要点 | 向いている用途 |
|---|---|---|
| Orcaのworker | `orca orchestration worker-start --environment local --worktree <sel> --agent codex --model <id> --effort <level> --spec-file <file>`。起動後は待たずにターンを終える | 長い作業、並行作業、承認が要る作業（承認はOrcaの画面で行う） |
| codex-plugin-cc | `/codex:review`、`/codex:adversarial-review`、`/codex:rescue --model … --effort …`。ローカルの `codex` とそのログインを使う | Claudeのセッションからの短いレビュー・委譲 |
| `codex exec` | `--ephemeral --sandbox read-only -m <id> -c 'model_reasoning_effort="<level>"' -o <file>` | スクリプトからの単発の照会。承認が要ると即座に拒否される |
| `claude -p` | `--model <id> --effort <level> --tools '' --no-session-persistence --output-format json` | ツールを使わない単発の照会 |

- 非対話の `claude -p` は、承認が必要なツールを使おうとすると拒否される。承認を外部アプリへ転送するフック（例: SSH Termのstagent）があると、子の承認依頼が親のセッション宛てに送られ、答えが無いまま待ち続ける（230秒のタイムアウトを観測）。フックを外すと3秒で拒否されて終わった。許可を広げて回避せず、親が操作するか、Orcaのworkerに任せる。
- `-p` の出力にある `total_cost_usd` は定価による見積もりで、サブスクリプションの請求額ではない。経路の判断には `claude auth status` の `authMethod` と `codex login status` を使う。

## 文脈を渡す委譲と独立レビュー

- 委譲: 目的、制約、証拠の場所を明示して渡す。続きは同じworkerへ `send`、`/codex:rescue --resume`、`codex exec resume`。
- 独立レビュー: 毎回新しく起動し、仕様と差分だけを渡す。合成テストでは、新しく起動したレビュアーは過去の文脈を持たず `NONE` と答えた。

## Claude Codeの最小起動

claude.aiアカウント側のコネクタ、同期プラグイン、同期Skillは、ローカル設定を初期化しても読み込まれる。既定でOFFにする設定キーは `env.ENABLE_CLAUDEAI_MCP_SERVERS="false"`、`syncClaudeAiPlugins:false`、`syncClaudeAiSkills:false`、`enabledPlugins."<plugin>":false`、`autoMemoryEnabled:false`。必要なセッションだけで `claude --settings '<json>'` を付けて有効にする。観測では、Skillが22個から2個、起動時の入力トークンが約16.2kから約12.5kに減った。数値は環境ごとに違うので、`claude -p --output-format stream-json --verbose` のinitで測り直す。

## worktreeでの受け渡し（運用方針）

同じrepoのworktreeはGitのオブジェクトを共有している。あるworktreeでのローカルコミットは、pushしなくても他のworktreeから `git log <branch>`、`git diff <base>...<branch>`、`git merge` / `git cherry-pick` で即座に参照できる。未コミットの変更は他のworktreeから見えない。Claudeの結果を受けてCodexを動かす、という順番のある連携が止まる主な原因はここにある。

- 専用のworktree/ブランチで作業するエージェントは、検証済みの区切りごとと、引き継ぎやターン終了の前にローカルでコミットする。
- コミットは自分が変えたファイルだけ。秘密情報は入れない。pushはしない。他者の履歴は書き換えない。
- 他のエージェントの成果の上に作業するときは、先に `orca worktree ps` と対象ブランチの `git log` / `git diff` を確認し、必要ならローカルでmergeまたはcherry-pickする。
- 既定ブランチ（main）や共有checkoutでは、コミットの前に人に確認する。

## 関連

- 実測の詳細: [検証記録（2026-12-12）](../verification/2026-12-12-claude-codex-routes.md)
- 手順: [03 3社の連携](../../docs/03-HUMAN-AND-MICRO.md#3社の連携)、[05 最小構成](../../docs/05-TOOLS-AND-MODELS.md#claude-code-最小構成で起動し必要なときだけ追加する)、[02 worktreeでの受け渡し](../../docs/02-MACRO.md)

## 限界

- 1台・1回ずつの合成テスト。対話セッションでの `/codex:*` の操作と、Orcaのworker経由のClaude→Codexは未確認。
- 各CLIの版が変わったら、設定キーと挙動を確認し直す。
