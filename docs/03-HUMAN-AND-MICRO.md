# 03 | Human Direction / Micro Harness

## Plannotator Inboxを共通窓口にする

公式: [Plannotator](https://github.com/backnotprop/plannotator) / [対応agent](https://plannotator.ai/inbox/agents/)。ローカルのInboxを使い、外部relay/共有は初期OFF。リモートホストから使う場合は組織が許可した接続を使用。レビュー対象の機密を外部へ公開しない。

### インストール

既存Plannotatorを優先。新規の場合、公式配布元からインストーラーを取得し、変更内容・版・配布元を人間が確認して実行する。macOS/Linux/WSLの最小導入例（最初の行は取得だけ）：

```sh
curl -fsSL https://plannotator.ai/install.sh -o plannotator-install.sh
# ファイルを確認し、公式バージョンのhelpとオプションを確認してから
bash plannotator-install.sh --minimal
plannotator --help
```

Windows: 公式 `https://plannotator.ai/install.ps1` の内容を取得して確認し、許可された手順で実行。`--minimal` 相当の対応はその版で確認する。フルインストーラーは複数agentのHooks/Skills/configを変更するので、利用する場合は既存設定の保護と差分確認が必要。`plannotator inbox` も発見したエージェントを接続する場合がある。最初は管理下のテストホストで実行し、設定差分を確認。

### Claude Code

公式[Claude Code接続](https://plannotator.ai/inbox/agents/claude-code/)。公式pluginを登録：

```text
/plugin marketplace add backnotprop/plannotator
/plugin install plannotator@plannotator
/reload-plugins
```

CLIから `claude plugin list`。既存の版の最低要件を確認。Inboxを開き、Claudeを再起動して `plannotator_inbox` の接続を確認。既存hooksや承認設定と競合する場合はその設定を有効化しない。

### Codex

[公式Codex接続](https://plannotator.ai/inbox/agents/codex/)。最小構成はMCP：

```sh
codex mcp add plannotator-inbox -- plannotator inbox mcp
codex mcp list
```

GUI/DaemonからPATHが違う場合は公式バイナリの絶対パス。Hookによる計画レビューは任意。公式手順に従い `hooks.json` の既存のStop hookを消さないようマージし、信頼・組織ポリシーを確認する。Codex 0.149以降の対応版ではInbox返信を次ターンに届ける機能がある。one-shot `codex exec` は終了してしまうため別途再開が必要。Windowsの計画レビューHook/Inboxからの起動には公式記載の制約がある（MCPでの質問・手動再開を検証）。

### Antigravity

[公式Antigravity接続](https://plannotator.ai/inbox/agents/antigravity/)。`~/.gemini/config/mcp_config.json` の `mcpServers` へ `config/native/antigravity.mcp.fragment.json` のエントリだけをマージ。App/IDE/CLIを再起動。`plannotator inbox` に接続が表示されることと、質問への応答が対象セッションに戻ることを確認。MCP経由のためCodex/Claude固有Hookと同じではない。

### 使い方

```sh
plannotator inbox
plannotator annotate /absolute/path/to/draft.md
```

各エージェントへ「この構想について、重要な選択肢をInboxで質問して。回答によって結果が変わるものだけに絞って」と依頼。受信・返信・再開を確認。計画だけで判断できない場合は試作HTMLを作らせて注釈。コード差分のレビューは公式UI/機能を使う。返信を承認と混同しない。承認済み意図の変更、実装開始、マージ/公開などの権限は別途確認。Inboxが停止したら該当セッションで手動確認し、二重起動しない。

## 要件探索：質問よりも提案・試作・意思決定

ベースラインはネイティブOpus 5.5 Medium（Fableは契約内と確認してから比較）。`config/global/instructions.md` の軽い原則だけから開始する。

| 状況 | 取る行動の例 | 候補 |
|---|---|---|
| 要求が明確 | そのまま適切な手順で作る | 追加Skillなし |
| 目的は明確、解決案が未確定 | 調査、複数案、推奨案 | Brainstorming |
| 既存repoで用語・判断が曖昧 | 事実は調査し、本質的な質問 | Grill with Docs + grilling + domain-modeling |
| 見ないと決められない | 捨てられる小さな試作品 | Prototype |
| 複数セッションに及ぶ構想 | 未確定の論点を保持、決定ごとに記録 | Wayfinder |
| 厳密な受入仕様が必要 | 詳細インタビューと矛盾確認 | Deep Interview |
| 実装後に意図のズレが心配 | 新規独立読解・必要時反証 | Cold Read / Adversarial review |

候補は強制しない。Grill with Docsは上流の依存Skillと、GLOSSARY.md / docs/adr/ の書込を必要とする。仕様探索を読み取り専用で行う場合、提案は別の許可済み場所に保存する。固定20問や曖昧性点数で機械的に終了しない。

### 作業依頼の例

「AI作業ダッシュボードがほしいが、まだ画面構成も用途も固まっていない。既存の代替案を調べ、異なる2〜3案を理由付きで提案して。説明だけでは決めづらい場合は隔離された場所に小さな試作品を作り、Plannotatorで比較できるようにして。結果を左右する質問があれば答えやすい選択肢にして。確認済みの内容をIntentに残し、本実装の許可を待って。」

## 3社の連携

原則Macro（Orca）のtask/workerで委譲し、各CLIを独立に起動する。Claudeから直接Codexを使う場合は、[OpenAI公式codex-plugin-cc](https://github.com/openai/codex-plugin-cc) を使う。導入は済んでいて、既定ではOFF（[05](05-TOOLS-AND-MODELS.md#claude-code-最小構成で起動し必要なときだけ追加する)）。

| 経路 | 使い方 | 向いている用途 |
|---|---|---|
| Orcaのworker（標準） | `orca orchestration worker-start --environment local --worktree current --agent codex --model gpt-6.2-sol --effort medium --spec-file task.md`。起動後はターンを終え、`worker_done` で呼び戻される | 長い作業、並行作業、承認が必要な作業（承認はOrcaの画面で人間が行う） |
| codex-plugin-cc | `claude --settings '{"enabledPlugins":{"codex@openai-codex":true}}'` で起動し、`/codex:review`、`/codex:adversarial-review`、`/codex:rescue --model gpt-6.2-sol --effort low ...` | Claudeのセッションからの短いレビュー・調査・委譲 |
| `codex exec` | `codex exec --ephemeral --skip-git-repo-check --sandbox read-only -m gpt-6.2-sol -c 'model_reasoning_effort="low"' -o out.txt '<prompt>'` | スクリプトからの単発の照会。承認が必要になると即座に拒否されて終わる |
| Codex → Claude | `claude -p --model <id> --effort <level> --tools '' --no-session-persistence --output-format json '<prompt>'` | ツールを使わない単発の照会 |

導入（承認とソースのレビューの後。レビュー済みのcommitを固定する）:

```sh
claude plugin marketplace add 'https://github.com/openai/codex-plugin-cc.git#<REVIEWED_COMMIT>' --scope user
claude plugin install codex@openai-codex --scope user
claude plugin disable codex@openai-codex   # 既定OFF
```

2026-12-12にcommit `db52e28`（v1.0.6）で確認した内容: Apache-2.0、実行時の依存パッケージなし、ローカルの `codex` とChatGPTログインをそのまま使う。レビューは `read-only`、`rescue` は `--write` を付けたときだけ `workspace-write`。どちらも `approvalPolicy: never` で人間に承認を求めず、Codexのサンドボックスの範囲内で動く。Stopフックのreview gateは初期OFFのまま有効にしない（利用枠を早く消費するため）。`/codex:setup` は `ready: true`、`/codex:review` は合成リポジトリの不具合（P1）を25秒で検出した。`task --model gpt-6.2-sol --effort low` の指定は、Codexのセッション記録に反映された。Pluginが新しくCodexをインストールしようとしたら、既存の管理下CLIを先に確認する。Macroとpluginで同じJobを二重管理しない。

### 文脈を渡す委譲と独立レビュー

- 文脈を渡す委譲: 目的、制約、証拠の場所をspecやプロンプトに明示して渡す。続きを頼むなら同じworkerへ `send`、`/codex:rescue --resume`、`codex exec resume`。Claudeのセッションの文脈をそのまま渡すときは `/codex:transfer`。
- 独立レビュー: 毎回新しく起動し（新しいworker、`--fresh`、`--ephemeral`）、仕様と差分だけを渡す。実装者の会話や他の評価者の結論は渡さない。合成テストでは、新しく起動したレビュアーは過去の文脈を知らずに `NONE` と答えた。

### 入れ子の非対話実行と承認

非対話の `claude -p` が承認の必要なツール（Bash等）を使おうとすると、承認する人がいないので拒否される。許可する範囲を広げて回避しない。子に必要な操作は親が行うか、Orcaのworkerに任せる。どうしても必要なら、人間の承認を得て `--allowedTools 'Bash(<限定したコマンド>)'` のように範囲を絞って渡す。SSH Termのstagentのように承認を外部アプリへ転送するフックがあると、子の承認依頼が親のセッション宛てに送られて、答えが無いまま待ち続ける（2026-12-12に230秒のタイムアウトを観測）。stagentを外した後は、同じ操作が3秒で拒否されて終わることを確認した。

Antigravityを他agentから利用する場合、Macroのworker/session、または公式 `agy` / `agy acp` の対応するインターフェースを使う。生の推論APIに転用しない。逆方向の委譲はMacroが標準窓口となる。公式CLIの各goal機能を利用するかは主担当の判断。OMC/OMX/Ouroborosは現時点で常時導入しない。

## 独立評価

Cold Readは仕様の伝達性を測る。新規readerには評価用の仕様だけ（別段階の比較者には要求原文も）を渡し、実装者の会話・説明・過去の判定を渡さない。敵対的レビューも他の評価者の結論を与えず、実際のコード/証拠から反例を探す。必要なテストだけ実行し、重大な不合格を平均点で覆わない。Headroom/RTKによる加工を独立レビューのbaselineに混ぜない。レビューの有効性は `evals/` で検証する。
