# 01 | 初回導入とサブスクリプション

## 対象環境と前提

macOS（Apple Silicon/Intel）、Linux、Windows（ネイティブ/WSL2）を想定。Python管理ツールは標準ライブラリのみで動作する。Macro GUI、Agent CLI、MCP・HooksのOS別互換は実際に確認する。組織が許可していない端末/ネットワーク/ソースを使用しない。WSLは別の実行ホストであり、Windowsの管理制御を回避するために使わない。

### 既存環境の保護

現行のグローバル/プロジェクト設定、hooks、MCP、Skill一覧、公式クライアントのバージョンを人間が確認して控える。設定バックアップは秘密を含む可能性があるのでローカルの保護された領域に置き、GitやAIに渡さない。新しいrepoは既存V5から独立させる。既存のアカウント設定やプロキシをスクリプトで消去しない。

## 1. mise・管理CLI

[mise公式](https://mise.jdx.dev/getting-started.html) のOS別手順で導入。既存miseを優先する。Python 3.11以上があれば管理スクリプトは直接実行可能。

```sh
cd /absolute/path/to/agent-environment
# mise.tomlと取得元を確認してから
mise trust
mise lock
mise install --locked
mise run check
mise run doctor
mise run test
```

`mise.toml` はNode 24、Python 3.12、uv、Skills CLI 1.9.1を初期要求とする。uvのlatestは初回の解決用、固定は `mise.lock` で行う。`mise.lock`、必要なら `.mise/locks/` を実際の解決結果からコミット。複数OSの場合は使用するplatformを公式lock手順で追加。既存の言語・アプリの依存は各プロジェクトのmise設定とlock（package-lock/uv.lock/Cargo.lock等）に任せる。グローバルのmise設定を丸ごと上書きしない。

公式Claude/Codexは既にインストールしているものをまず使う。管理をmiseへ移行する場合、`config/native/mise-agent-clis.toml.example` にv5の固定値の参考がある。最新版として扱わず、公式リリース・`mise ls-remote`・対応OSを調べ、レビュー済みの正確な版で `mise use` または `[tools]` を編集する。npm lifecycleの無条件許可は禁止。Claude公式パッケージの必要なinstall処理は公式資料を確認し、限定的に承認する。公式ネイティブインストーラーのみ対応するツールはその経路を使用し、台帳/実測でバージョンを記録する。GUIアプリを無理にmiseで管理しない。

`mise run doctor` の `harness_versions` は、Claude Code、Codex、Antigravityの版を、PATHで見つかった実行ファイルに対応するパッケージ情報や導入先から読み取る。版が確認できない導入方式は `unknown`、PATHで見つからない場合は `not_found` と表示する。実機採用試験では、公式CLIの版表示と実際の設定で起動、モデル、課金経路を個別に確認する。

`mise exec -- skills --help` でSkills CLIを確認。GUI/Daemonにmise環境が自動継承されないことがあるので、各Agentの実際の実行ファイルを確認（`command -v claude`、PowerShellなら `Get-Command claude`、mise経由なら `mise which`）。Macro Harnessの起動設定で正式バイナリのパスを指定する。ログインは実行ホスト・同じ利用者で実施。

## 2. 公式3社CLI

| ハーネス | 公式導入 | 認証確認 | 初期モデル |
|---|---|---|---|
| Claude Code | [公式セットアップ](https://code.claude.com/docs/en/setup) | `claude auth status`、`claude auth login` | Opus 5.5 Medium |
| Codex | [公式repo](https://github.com/openai/codex) | `codex login`（ChatGPTを選択）/ `codex login status`（対応版） | 6.3 Astra Medium |
| Antigravity CLI | [公式Getting Started](https://antigravity.google/docs/getting-started/?tab=cli) | `agy`の公式サインイン、`agy models` | 実際に契約内で提供されるGeminiを選択 |

macOS/Linux/WSLでは各公式インストーラーのURL・内容・配布元を人間が確認してから実行。Windowsでは公式Windowsインストーラーを利用。Antigravityの公式CLI installerは `https://antigravity.google/cli/install.sh` または `install.ps1`。未検証のダウンロードスクリプトをパイプで直接実行しない。`--version` で実バージョンを記録。初回は検証用ディレクトリで起動し、ワークスペース信頼は人間が判断する。

```sh
claude --version
codex --version
agy --version
agy acp --help
agy models
```

ログイン・モデル選択・認証状況は人間が画面で確認し、トークンを抜き出さない。コマンドによる生の認証出力は公開・Git登録しない。

## 3. Subscription-only のチェック（必須）

### Claude Code

- 自分のClaudeアカウントで公式CLIにログイン。第三者サービスへのClaude OAuthの移譲や生の推論API化をしない。
- `claude --model claude-opus-5-5 --effort medium` はモデルIDが提供される場合の例。TUIの `/model`・`/effort` で有効な値を確認。ユーザー設定のトップレベルeffort指定は一部新モデルで無効となるため実際の選択を確認。
- アカウント設定で追加usage credits/extra usageの扱いを確認し、追加購入・消費を必要とする設定を有効にしない。
- **Fableは特に注意**。契約によって含まれる利用枠でなくusage creditsを消費し、非対話実行では確認ダイアログが出ない。追加料金なしと確認できるまでは対話試験も慎重にし、自動ジョブでの利用を禁止する。

### Codex

[初期設定と測定記録](qualification/codex-baseline.md)を参照。現行の[モデル比較](qualification/codex-astra.md)とv1.4第6章を確認し、[設定例](../config/native/codex.config.fragment.toml)は重複キーを避けてマージする。

- ChatGPTログインとAPIキーの課金経路は異なる。`codex login` のブラウザ認証を選ぶ。APIキー、独自provider、API base URLの設定を誤って使用していないか確認。
- `codex -m gpt-6.3-astra -c 'model_reasoning_effort="medium"'` は提供されている場合の例。UIやCLI実効設定でモデル/effortを確認。旧モデルを試す場合も同様。
- 追加購入・自動追加クレジットを利用しない。枠を超えたらそのジョブはBlocked。プランの利用枠/購入履歴を見て試験前後を記録する。

### Antigravity

- 公式 `agy` に契約アカウントでログイン。第三者UIは公式CLI/ACPをそのまま利用する。OAuthやraw model proxyは使わない。
- 設定の **AI Credit Overages = Never** を確認。公式 `agy models` の実際のslugと選択可能なthinking levelを使用。Googleアカウントによってモデル・追加課金条件が異なる。
- `agy` / `agy acp` は同じ実行ホストで利用する。SSHとデスクトップで別のサインインが選ばれる可能性があるため、Daemonと対話起動で同じ契約か確認する。

### 共通

`mise run doctor` はAPIキーやproxyに関連する環境変数の**名前だけ**を表示する。変数がないことはサブスク課金の証明にならない。`config/policy.json` は意図する方針であり課金を強制するプログラムではない。`docs/08-ACCEPTANCE.md` の直起動・Macro・Worker・Scheduledの各経路を確認する。認証/課金不明時はその経路を採用しない。企業の必須proxyや安全設定は維持する。

## 4. Plannotator、Macro Harness、Wiki

- Plannotatorの単体利用: [03-HUMAN-AND-MICRO](03-HUMAN-AND-MICRO.md)
- Orcaの導入と代替候補: [02-MACRO](02-MACRO.md)
- Global/Project Wikiの初期化: [04-WIKI](04-WIKI.md)

グローバル設定には `config/global/instructions.md` と `config/native/` の必要な項目だけを手動マージ。認証・権限・フックの全設定を置換しない。Claude Codeは最小構成で起動し、claude.aiのコネクタ・同期プラグイン・同期Skill・任意のプラグインは必要なセッションだけで有効にする（[05-TOOLS-AND-MODELS](05-TOOLS-AND-MODELS.md#claude-code-最小構成で起動し必要なときだけ追加する)）。承認を外部アプリへ転送するフック（SSH Termのstagent等）は入れない。入れ子の非対話実行が止まる原因になる（[03](03-HUMAN-AND-MICRO.md#入れ子の非対話実行と承認)）。実行環境ごとにGitの外に実パスを保持する。新規プロジェクト用スクリプトは既存ファイルを変更しない。既存の `.agent-env/.gitignore` がある場合は `local.json` と `runs/` が除外されていることをコミット前に確認。

### 新しいプロジェクトへの最小配置

配置だけならPython 3.9以上で動く [agent-project-init](../scripts/agent-project-init) を使う。初回だけ環境管理リポジトリのルートから次を実行すると、ほかのディレクトリでもコマンド名で呼び出せる。すでに登録してあれば不要。`~/.local/bin` はPATHに含める。

```sh
mkdir -p "$HOME/.local/bin"
ln -s "$PWD/scripts/agent-project-init" "$HOME/.local/bin/agent-project-init"
```

新しいプロジェクトのルートで実行する。ディレクトリを引数に指定してもよい。

```sh
agent-project-init          # 作成予定を表示
agent-project-init --apply  # 不足ファイルだけ作成し、続けて検査
agent-project-init --check  # 書き込まずに検査
```

| 構成 | プロジェクトに置くもの |
|---|---|
| 標準 | 短い `AGENTS.md`、それを参照する `CLAUDE.md`、`wiki/` の索引・設計・意思決定・教訓・履歴 |
| `--full` | 上記に加えて `AGENT-ENVIRONMENT.md`、`intents/`、`raw/`、`.agent-env/`。Git管理下のルートで使用 |

標準構成ではGlobal Wikiの参照先をグローバル指示に任せ、端末固有のパスを配布しない。既存ファイルは保持するので、独自の指示にWikiへの導線があるか確認する。既存のWikiが別の場所にある場合は索引から相対リンクで参照する。標準構成から `agent-project-init --full --apply` で追加配置できる。拡張後も既存の指示・索引は保持される。`--full --check` はGlobal参照先とGit除外も検査する。従来の `scripts/kit.py init-project` は従来どおり拡張構成を配置する。

スクリプトは環境管理リポジトリに置いたまま使う。移動やブランチ切り替えでリンク先が消えるとコマンドは使えなくなる。プロジェクト側のMarkdownはそのまま利用できる。ツールの新規インストール、コミット、外部送信、ジョブ登録は行わない。

## 5. Gitへの登録

ZIPを展開したディレクトリで実行。初回に `.gitignore` と内容をレビューし、利用者の業務情報・認証情報が含まれていないことを確認。

```sh
git init -b main
git add .
git diff --cached --stat
git diff --cached
git commit -m "Initialize self-evolving agent environment"
```

公開・pushは人間が明示的に行う。Private repo推奨。`mise.lock` やSkillロックを生成したら差分を確認して追跡する。外部ツールの設定・秘密ファイルをバックアップとしてそのまま登録しない。
