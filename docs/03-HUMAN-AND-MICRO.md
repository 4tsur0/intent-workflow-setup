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

小さな作業は主担当が続ける。独立した部分作業は必要に応じてネイティブの子エージェントへ、別セッションや異種CLIへの引き継ぎはOrcaへ渡す。Claudeから直接Codexを使う場合には [OpenAI公式codex-plugin-cc](https://github.com/openai/codex-plugin-cc) を任意導入できる。

```text
/plugin marketplace add openai/codex-plugin-cc
/plugin install codex@openai-codex
/reload-plugins
/codex:setup
```

レビューは `/codex:review`、独立した反証候補は `/codex:adversarial-review`、調査や明示された実装委譲は `/codex:rescue`。背景ジョブは `/codex:status`、`/codex:result`、`/codex:cancel` で管理。既存Codex公式ログインと承認範囲を確認。常時review gateは初期OFF。Macroとpluginで同じJobを二重管理しない。Pluginが新規Codexをインストールしようとしたら、既存の管理下CLIを先に確認。

Antigravityを他agentから利用する場合、Macroのworker/session、または公式 `agy` / `agy acp` の対応するインターフェースを使う。生の推論APIに転用しない。逆方向の委譲はMacroが標準窓口となる。公式CLIの各goal機能を利用するかは主担当の判断。OMC/OMX/Ouroborosは現時点で常時導入しない。

## 独立評価

Cold Readは仕様の伝達性を測る。新規readerには評価用の仕様だけ（別段階の比較者には要求原文も）を渡し、実装者の会話・説明・過去の判定を渡さない。敵対的レビューも他の評価者の結論を与えず、実際のコード/証拠から反例を探す。必要なテストだけ実行し、重大な不合格を平均点で覆わない。Headroom/RTKによる加工を独立レビューのbaselineに混ぜない。レビューの有効性は `evals/` で検証する。
