# Intent Workflow — Claude Code / Codex

2026-12-03 に取得できた upstream main の公開資料を参照した導入キット。最初は OMC + OMX だけで開始し、後から Cold Read、PolicyApprovalGate、Ouroboros QA を追加します。Ouroboros の Interview/Seed/Run/Evolve は不要です。

## 0. 前提
macOS/Linux のシェル、Git、Python 3.10+、Node/npm、Claude Code、Codex CLI。tmux は独立起動・Team を使う段階で必要。Windows ネイティブの全機能は未検証。会社が許可した環境・データ・認証だけ使用してください。管理者権限や安全機能の無効化は不要です。既存設定を事前にバックアップしてください。

## 1. 最小構成 (OMC + OMX)
Claude Code TUI で以下を実行:

```text
/plugin marketplace add https://github.com/Yeachan-Heo/oh-my-claudecode
/plugin install oh-my-claudecode@omc
/oh-my-claudecode:omc-setup
```

グローバルセットアップ時は既存 CLAUDE.md の上書きを避け、preserve を選ぶ。preserve の場合は `omc` で起動して companion 設定を読む。CLI も導入する:

```sh
npm i -g oh-my-claude-sisyphus@latest
npm i -g oh-my-codex@latest
omx setup --scope user
omx doctor
```

OMX のセットアップ画面でも既存 AGENTS.md の扱いを確認する。設定を丸ごと置換しない。セットアップ後、リポジトリのルートで:

```sh
python3 scripts/install_overlays.py
python3 scripts/install_overlays.py --apply
```

前者はプレビュー、後者は既存指示にマーカー付き追記（初回バックアップ付き）。実行前にファイル内容を確認する。`CODEX_HOME` を設定している場合はそちらに AGENTS.md を追記する。既存の制約と矛盾する場合は厳しい方を優先し、手動で解消する。OMC companion 設定が overlay を取り込むことを実際のセッションで確認する。

`config/codex.config.fragment.toml` は手動マージ用。既存 config.toml の Hooks、MCP、権限設定を消さない。モデル名は契約・CLI で利用できる正確な ID に置換する。`config/omx-models.example.json` は `${CODEX_HOME:-~/.codex}/.omx-config.json` に手動でマージする。OMX の生成済み agent 設定へ反映するには upstream の setup 手順に従い、再生成時の既存ファイルへの影響を確認する。親のモデル/effort がワーカーに意図せず伝播しないか確認する。

### 最初の運用
Claude/OMC に自然言語で依頼し、Deep Interview → Ralplan を使用。設計相談には `/ask codex`（または `omc ask codex --prompt "..."`）。モデル指定が必要な相談は、利用中の CLI の `codex exec --help` とモデル一覧を確認して read-only の独立セッションを使う。OMC Ask のモデル指定を推測して追加しない。

`templates/spec.md` を参考に原文・仕様を保存し、ユーザーが承認した後、別ターミナルで `omx` を起動。`templates/omx-prompt.md` を貼り付け、実際の仕様ファイルのパスを明示する。Ultragoal の strict 対応はインストール版で確認。Team は独立タスクがある場合に利用する。初期状態では手動引き継ぎであり、承認の強制・自動起動は未実装。

## 2. Cold Read (Codex のみ)
全スキルのインストールは避け、公式リポジトリを確認して対象ディレクトリだけ配置する。既存ファイルがあるなら上書きしない。

```sh
git clone https://github.com/FBisca/agent-skills.git
mkdir -p ~/.agents/skills
# clone 先のルートで実行。対象が存在しないことを確認してからコピー。
cp -R agent-skills/skills/cold-read ~/.agents/skills/cold-read
```

上記 clone の直後のカレントディレクトリを前提とする。`git -C agent-skills rev-parse HEAD` で導入版を記録する。ライセンスと THIRD_PARTY_NOTICES を確認・保持する。新規 Codex セッションを二つ用意し、隔離した一時作業領域に仕様だけコピーして `templates/cold-read-prompt.md` を使用。read-only の sandbox を使い、共有メモリや圧縮による文脈混入を防ぐ。別の比較者に原文と両レポートを渡して相違を確認する。Cold Read はプロンプトであり、強制ゲートではない。

