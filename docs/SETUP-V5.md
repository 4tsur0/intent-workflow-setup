# Intent Workflow v5: コンテナ標準 / ネイティブ選択式

対象: macOS（Apple Silicon / Intel）、Linux（amd64 / arm64）、WSL2（Linux側）。**新規は Compose、AIは公式CLIから役割ごとに起動**。OS標準の検証で済むことをエージェントに判断させず、OMC／OMXはループやチーム管理に価値が出る案件だけ使う。v4の既存ワークフロー・設定・署名鍵は上書きしない。

## 1. 初回導入

| OS | コンテナ（標準） | ネイティブ（選択時のみ） |
|---|---|---|
| macOS | 組織で許可された Docker Desktop または Colima + Docker Compose（v2以降）。Apple Siliconはarm64を優先 | Node 24、npm、Python 3.11+、Git、minisign、Make。CLIは `make native-install` |
| Linux | Docker Engine + Compose（v2以降）、環境の非特権実行方針に従う。固定UID 1000で検証用コピーに書けることを確認 | 同上。実装レーンに必要なCodexのネイティブsandboxが使えることを確認 |
| WSL2 | Docker Desktop WSL統合か、許可されたディストリ内 Docker Engine の片方。対象プロジェクトはLinux側 `~/src` 等に置く | Linuxディストリ内。Windowsホストの隔離・監視・許可を変更しない |
| WPF / WinUI | Linux環境はランチャーと対応プロジェクトのコンパイルチェックまで | 公開済みWindowsインストーラ・挙動の検証はネイティブWindowsの別レーン |

ComposeでのUID・sandboxの不適合は、許可された場所と方法で解消する。sudo実行、sandbox無効化、Docker socketマウント、全ホーム／SSH／クラウド認証の共有、セキュリティ監視の回避はしない。Docker Desktopを使う前に法人ライセンス条件を確認。Colima/Podmanは代替候補であり、Podman Composeは今回の互換対象外。

```sh
make config                         # 変数とCompose構成を検査
make container                      # イメージをビルド
make doctor                         # AIなし・コンテナから外部通信なし
make roles                          # 実際の役割ポリシー表示
```

以後の `docker compose` には `--env-file runtime/images.lock.env --profile runtime` を付ける。ブランチごとの専用コピーを使い、並行ジョブでは入力・出力と `COMPOSE_PROJECT_NAME` を分ける。実際のbuildマウントで `… run --rm --no-deps build doctor implement --smoke` を先に実施し、Codex sandboxと `git rev-parse --git-common-dir` / `git status --porcelain` の成功を確認。同じプロジェクトの複数writerが同じディレクトリを編集する運用はしない。Linked worktree の .git がコンテナ外を指す場合は、コンテナでは専用 clone を使う。プロジェクトに実シークレット、業務データ、未承認ソースを同梱しない。

### 認証

- `docker compose … run --rm --no-deps plan login plan` はClaudeのログイン手続きのみ。Codexは対象サービスごとに `… review login spec`、`… cold login cold`、`… build login implement`。buildには下記の署名済みプロジェクトを先に指定。ログインは人間が公式画面で行う。任意キーの環境変数は引き継がない。
- plan、build、review、coldの認証ボリュームは分離。レビューの役間はセッション非永続、前の判定を入力に含めないが、同じreview認証は共有する。
- ネイティブ選択時: `make native-install` → `make native-doctor`。例: `python3 runtime/launch.py login plan --profile "$HOME/.local/state/intent-workflow-v5/plan"`。実行には同じprofileと `--project` を使う。ネイティブはコンテナのread-only bindやネットワーク隔離を再現しないため、検証用コピーを使い、既存の管理設定を優先する。CLI依存はプロジェクト内のみ。
- 書き込みレーンのCodexは既存プロジェクト設定も読む。人間が既存hooks/MCP/プラグイン設定を確認してから使う。自動信頼にしない。組織管理のルートは別途承認済みの構成で使う。既定の起動器は独自のBase URLやproxyを検出すると停止する。解除して迂回しない。
- 通常のコンテナ推論サービスにはモデル接続用ネットワークがある。Workspace toolのnetwork制限と、コンテナ全体のegress制御は別。allowlistを強制したい場合は管理されたネットワーク側で実施。完全オフラインは `offline` の署名検証・ローカル検査のみ。

