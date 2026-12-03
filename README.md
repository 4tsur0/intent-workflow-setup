# Intent Workflow v5

**新規セットアップはこちら: [macOS・Linux・WSL2 セットアップ](docs/SETUP-V5.md)**。コンテナを標準にし、公式CLI、署名付きロール、言語スキルを配布。以下は旧v4手順で、v5とは混ぜない。

---

# v4 更新（この節が旧説明に優先）

Claude baseline Opus 5.5 medium。設定例のモデルIDは確認してマージ。Codexは6.2 Sol Medium、複雑な実行は6.2 Sol XHigh、探索6.2 Low、仕様・品質レビュー6.1 XHigh。Astra Highで設計、指定された独立レビューはXHigh。

- [レビュー階層・起動](docs/REVIEW.md)
- [Headroomの方針（v4）](docs/HEADROOM-V4.md)
- [モデル選定](docs/MODEL-SELECTION.md)

承認前に `.workflow/approved/criteria.json` を作成し、`.workflow/config.json` の review_tier と leader_effort を確定。署名対象にこの2ファイルも追加したため v3 署名は再利用不可。既存 v3 helper/skill は自動上書きしない。差分を人間が確認し更新。新規導入は install_overlays.py --skill --apply。QA helper は --direct-home が必須。Cold Read と QA は人間が検証した独立経路で実施。レビューは手動または OMX の指示による呼出し。外部強制完了ゲート・完全自動修正は未実装。既存 Headroom 設定は自動変更しない。

---

# Intent Workflow v3 — Claude Code / Codex
2026-12-03 更新。OMC/OMX を軸に、Grilling・Ponytail・RTK・Headroom、Cold Read、PolicyApprovalGate、Ouroboros QA を段階導入。Git 登録用テンプレート。macOS/Linux（会社が許可する環境のみ）を主対象。Python 3.10+、Git、Node 20+、各 CLI、tmux が必要。署名付き起動には minisign が必要。既存の権限・認証・ネットワーク制限を緩めない。

## v3 の変更
- Headroom の稼働済みproxyを使用する永続ルーティング補助を追加。詳細: [HEADROOM.md](docs/HEADROOM.md)。
- モデルを 6.2 Sol High (親)、6.2 Sol Medium (実装)、6.2 Sol Low (探索)、6.1 Sol High (品質レビュー) に変更。詳細データと限界: [MODEL-SELECTION.md](docs/MODEL-SELECTION.md)。
- 既存 v2 の設定を更新する場合、指示のマーカーブロックは installer で更新可能。既存の helper/Skill と project config は意図的に上書きしないため差分を確認し手動マージする。

```sh
python3 scripts/headroom_route.py --scope global --port 8787
python3 scripts/headroom_route.py --scope global --port 8787 --apply
```
ポートは既存proxyに合わせる。Claudeが既にルート済みなら変更しない。Codexのprovider設定を手書きで置換せず公式initを使用する。設定・Hooksのバックアップを取るが、すべてのHeadroom内部状態をバックアップするものではない。重要工程は非圧縮・メモリなしが確認できなければ開始しない。

## 1. 最短セットアップ
Claude Code 内で:
```text
/plugin marketplace add https://github.com/Yeachan-Heo/oh-my-claudecode
/plugin install oh-my-claudecode@omc
/oh-my-claudecode:omc-setup
```
既存 CLAUDE.md を保持する preserve を選択。ターミナルで:
```sh
npm i -g oh-my-claude-sisyphus@latest
npm i -g oh-my-codex@latest
omx setup --scope user
omx doctor
python3 scripts/install_overlays.py --skill
python3 scripts/install_overlays.py --skill --apply
```
OMC は `omc` で起動する。OMX の既存 AGENTS.md も保持する。インストーラは指示と独自 Skill/補助 CLI を配置するだけ。既存設定ファイルの置換やプラグインの自動インストールは行わない。まず手動引き継ぎで動作を確認。

## 2. グローバル / プロジェクト設定
以下は手動マージ。配列・Hooks・MCP を消さず、厳しい権限を維持。モデル ID は契約で利用可能なものに変更。

