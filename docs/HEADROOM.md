# Headroom 既存proxy・永続ルート

既に稼働しているproxyを再利用する。新規起動や停止、認証経路の変更を勝手に行わない。業務データのproxy通過は会社の承認が前提。

1. `headroom doctor --port 8787` で既存サービスのポート・健全性を確認（8787は例。Desktopは異なる場合あり）。`headroom init --help` で対応版確認。
2. 人間が `python3 scripts/headroom_route.py --scope global --port 8787` で確認、`--apply` を追加して既存設定のバックアップ後に公式 `headroom init -g --port 8787 codex` を実行。Claudeにも永続化が必要なら `--target claude` を指定。既存Claudeルートは変更不要ならそのまま。
3. プロジェクト限定のときのみ `--scope project --project /path/to/project`。信頼済みプロジェクトに限定。通常はグローバルだけで十分。両方を無条件に登録しない。
4. `headroom doctor --port 8787`、Codex `/hooks`、既存認証・権限設定・providerブロックを確認。新規の非機密タスクで実際のproxy利用と課金経路を確認。古いセッションの履歴やprovider tagが変化する可能性があるので、事前に状態をバックアップする。公式initはSessionStart hookを追加する。Windowsでは既存proxyが起動していないと接続できない。
5. `omc` と `omx` を通常どおり起動。二重wrapしない。設定に保存されたルートを使用するため、CLIの一時overrideだけに頼らない。handoffのモデル指定引数は埋め込みモードを招く可能性があるが、providerを変更するものではない。共有serverと子へのモデル継承は実機で確認。

## Proxy側の保護
`config/global/headroom.env.example` を既存サービスの設定に人間がマージし、必要なら計画的に再起動する。クライアントでexportするだけでは既存proxyの設定は変わらない。cacheモード、memory injection disabled、model router off、重要なtool出力除外。除外は完全な非圧縮を保証しない。Cold Read/QA/承認は、会社が許可した経路内で検証済みpassthrough（no-optimize/no-cache、memoryなし）を使用するか、承認された別セッションを利用する。経路を検証できないなら停止。自動切替や拒否後の別経路再試行はしない。既存proxyが圧縮モードの場合、独立評価用の完全分離をこのキットが自動強制するわけではない。

## Undo
グローバルCodexルート: `headroom unwrap codex`（SessionStart hookは残るため人間が確認）。プロジェクト: 公式のHeadroom init provider blockを確認し、バックアップと比較して復元。他ツールのHooksは削除しない。公式の履歴復旧案内も確認する。

## Sources
- https://docs.headroomlabs.ai/docs/proxy
- https://docs.headroomlabs.ai/docs/configuration
- https://docs.headroomlabs.ai/docs/limitations
- https://github.com/headroomlabs-ai/headroom/blob/main/headroom/cli/init.py
- https://github.com/headroomlabs-ai/headroom/blob/main/headroom/cli/doctor.py