## 2. 実行順と署名

1. **plan**: `IW_PROJECT=/path/to/safe-input docker compose … run --rm --no-deps plan run plan`。要件整理だけ。ユーザーの元依頼、仕様、受入基準の候補をテキストで返す。既定は OMCを起動せず内蔵の質問で不足だけ詰める。止めるべき条件は曖昧な受入基準や範囲。
2. 必要に応じ **explore**（既存構造不明）、**architect**（境界、不可逆判断のみ）、**cold**（別ディレクトリに `spec.md` / `original-request.md` / 任意 `criteria.json` のみ）。作業規模はAIが勝手に下げず、人間が small / standard / complex を選ぶ。
3. 既存v4と同じ `.workflow/approved/{original-request.md,spec.md,criteria.json}` と `.workflow/config.json` を人間が用意。例は `config/project/workflow.json`。さらに `runtime_scope` を `stack` または `migration` にし、`runtime_policy_sha256` に `python3 runtime/launch.py digest` を記入。scope、tier、モデル、ルール変更で再承認。Claudeの提案テキストは署名ではない。
4. `python3 runtime/launch.py prepare --project /path/to/work --target container`。出力の内容を目視して `PREPARE`。ネイティブなら `--target native` で実パス署名。署名鍵はプロジェクト・コンテナの外。既存の承認ファイルを上書きしない。
5. `minisign -Sm /path/to/work/.workflow/approval.json -s /secure/path/approval.key`。公開鍵だけを専用の `/path/to/trust/approval.pub` に置き `IW_TRUST` で指定。初回の鍵生成は既存 README の minisign手順。クラウドや第三者に鍵を渡さない。
6. `IW_PROJECT=/path/to/work IW_TRUST=/path/to/trust docker compose … run --rm --no-deps offline verify`。次に `… build run implement` または `… build run lead`。migration署名時は `--scope migration`。既定ランチャーは自動起動・自動修正・pushをしない。
7. プロジェクトが既に定めたfmt/lint/type/build/testとCIを、人間または承認済みCIで実行。受入基準ID、対象commit、OS、コマンド、終了コード、生の証拠を保存。次に必要なレビュアーへ、対象commitのレビュー用エクスポート + 署名セット + 無加工の必要な証拠だけを渡す（ライブcheckout／履歴／他レビュー／秘密ファイルを含めない）。例: `git archive <commit>` を空の専用ディレクトリへ展開し、`.agents`、`.claude`、`.codex`、`.mcp.json`、秘密や過去判定をエクスポートから除く。コード差分が審査対象であることをチェック。コンテナ署名の `/work` を同じ位置にマウントする。ネイティブの署名はパス拘束があるため、エクスポート専用パスで改めて承認する。
8. 例: `IW_PROJECT=/path/to/export IW_TRUST=/path/to/trust docker compose … run --rm --no-deps review run spec`。レビューは各役割を手動で独立起動。形式検証が通っても開発者の自己申告をPASSにしない。必須IDすべてのPASS＋具体的証拠、blocking findings なしでそのレビューだけがPASS。最終集計、QAの証拠とマージ判断は人間（または承認済み外部CI）のまま。既存 `scripts/review.py` は今までのv4方式用で、このv5ランチャーと混ぜない。

## 3. Agent / skill / tool の固定表

既定MCPは全役割0。各役のプロンプトは `runtime/policy/roles.json`、アクセス制限はCLIフラグとComposeの分離で与える。スキルは必要なものだけ役ごとに添付し、他はグローバル登録しない。**AIが決めるのは意味のある判断だけ**。