| ファイル（本キット内） | 適用先 |
|---|---|
| config/CLAUDE.md | ~/.claude/CLAUDE.md（インストーラ追記） |
| config/AGENTS.md | ${CODEX_HOME:-~/.codex}/AGENTS.md（同上） |
| config/global/omc.config.jsonc | ~/.config/claude-omc/config.jsonc |
| config/global/omc-preserve.example.json | ~/.claude/.omc-config.json（OMC による指示管理を無効化する場合のみ。companion が必要なら保持） |
| config/global/claude.settings.fragment.json | ~/.claude/settings.json の permissions.ask に追加（構文と実際のマッチを検証。絶対パス/チルダ展開にも注意） |
| config/codex.config.fragment.toml | ${CODEX_HOME:-~/.codex}/config.toml |
| config/omx-models.example.json | ${CODEX_HOME:-~/.codex}/.omx-config.json |
| config/global/rtk.config.fragment.toml | Linux ~/.config/rtk/config.toml、macOS ~/Library/Application Support/rtk/config.toml |
| config/global/ponytail.config.json | ~/.config/ponytail/config.json |
| config/global/headroom.env.example | 任意の手動起動用環境設定例（自動 source しない） |
| config/policygate.merge.example.yaml | policygate init が生成した設定 |
| config/ouroboros.qa.example.yaml | ~/.ouroboros/config.yaml |

プロジェクト単位:
```sh
python3 scripts/install_project.py /path/to/project
python3 scripts/install_project.py /path/to/project --apply
```
CLAUDE.md/AGENTS.md/.gitignore を追記、`.claude/omc.jsonc` と `.workflow/config.json` を新規配置（既存は保持）。`config/project/codex.config.fragment.toml` を信頼済みプロジェクトの `.codex/config.toml` に必要ならマージ。`config/project/omx-models.example.json` はプロジェクトスコープの OMX を使う場合の `.codex/.omx-config.json` 用。普段は user scope を使い、生成済み agent を再生成する場合は `omx setup --scope user` の差分を確認。プロジェクト scope へ切り替える場合は `omx setup --scope project --merge-agents` を別途確認し、CODEX_HOME/認証/Hooks が変わる点に注意。モデルの親子継承は実機確認。`.workflow/config.json` は独自 helper/指示の設定で upstream が直接読むものではない。並列数・修正回数等は行動指示であり強制上限ではない。

## 3. 既存 Skill・補助ツール
| ツール | 導入先 | 設定と運用 |
|---|---|---|
| Grilling | Claude | Deep Interview 内だけ。質問を一つずつ、事実は Codex に調査させる。二重インタビュー禁止 |
| Ponytail | Codex | lite を初期値。実装のみ、仕様/テスト優先 |
| RTK | 両方 | 正常ログなどに限定。重要なファイル・差分・テスト失敗は原文 |
| Headroom | 任意、原則 Claude の非重要作業 | 既存proxyを再利用し、公式initで永続ルートを設定。承認・Cold Read・QA・仕様は検証済み非圧縮経路を使用 |

不足している場合だけ、公式ソースをレビューしてインストール:
```sh
npx skills add mattpocock/skills --global --agent claude-code --skill grilling
codex plugin marketplace add DietrichGebert/ponytail
codex plugin add ponytail@ponytail
```
Codex `/hooks` で Ponytail hooks を確認して信頼。既に Claude に Ponytail がある場合は設計時に off を選ぶ（共通 config の lite は両方へ影響し得る）。Grilling の独立 wrapper は不要。
RTK は公式 release または `brew install rtk`。`rtk init -g --codex` は指示を追加する方式。Claude の `rtk init --global` は自動 rewrite hook を追加するため、PolicyApprovalGate と競合テストが済むまでは実行しない。既存 hook がある場合も安全な判定順序を確認し、未確認なら自動 rewrite を人間が停止する。RTK 設定の除外は完全な機密保護ではない。Headroom の既存サービスは維持し、下記の永続ルート手順を使う。再導入なら `pip install 'headroom-ai[proxy]'`（専用環境推奨）、公式 `headroom wrap claude` / `headroom wrap codex` を別途確認。OMC/OMX ラッパーと重ねる互換性は未確認。`HEADROOM_EXCLUDE_TOOLS` はツール出力除外であり、ユーザー入力の保護を保証しない。厳格な評価は proxy/共有記憶を使わない独立セッションで行う。

