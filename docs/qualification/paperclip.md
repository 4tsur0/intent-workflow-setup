# Paperclip v2026.1202.0 実機試験

2026-12-06。Node 26.14.0、macOS arm64、Paperclip v2026.1202.0。npm 公式の `paperclipai` と `@paperclipai/server` の SHA-512 を照合した。インストールスクリプトを止めて一時ディレクトリに展開し、通信を遮断した macOS Seatbelt 内で CLI の版表示が成功した。サーバー試験は私用データと資格情報が届かない一時環境で行い、接続先を一時的なループバックの3ポートに限定した。[npm CLI](https://registry.npmjs.org/paperclipai/2026.1202.0)・[npm サーバー](https://registry.npmjs.org/@paperclipai%2fserver/2026.1202.0)

組み込み PostgreSQL は今回の隔離条件で初期化できなかった。同梱 `initdb` の署名はシステムの `codesign --verify` で有効と確認できた。公開SHA-256と署名を確認した Postgres.app 2.9.7 の PostgreSQL 18.7 を別プロセスとして一時領域で起動した。Paperclip は498のDBマイグレーションを適用して起動した。ヘルスAPIの `status=ok`、製品版、コミット `1ffe1fecb0d2dab06987d89069fe502842f75d9b` と、Webルートの200応答を確認した。両製品はループバックに束縛した。Paperclip の定時heartbeat、外部通知とテレメトリは停止した。HTTPアダプターには試験先のオリジンを一つだけ設定した。[Postgres.app 配布元](https://github.com/PostgresApp/PostgresApp/releases/expanded_assets/v2.9.7)・[Paperclip 固定版](https://github.com/paperclipai/paperclip/releases/tag/v2026.1202.0)

| P1・P1bの部分試験 | 実測 |
|---|---|
| 本人認証と非公開の技術案件 | `authenticated/private` で合成管理者が一回限りのCLI招待を受け、合成会社・HTTPエージェント・未割当の案件を作成。案件の core 表示が `visibility=private`、割当なし。同じ案件をセッションCookieなしで取得するとHTTP 404。 |
| 起動受付と実行の照合 | 未割当案件のwakeがHTTP 202。実行APIでは `issue_assignee_changed` で cancelled、試験用コールバック0件。同じwakeキーで再送すると別の製品run IDが返った。CPの試行・起動許可による一意性が必要。 |
| 割当によるHTTPアダプターの実行 | 割当で試験先にPaperclip run IDが届いた。割当直後の手動wakeは `skipped / issue_execution_deferred` と `executionRunId` を返した。試験先は受付のHTTP 202だけを返した時点で、Paperclip実行は `succeeded`。案件は `in_progress` のままだった。 |
| 費用の照合 | 合成費用2.1234567セントが `heartbeatRunId`・案件に結び付き、同じデータとキーで同じ費用ID、金額を変えた同じキーでHTTP 409。案件の集計は2.1234567セント。 |
| 製品プロセスの再起動 | DBを維持したままPaperclipプロセスを終了・再起動し、実行の終端状態と同じ費用IDを再取得できた。 |

固定ソースには `claude_local`、`opencode_local`、`codex_local`、`hermes_local` と `hermes_gateway` がある。Claude の `dangerouslySkipPermissions` は設定省略時にtrue。HTTPアダプターにはプライベート接続先をオリジン単位で許可する設定があり、HTTP 2xxを受けると終了コード0を返す。CPには実際の工程結果・子孫停止・費用を別に照合できる証拠が必要。[固定版のアダプター種類](https://github.com/paperclipai/paperclip/blob/1ffe1fecb0d2dab06987d89069fe502842f75d9b/packages/shared/src/constants.ts#L36-L52)・[Claude設定](https://github.com/paperclipai/paperclip/blob/1ffe1fecb0d2dab06987d89069fe502842f75d9b/packages/adapters/claude-local/src/server/execute.ts#L445-L451)・[HTTPの許可先](https://github.com/paperclipai/paperclip/blob/1ffe1fecb0d2dab06987d89069fe502842f75d9b/server/src/adapters/http/remote-fetch.ts#L7-L62)・[HTTPの結果](https://github.com/paperclipai/paperclip/blob/1ffe1fecb0d2dab06987d89069fe502842f75d9b/server/src/adapters/http/execute.ts#L22-L49)

P1・P1bの製品採用判定は `UNVERIFIED`。合成API試験は `local_trusted/private` と `authenticated/private` で行い、後者で非公開案件、コールバック、費用、再起動まで通った。Macの通常運用時の隔離、4ハーネスからの実起動、各入口でのCP許可、子孫の停止と費用不明の表示、CPとPaperclip間の再送・逆順・障害を含む試験が残る。キュー候補として残し、該当する実行経路の資格判定にこの結果を用いる。