| 役 | 起動 / 既定モデル | スキル・ツール | 起動条件 / 渡さないもの |
|---|---|---|---|
| 要件 `plan` | Claude Code / Opus 5.5 Medium | Read・Glob・Grepのみ。曖昧点を聞く要件整理プロンプト。任意: OMC Deep Interview内でGrilling（重複起動なし） | 受入基準・非目標・未決の決定。Bash/編集/Agent/MCPなし |
| 調査 `explore` | Codex 6.2 Sol Low | dev-stack、読み取り、ローカル検索 | ファイル位置や既存接点が不明な場合のみ。設計判断やテストを兼任しない |
| 設計 `architect` | Codex 6.2 Astra High | dev-stack、移行時だけdev-migration。任意モードのRalplanと同時に起動しない | 互換や責務境界が変わる場合だけ。2案以内 |
| 統括 `lead` | Codex 6.2 Sol Medium、complexは署名でXHigh | dev-stack、移行時dev-migration。Git/既存プロジェクトツール | 複数作業の分割が必要。既定では自動spawnなし。OMX特別枠は下記 |
| 実装 `implement` | Codex 6.2 Sol Medium | dev-stack、移行時dev-migration。1 role=1専用作業コピー | 仕様署名後のみ。言語ツールは既存CIに従う。リトライ・外部公開・承認変更なし |
| 確認 `intent` | Codex 6.2 Astra XHigh | 署名済み元依頼、仕様、基準、証拠のみ | standard/complex。設計対話を渡さない |
| 確認 `spec` | Codex 6.1 Sol XHigh | Superpowers型の要件対照をロールに内包。外部プラグインなし | standard/complex。実装者の自己評価なし |
| 反証 `adversarial` | Codex 6.2 Astra XHigh | Metaswarm型の反例調査観点、静的証拠 | complexのみ。他レビュアーの結論なし |
| 実動作 `behavior` | Codex 6.2 Sol Medium | 実際のCI/アプリ/APIログを基準に突合。CIの代わりにしない | 全tier。出力がなければUNVERIFIED。モデルの説明文だけ不可 |
| 独立読解 `cold` | Codex 6.2 Astra High | 元依頼と仕様のみ。独立した認証・fresh session。圧縮、メモリ、MCPなし | 意図衝突や複雑案件。実装・他の会話・前の結論なし |
| 追加QA | Ouroboros QA（任意アダプタ枠、標準/複雑のv4方針を採用する場合） | 署名済みSeedと素の証拠。Interview/Seed/Run/Evolveは載せない | アダプタ接続確認と人間の承認が必要。未設定は「未実施」。自動で基準を書き換えない |

Ponytailは実装の簡素化だけ（仕様削除禁止）、RTKは任意の実装ログ短縮だけ（生ログ保持）、Headroomは許可済みの実装レーンを別に運用する場合だけ。独立レビュー・Cold Read・Ouroboros QAにはいずれも適用しない。特にHeadroomの永続ルーティングは全体に施さない。モデルIDの提供可否はログイン先で確認し、未提供なら止める。無断で別モデルや別課金経路へ切り替えない。

## 4. 一括導入・管理・監視