## 4. Cold Read / PolicyApprovalGate / QA
Cold Read は Codex のみ。公式 https://github.com/FBisca/agent-skills を clone し、cold-read の SKILL.md と依存ファイル・ライセンスを確認して対象ディレクトリのみ ~/.agents/skills/ に配置。新規 read-only Codex セッション 2つに候補 spec だけ渡し、第三の比較者が原文と照合。templates/cold-read-prompt.md を使用。自動並列起動は未実装。

PolicyApprovalGate は両方。公式 release 手順または `go install github.com/nobuo-miura/policyapprovalgate/cmd/policygate@latest`。`policygate init` 後、既存リストを保持して config/policygate.merge.example.yaml をマージ。
```sh
policygate check-config
policygate install-hook --host claude --user
policygate install-hook --host codex
policygate doctor
```
Codex `/hooks` で確認。Hook はセキュリティ境界ではない。ネイティブ sandbox 維持。ワーカーへの継承と RTK 競合を試験。

Ouroboros は QA CLI のみ:
```sh
uv tool install ouroboros-ai
ouroboros qa --help
```
config/ouroboros.qa.example.yaml をマージ。Codex backend と請求経路を確認し、API 課金を意図せず使わない。フル setup はしない。評価は `python3 ~/.config/intent-workflow/scripts/qa.py .workflow/evidence.md .workflow/approved/spec.md`。原文を仕様にも含め、実際の差分・テスト結果と要件別証拠を渡す。exit 2 は修正、1/未知は停止。全必須要件の個別合格が必要。QA の自動再実行は OMX 指示に依存し、外部強制ゲートは未実装。

## 5. OMC → OMX 自動起動（オプトイン）
まず `omx` を手動起動し templates/omx-prompt.md を入力してテスト。自動化は以下の人間署名方式を選択。`minisign` は公式 release または `brew install minisign`。

1. 人間専用の信頼できる端末で署名鍵を生成（既存鍵を上書きしない）。秘密鍵はエージェントからアクセスできない別ユーザー/端末に保管。公開鍵を `~/.config/intent-workflow/approval.pub` に配置する。このファイルと helper をエージェントから書き換えられないよう OS 権限で保護する。
```sh
minisign -G -p approval.pub -s approval.key
```
2. OMC が `.workflow/approved/spec.md` と `.workflow/approved/original-request.md` に候補を作成。ユーザーが全文を確認した後、信頼できる端末で以下を実行（プロジェクトのルートにて）。
```sh
python3 ~/.config/intent-workflow/scripts/handoff.py prepare --project .
minisign -Sm .workflow/approval.json -s /path/to/human-only/approval.key
python3 ~/.config/intent-workflow/scripts/handoff.py verify --project .
```
3. 人間が `.workflow/config.json` の `auto_launch` を true に変更。署名ができた旨を Claude に伝える。統合 Skill は通常の権限確認の下で下記を呼び出し、OMX に初期指示を直接渡す。
```sh
python3 ~/.config/intent-workflow/scripts/handoff.py launch --project .
```
4. `tmux ls` など人間が実行状態を確認。起動コマンドの成功は実装の開始/完了を保証しない。失敗時は停止。`.workflow/launch.receipt.json` は重複起動防止用。既存セッションが確実に終了したことを人間が確認するまで削除しない。仕様更新時は古い承認と証拠を保存して別リビジョンを作り、再署名。

実装は OMX の `OMX_LAUNCH_POLICY=detached-tmux` と CLI の初期プロンプト引数を使用。安全機能を緩和するフラグは使わない。起動が sandbox/PolicyApprovalGate/企業ポリシーにより拒否されたら停止し報告。別経路から再試行しない。人間署名は chat 承認とは別。エージェントと同一権限のファイルは保護できないため、OS 側の読み取り専用化と隔離が必要。署名後の変更競合を完全に防ぐには独立ランチャー権限が必要。macOS/Linux 実機で CLI 引数伝播、tmux、Team、Hooks とモデル設定を検証するまで自動起動は無効のままにする。

## 6. Git / テスト
テンプレートのみ登録。実際のプロジェクト情報、ログ、鍵、認証情報、バックアップを含めない。
```sh
python3 -m unittest discover -s tests -v
git init
git add .
git diff --cached
git commit -m 'Add intent workflow v3'
```
GitHub はユーザーが Private リポジトリを作成して push。公開ソース参照: docs/SOURCES.md。実機試験: docs/TEST-CHECKLIST.md。本キットは統合設定と起動補助であり完全な強制ワークフローではない。
