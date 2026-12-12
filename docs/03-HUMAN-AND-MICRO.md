# 03 | Human Direction / Micro Harness

## Orcaで対話し、Plannotatorで必要な内容だけ確認する

v1.4の第9章に従い、進捗と質問はOrcaに集約する。[Plannotator](https://github.com/backnotprop/plannotator)は最小版を使う。Inboxや追加MCP、常駐Hook、共有リレーは有効にしない。

### インストール

既存Plannotatorを優先。新規の場合、公式配布元からインストーラーを取得し、変更内容・版・配布元を人間が確認して実行する。macOS/Linux/WSLの最小導入例（最初の行は取得だけ）：

```sh
curl -fsSL https://plannotator.ai/install.sh -o plannotator-install.sh
# ファイルを確認し、公式バージョンのhelpとオプションを確認してから
bash plannotator-install.sh --minimal
plannotator --help
```

Windows: 公式 `https://plannotator.ai/install.ps1` の内容を取得して確認し、許可された手順で実行。`--minimal` 相当の対応はその版で確認する。フルインストーラーは複数agentのHooks/Skills/configを変更するので、利用する場合は既存設定の保護と差分確認が必要。`plannotator inbox` も発見したエージェントを接続する場合がある。最初は管理下のテストホストで実行し、設定差分を確認。

### Claude Code・Codex・Antigravityの共通手順

端末と対象のworktreeを確認してから実行する。長い仕様や試作の選択には注釈を、実装や設定の重要な差分にはレビューを使う。

```sh
plannotator annotate /absolute/path/to/draft.md --json
plannotator review --no-git-remote-check --json
```

対象の版、判断と残課題だけをOrcaの元のタスクに戻す。終了、画面を閉じたこと、応答なしを承認と扱わない。承認が必要な操作は本人の判断を確認する。応答が途切れたら元のセッションで状況を確認し、同じ作業を二重起動しない。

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

小さな作業は主担当が続ける。独立した部分作業は必要に応じてネイティブの子エージェントへ、別セッションや異種CLIへの引き継ぎはOrcaへ渡す。Claudeから直接Codexを使う場合は、[OpenAI公式codex-plugin-cc](https://github.com/openai/codex-plugin-cc) を使う。導入は済んでいて、既定ではOFF（[05](05-TOOLS-AND-MODELS.md#claude-code-最小構成で起動し必要なときだけ追加する)）。

| 経路 | 使い方 | 向いている用途 |
|---|---|---|
| Orcaのworker（[実験機能](02-MACRO.md)、利用できる場合の既定） | `orca orchestration worker-start --environment local --worktree current --agent codex --model gpt-6.3-astra --effort medium --spec-file task.md`。`worker_done` で自動再開するかは導入版で確認する | 長い作業、並行作業、承認が必要な作業（承認はOrcaの画面で人間が行う） |
| codex-plugin-cc | `claude --settings '{"enabledPlugins":{"codex@openai-codex":true}}'` で起動し、`/codex:review`、`/codex:adversarial-review`、`/codex:rescue --model gpt-6.2-sol --effort low ...` | Claudeのセッションからの短いレビュー・調査・委譲 |
| `codex exec` | `codex exec --ephemeral --skip-git-repo-check --sandbox read-only -m gpt-6.2-sol -c 'model_reasoning_effort="low"' -o out.txt '<prompt>'` | スクリプトからの単発の照会。承認が必要になると即座に拒否されて終わる。モデルとEffortは[選び方](../wiki/models/current.md)に従う（例は検証しやすい短い照会のSol Low） |
| Codex → Claude | `claude -p --model <id> --effort <level> --tools '' --no-session-persistence --output-format json '<prompt>'` | ツールを使わない単発の照会 |

導入（承認とソースのレビューの後。レビュー済みのcommitを固定する）:

```sh
claude plugin marketplace add 'https://github.com/openai/codex-plugin-cc.git#<REVIEWED_COMMIT>' --scope user
claude plugin install codex@openai-codex --scope user
claude plugin disable codex@openai-codex   # 既定OFF
```

2026-12-12にcommit `db52e28`（v1.0.6）で確認した内容: Apache-2.0、実行時の依存パッケージなし、ローカルの `codex` とChatGPTログインをそのまま使う。レビューは `read-only`、`rescue` は `--write` を付けたときだけ `workspace-write`。どちらも `approvalPolicy: never` で人間に承認を求めず、Codexのサンドボックスの範囲内で動く。Stopフックのreview gateは初期OFFのまま有効にしない（利用枠を早く消費するため）。`/codex:setup` は `ready: true`、`/codex:review` は合成リポジトリの不具合（P1）を25秒で検出した。`task --model gpt-6.2-sol --effort low` の指定は、Codexのセッション記録に反映された。Pluginが新しくCodexをインストールしようとしたら、既存の管理下CLIを先に確認する。Macroとpluginで同じJobを二重管理しない。

### 予算に応じた分担（2026-12-12時点の設定）

現在はCodexの利用枠の方が大きいので、Claudeは計画、指示書、検証、統合を担い、トークンを多く使う作業（広い範囲の読解、レビュー、ログやテストの分析、実装）はCodexに任せる。利用枠や価格が変わったら見直す（`config/policy.json` の `budget_routing`、各ハーネスのグローバル指示の「Budget routing」）。

| 経路 | 使う場面 | 2026-12-12の比較（同じ読むだけのレビュー、gpt-6.3-astra Medium） |
|---|---|---|
| Orcaのworker（利用できる場合の既定） | 複数手順、書き込み、並行作業、長い作業 | 成功、約96秒。Claudeが受け取るのは `worker_done` の要約（約0.8KB）だけで、待ち時間に別の作業ができる。続きは同じworkerへ `send` |
| `codex exec` | 短い読むだけの照会 | 成功、79秒、Codex側で約4.2万トークン。`-o` の最終回答だけ（約2.1KB）を読む。Claudeのターンはその間待つ |
| codex-plugin-cc | 対話中に `/codex:review` を使いたいとき（既定OFF） | 失敗。読むだけのサンドボックスでgitの一時キャッシュへの書き込みが拒否され、17秒で停止。`/codex:rescue` は転送役のClaudeサブエージェントの分だけClaudeの消費も増える |

### 文脈を渡す委譲と独立レビュー

- 文脈を渡す委譲: 目的、制約、証拠の場所をspecやプロンプトに明示して渡す。続きを頼むなら同じworkerへ `send`、`/codex:rescue --resume`、`codex exec resume`。Claudeのセッションの文脈をそのまま渡すときは `/codex:transfer`。
- 独立レビュー: 毎回新しく起動し（新しいworker、`--fresh`、`--ephemeral`）、仕様と差分だけを渡す。実装者の会話や他の評価者の結論は渡さない。合成テストでは、新しく起動したレビュアーは過去の文脈を知らずに `NONE` と答えた。

### 入れ子の非対話実行と承認

非対話の `claude -p` が承認の必要なツール（Bash等）を使おうとすると、承認する人がいないので拒否される。許可する範囲を広げて回避しない。子に必要な操作は親が行うか、Orcaのworkerに任せる。どうしても必要なら、人間の承認を得て `--allowedTools 'Bash(<限定したコマンド>)'` のように範囲を絞って渡す。SSH Termのstagentのように承認を外部アプリへ転送するフックがあると、子の承認依頼が親のセッション宛てに送られて、答えが無いまま待ち続ける（2026-12-12に230秒のタイムアウトを観測）。stagentを外した後は、同じ操作が3秒で拒否されて終わることを確認した。

Antigravityを他agentから利用する場合、Macroのworker/session、または公式 `agy` / `agy acp` の対応するインターフェースを使う。生の推論APIに転用しない。逆方向の委譲はMacroが標準窓口となる。公式CLIの各goal機能を利用するかは主担当の判断。OMC/OMX/Ouroborosは現時点で常時導入しない。

## 独立評価

Cold Readは仕様の伝達性を測る。新規readerには評価用の仕様だけ（別段階の比較者には要求原文も）を渡し、実装者の会話・説明・過去の判定を渡さない。敵対的レビューも他の評価者の結論を与えず、実際のコード/証拠から反例を探す。必要なテストだけ実行し、重大な不合格を平均点で覆わない。Headroom/RTKによる加工を独立レビューのbaselineに混ぜない。レビューの有効性は `evals/` で検証する。