## 3. PolicyApprovalGate (両方)
[公式 README](https://github.com/nobuo-miura/PolicyApprovalGate) のリリース手順を使用。ダウンロードしたインストーラを読み、許可された環境で実行するか、Go が既にある場合は以下を利用する。

```sh
go install github.com/nobuo-miura/policyapprovalgate/cmd/policygate@latest
policygate init
```

PATH を確認する。生成された設定に `config/policygate.merge.example.yaml` を**手動でマージ**。配列はデフォルトを上書きするため、既存パターンを残したまま追加する。既存の deny を維持し、必要な安全禁止項目の追加は公式スキーマに沿って管理者が実施する。

```sh
policygate check-config
policygate install-hook --host claude --user
policygate install-hook --host codex
policygate doctor
```

Codex TUI `/hooks` で定義を確認して信頼する。Hook が起動しない場合の fail-open リスクがある。Windows PowerShell の構造解析は限定的。ネイティブ sandbox を併用し、未知の操作の扱いを緩和してまで動かさない。RTK の書き換えや子ワーカー経由でも安全設定が機能することをテストする。PolicyApprovalGate だけでは承認状態や真正性は保証されない。

## 4. Ouroboros QA (独立 CLI のみ)
```sh
uv tool install ouroboros-ai
ouroboros qa --help
```

`config/ouroboros.qa.example.yaml` を既存 `~/.ouroboros/config.yaml` に手動マージする。フル plugin setup は実行しない。`ouroboros config show` で backend と model を確認する。サブスクリプション認証を使う場合は Codex の認証と請求経路を確認する。環境変数・プロバイダ設定による API 課金に注意。QA の effort が別途指定できるとは仮定しない。

```sh
python3 scripts/qa.py .workflow/evidence.md .workflow/approved/spec.md
```

仕様に原文も含め、evidence は実際の差分・テスト結果・各要件の証拠を含める。CLI の exit 0 は QA 単体の合格であり、全要件の合格を保証しない。exit 2 は修正対象、exit 1 は評価異常。OMX strict の最終完了前に実行して結果を確認する。自動再実行はまだ行わない。追加料金ゼロを保証しない。

## 5. オプションの統合 Skill と承認補助
```sh
python3 scripts/install_overlays.py --skill --apply
```

人間が仕様と原文を `.workflow/approved/spec.md` と `.workflow/approved/original-request.md` にコピーし、別の信頼できるターミナルで確認して実行する:

```sh
python3 scripts/approval.py record .workflow/approved .workflow/approval.json
python3 scripts/approval.py verify .workflow/approved .workflow/approval.json
```

これは改変検出の補助であり、真正なユーザー承認の証明ではない。実行エージェントから独立した権限領域・署名鍵管理・起動制御を用意するまでは厳格な承認ゲートとは扱わない。既存マニフェストを上書きしない。新しい仕様は別リビジョンとして人間が管理する。

OMX の独立起動を使う場合は `OMX_LAUNCH_POLICY=detached-tmux omx` を人間が実行し、対象セッションへ初期指示を入力する。Claude の追加推論なしに動くことをテストする。初期指示の自動投入、承認付き自動起動、QA不合格時の自動修正ループは未実装。企業の許可が必要な操作は行わない。

## 6. 既存 Skills
Grilling は Claude 側の質問技法、Ponytail は Codex 実装時の簡素化に限定。RTK/Headroom は現在の設定を維持する。既存の導入先・版は不明なので再インストールしない。再導入する場合は docs/SOURCES.md の upstream を確認し、対象 Skill だけ選ぶ。

## 7. Git 登録
このフォルダは秘密情報を含まないテンプレート。実際の仕様・ログ・認証情報をコピーして登録しない。空のリモートリポジトリをユーザー自身が作成した後、内容を確認して以下を実行:

```sh
git init
git add README.md config templates skills scripts tests docs .gitignore
git diff --cached
git commit -m 'Add intent workflow configuration kit'
```

リモート URL を設定して自分で push する。会社のファイルや設定を個人 Git にアップロードしない。

## 8. 検証
```sh
python3 -m unittest discover -s tests -v
```

ローカルの Python テストは overlay とマニフェスト処理に限定。実際の Claude/Codex、各 OSS の接続や課金は未検証。`docs/TEST-CHECKLIST.md` に従い専用のダミーリポジトリで確認する。