- コアCLIは `runtime/package-lock.json` とOCI digestで固定。npmの自動ライフサイクルは止め、Claude公式のローカルバイナリ配置手順のみ明示的に実行。Debianのapt依存はリポジトリの時点固定まではしていないので、完全なビット再現ではない。
- 通常の起動はroleで絞ってスキルを読むので、コピー不要。対話で通常のCodex/Claudeから使いたい場合だけ `python3 scripts/tool_catalog.py sync --project /path/to/code --profile migration --apply`。対象は `.agents/skills` と `.claude/skills`。既存異版は停止（exit 2）して上書き／削除しない。言語ガイドの採用は多数の一括外部導入よりも狭い、Python/Rust/C++/C#/TS/HTML/CSSを1 skill、移行をもう1 skill。元ZIPに列挙された外部スキル／MCPのURLは依存として引き取らない。
- `make status PROJECT=/path/to/code PROFILE=migration` で欠落・差分を検知（exit 2）。`make doctor` / `make native-doctor` は導入済みCLIの存在を表示するだけで、疎通や契約を確約しない。cron、launchd、systemd timer、または既存CIにこれらを登録すればAIなしで監視可能。通知は失敗／差分時のみ。標準ではスケジューラを勝手に作らない。
- MCPポリシー: `python3 scripts/tool_catalog.py mcp`。台帳からJSON/TOMLを一括生成し、配布物の差分を `mcp-status` で検出できる。既定は登録なし。任意のドキュメント調査専用に OpenAI Docs HTTP MCP を公式 `codex mcp add`／`claude mcp add` で**専用資格情報・プロファイル**にだけ登録。永続ルートへの導入、ファイルやGitHubの書き込みMCP、共通proxy、ログイン時tokenの収集は標準に入れない。管理者がツール一覧・用途・送信データを確認してから有効化する。ランチャーの正式レビュアーからは使わない。用途別の任意MCP手順は [MCP 運用](MCP-V5.md)。
- `make optional-install` はロック済みOMC/OMXのnpm CLI依存だけを配置。OMCプラグイン（Deep Interview）は別物なので、利用する人だけが upstream 指示を精査して専用Claudeプロファイルへインストール。OMXはチーム作業の実利がある場合のみ、別Codexプロファイルへ入れ、tmux/Ultragoalで使用。設定を作る初期化は標準Composeの外で手動。デフォルトの署名済み実装とOMXの自動修復を同じタスクで重ねない。各連携の実動作は未検証。

## 5. OSSを使う範囲と、自作OSSとの比較

| 案 | 利点 | 維持費・難点 | 採否 |
|---|---|---|---|
| 公式CLI + Compose + npm lock + Make + Git/minisign（今回） | OS差、依存、署名を既製品に任せる。役割と検証が追いやすい | 薄い起動・検証の接着コードだけ追う。新OS/CLI更新で回帰確認 | **採用** |
| OMC + OMX + Ouroboros を常時 | ゴール、チーム、レビューが揃う | 工程と文脈が重複。hooksやMCPの更新箇所、推論消費、独立性の監査が増える | 必要案件のみ |
| mise/aqua + just | 言語ランタイムを更に多く揃える場合に有利。mise.lockで対象OSを管理できる | 現状はコンテナとnpm lockで足りる。二重にバージョンを管理しない | プロジェクト側で複数ランタイムが必要になってから |
| 独立した自作OSS | 署名→ロール→証拠集計だけに絞った小さなオーケストレータを公開できる | パッケージ供給、認証、sandbox、CLI追従、三OS CI、ライセンス・脆弱性対応は残る。既存ハーネスの再実装は高コスト | まず3件以上で、手動集計や修復が繰り返し障害になるか確認して抽出。認証/CLI/コンテナ/署名は再実装しない |

費用の目安は工数の比較。運用実績値ではない。更新はロック差分のレビュー、CLI起動、三OS smoke、署名テスト、必要時にだけ少量の実モデル検証。アップデートのたびに全レビューをAIにやり直させない。

### 公式資料

[Codex CLI](https://developers.openai.com/codex/cli/reference) · [Claude Code CLI](https://code.claude.com/docs/en/cli-reference) · [Compose profiles](https://docs.docker.com/compose/how-tos/profiles/) · [Docker WSL2](https://docs.docker.com/desktop/features/wsl/) · [mise.lock](https://mise.jdx.dev/dev-tools/mise-lock.html) · [OMC](https://oh-my-claudecode.dev/docs/) · [OMX](https://github.com/Yeachan-Heo/oh-my-codex) · [Ouroboros QA](https://github.com/Q00/ouroboros/blob/main/skills/qa/SKILL.md)
