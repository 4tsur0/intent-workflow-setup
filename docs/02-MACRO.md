# 02 | 採用済みのOrcaと代替候補

2026-12-12、本人の決定により**Orcaを標準のMacro Harnessとして採用**。会話、進捗、独立セッションと判断待ちを集約する。Plannotatorは文書の注釈と差分確認に使う。直接起動した公式CLIの試験は単体の比較基準として扱う。

この端末ではOrca 1.4.308の署名と公証、CLI起動、一時環境でのヘッドレス接続・停止を確認済み。GUI、Codexへの実際の引き渡し、復元、OrchestrationとBotsは個別に[受入確認](08-ACCEPTANCE.md)する。台帳のenabledは採用範囲を表す。自動起動や定期実行の許可は含まない。

## 何を任せるか

Task/Job/Worker/Session/Workspace/Scheduleの管理。エージェントの推論内部、知識、認証を置換しない。複数のSchedulerを同時に動かさない。同一プロジェクトを並行編集させる場合は独立した作業コピーを使う。worktreeは衝突防止であってOSサンドボックスではない。

## 比較（2026-12-09資料確認、実機未検証）

| 項目 | Orca | Paseo | AionUi | Omnigent |
|---|---|---|---|---|
| 3社への接続 | 公式CLI、対応chat | Claude SDK/Codex App Server/agy ACP | 外部CLI ACP/adapter | Native CLIを選べる、SDKも別途 |
| task/worker | Orchestration、Run/Dispatch（実験的） | Agent間委譲、永続セッション | Team、共有task board | Sessions/agents、実行管理 |
| 明示モデル/effort | worker-start対応（提供される値） | providerで選択 | backendにより差 | harnessにより差 |
| 定期ジョブ | Bots/automations | Schedules、Heartbeat | 定期タスク | Scheduled Tasks |
| 作業分離 | worktree | worktree | Teamのshared folder | 設定・workspace依存 |
| 主なリスク | 実験機能が未提供の場合・既定権限 | SDKによるplugin/hook差、Daemon認証差 | 外部と内蔵agentの差・共有書込 | SDK/APIとnativeの取り違え・機能重複 |

厳格FIFOキュー、依存関係、キャンセル、永続状態、3社の機能同等性は個別テストが必要。Orcaで要件を満たせない場合に限り、Paseo、次にAionUi/Omnigentを同じテストで比較。複数を常用しない。いずれも要件を満たさなければ公式CLI＋Gitタスク記録から開始する。TAKT pureはキューが不足する場合に限り再検討。

## A. Orca（採用済み）

1. [公式repo](https://github.com/stablyai/orca) または [公式サイト](https://orca.dev/) から対象OSの正式リリースを確認して導入。初期設定で自動開始される外部連携を確認。
2. Settings → Agents: Claude/Codex/Antigravityを認識。既存CLIの正式なパスと通常の引数を指定。手動の権限設定を選ぶ。Yolo/Full accessは採用しない。別のチャット権限設定やBot単位の権限も確認。
3. Chat/BotsのLook around、Memory upkeepは初期OFF（Wikiの重複・利用枠消費を避ける）。自動課金、未承認MCP、外部コネクタを有効にしない。
4. テストrepoで各CLIを起動し、Plannotator往復、実モデルとEffort、認証、サンドボックスを確認。`orca status --json` は稼働中のOrcaに接続する。
5. Orchestrationは実験機能。公開資料ではExperimental設定を有効にする手順がある一方、パネル/切替が一時利用できないと記載されている。導入版で利用可能な場合だけ使用。使えなければOrcaの通常セッションとworktreeを利用する。非公開設定や制限を回避しない。

[Orchestration公式](https://orca.dev/docs/cli/orchestration) のCLI例（利用可能な版・Run内で人間が実行。IDとmodelは実際の値に置換）：

```sh
orca status --json
orca skills get orchestration --full
orca orchestration run-create --objective "Evaluate a disposable test task"
orca orchestration task-create --task-title "Smoke test" --spec "Read the approved test input and return evidence; no external writes."
# 対応するTask IDと実モデルを確認してから
orca orchestration worker-start --task TASK_ID --worktree current --agent codex --model MODEL_ID --effort medium
```

`current` は単一writerまたは読み取り作業だけにする。並列writerは人間が用意した別workspaceを選ぶ。自動worktree trust/setup scriptの挙動が管理要件と矛盾する場合は使わない。Antigravityの遠隔workerは公式資料で制約があるため、まずローカルで検証。旧 `run` / `run-stop` は現行で動作しないと明記されているので使わない。

ブランチとworktreeは増やしすぎない（共通指示の「Branch hygiene」）。

- 続きの作業は今のworktreeとブランチで行う。新しいブランチやworktree（CLIの `--worktree`、Orcaの `new-child` / `new-top-level` を含む）は、人が頼んだときか、並行作業が衝突するときだけ作る。
- 新しいworktreeは統合後の `main` から作る。Orcaでは `orca repo set-base-ref --repo <selector> --ref main` で既定にする（この環境repoは2026-12-12に設定済み）。
- 統合を終えたら `mise run branch:audit`（読むだけ）で、統合済みのブランチと残っているworktreeを確認する。統合済みのブランチは `git branch -d`、worktreeは `orca worktree rm` で消す。未統合のものを強制削除しない。定期実行は登録せず、統合の区切りで実行する。

Worker間で成果を受け渡すときは、worktreeごとのローカルコミットを使う。同じrepoのworktreeはGitのオブジェクトを共有しているので、あるworktreeでコミットした内容は、pushしなくても他のworktreeから `git log <branch>`、`git diff <base>...<branch>`、`git merge` / `git cherry-pick` で即座に参照できる。未コミットの変更は他のworktreeから見えない。そのため、専用のworktree/ブランチで作業するエージェントは、検証済みの区切りごとと、引き継ぎやターン終了の前に、自分が変えたファイルだけをローカルでコミットする（共通指示 `config/global/instructions.md` の「Worktree handoff」）。pushと既定ブランチへのコミットは人の承認後に行う。後続のエージェントは、`orca worktree ps` と対象ブランチの履歴を確認してから着手する。[Global Wikiの記録](../wiki/harness/claude-codex-collaboration.md)も参照。

Worker間連絡はOrcaの提供するtask/dispatch/messageを使う。短い独立レビューだけなら公式Codex pluginの委譲でもよいが、同じJobを二重登録しない。実験時には `launch.effective` 等、取得可能な実行receiptとネイティブ表示を記録する。

### Botsによる定期ジョブ

[公式Bots](https://orca.dev/docs/bots)・[security](https://orca.dev/docs/bots/security) を確認。自分だけが依頼できるBotを作り、承認済みのアカウント/モデル/権限/作業repoを指定。`config/jobs.json` のジョブを1つずつ、`jobs/` の本文を使って登録する。まず手動1回の試験。不要なlook around、memory upkeepはOFF。PCがオンライン・起動中である必要がある。GUI表示が動いても無課金・安全とは限らない。

## B. Paseo（対照候補）

[公式repo](https://github.com/getpaseo/paseo)・[公式docs](https://paseo.sh/docs/) の導入手順に従ってDaemon/クライアントを配置。

1. Settings → Providersで3社を検出し、診断レポートで実バイナリとモデル・thinking level・接続方式を確認。特に [Antigravity](https://paseo.sh/docs/supported-providers/antigravity) は `agy acp` 対応版を使用。DaemonをSSHから起動した場合、デスクトップと異なるGoogleログインが選ばれる可能性がある。公式の再ログイン手順で解決し、トークンをコピーしない。
2. 各providerの権限を通常/plan/read-onlyなど必要な範囲に設定。SDK/ACPで既存プラグイン・Hooksが失われないかを検査。サブスク認証の第三者仲介にならない経路のみ採用。問題があれば該当providerは公式CLI直接利用。
3. セッション再開、委譲、worktree、質問への応答を実機テスト。タスクキュー機能が足りるかは試験で判定。
4. [Schedules](https://paseo.sh/docs/schedules) / [CLI](https://paseo.sh/docs/schedules-cli) に従い、独立した新規セッションを作るScheduleを1件だけ登録して動作確認。Heartbeatは既存セッションを継続するため、通常の新規情報調査には使用しない。実際のCLIのhelpとモデルリストを優先。`paseo reload` は設定変更時に必要な版で使用。

## C. AionUi / Omnigent

- AionUi: [公式repo](https://github.com/iOfficeAI/AionUi) / [ACP Setup](https://github.com/iOfficeAI/AionUi/wiki/acp-setup)。内蔵AionエンジンでAPIを設定するモードではなく、公式CLIを検出するMulti-Agent Modeで試す。Team Modeは共有フォルダに複数writerがアクセスするため、必要なら別セッション/別cloneで分離。agyのTeam/定期ジョブ互換を確認する。
- Omnigent: [公式repo](https://github.com/omnigent-ai/omnigent) / [Scheduled Tasks](https://omnigent.ai/docs/build/scheduled-tasks)。公式native CLIの経路を選択する。APIキーを要求するSDKプロバイダーは本構成では使用しない。独自権限機構が既存管理設定を弱めないことを確認。

## 共通の運用

作業タスクには `templates/handoff.md` の最低限を含め、承認済みIntentのパスとリビジョン、成果物の保存先を明記する。必要な情報だけ渡し、別Workerへ全会話を転送しない。完了は結果とテスト証拠で判定する。タスク履歴の移行は、終了/停止→成果物・Intent・証拠の整理→新しいMacroへ登録。セッションDBや認証情報を他製品へコピーしない。代替候補への変更は比較結果と本人の承認に基づく。

## Orca Mobileを同じLANから使う

この端末では、通常のデスクトップが起動していないときに公式のヘッドレスサーバーを使う。PC側のプライベートIPv4だけで待ち受け、公開接続とRelay、デスクトップ操作の付与は使わない。ペアリングしたスマホは端末を操作できるため、信頼できるLANと本人の端末に限る。

1. `orca status --json` で稼働中か確認する。稼働中なら二重起動しない。
2. 停止中のMacで起動する場合は、下記の `LAN_IP` を現在のプライベートIPv4に置き換える。専用のtmuxセッションで実行する。
3. 別のターミナルで `orca pair --mobile --address LAN_IP` を実行する。同じLANのスマホでOrca Mobileの **Pair** を開き、表示されたQRを読み取る。QRやリンクは共有・コミットしない。
4. `orca pair devices` で登録を確認する。端末を紛失した場合は `orca pair revoke <id>` で解除する。

```sh
ORCA_SERVE_RUNTIME=orcad tmux -L orca-mobile-lan -f /dev/null new-session -d -s orca-mobile \
  'exec orca serve --bind LAN_IP --port 6768 --refuse-public --no-pairing'
```

停止は `tmux -L orca-mobile-lan send-keys -t orca-mobile C-c`。Macの再起動時に自動で立ち上がる設定はしていない。IP変更時は待受先を確認し、新しいアドレスで起動する。[公式のモバイル手順](https://orca.dev/docs/mobile)・[サーバーの設定](https://orca.dev/docs/remote-servers)
