# Headroom の使い分け (v4 が旧手順より優先)
推奨初期設定: Claude / Codex とも非圧縮を要する工程では Headroom を使用しない。Codex 利用枠が余るため、Codex の永続ルートは必須ではない。既存サービス停止や自動 unwrap はしない。社内必須プロキシ/セキュリティ経路は絶対に外さない。

選択肢 A: Claude の既存プロキシが原文を保持できると検証済みなら維持。Codex は human-approved native route を標準にする。独立評価は fresh セッションと memory off。B: Codex に headroom init -g codex を維持する場合、別の人間管理 CODEX_HOME を評価用に設定し、同等以上の sandbox、Hooks、PolicyApprovalGate、企業ポリシー、認証を有効化。通常のルーティングを変更せず評価用環境だけ使う。C: Headroom を両方停止（人間が公式 unwrap と復元手順を確認して行う）。圧縮による意味欠落リスク最小だが Claude の利用枠消費が増える可能性。

公式 proxy doc: https://github.com/headroomlabs-ai/headroom/blob/main/docs/content/docs/proxy.mdx
永続 init は root model_provider / openai_base_url に影響する。単に model_provider=openai を指定しても root openai_base_url が残る場合は直結ではない。wrap はプロセス限定だが embedded mode になる。`headroom unwrap codex` は global を解除する。project は公式マーカーブロックの復元を人間が行う。既存設定・履歴に影響があり得る。

評価用 direct home: 人間が別の CODEX_HOME を用意、通常と同じ承認済み認証方式でログインし、PolicyApprovalGate を含む全必須 hooks / sandbox / managed config / trust を設定して検証する。認証ファイルや設定の自動コピーはしない。環境変数、プロジェクト .codex/config.toml、OS/企業ポリシー、実際の経路も確認。review.py/qa.py は人間が設定した専用環境のみ受け入れる。direct home に `intent-review-route.json` を人間が作成: {"approved_native_route":true,"equivalent_controls_verified":true,"no_shared_memory_verified":true}。これは人間の確認記録であり機械的保証ではない。専用 home と記録をエージェントから保護。必要な企業プロキシを除去しない。API キーが存在する場合は停止。設定内に Headroom の経路が残る場合も停止（保守的検査）。QA backend が CODEX_HOME を尊重するか実測するまで QA は本番運用不可。

Cold Read: spec だけを人間が隔離した作業ディレクトリに置き、新規 read-only codex exec を2回。元の要求は比較者だけに渡す。AGENTS.md/メモリ/履歴や圧縮 hook が混入しないよう確認。自動起動は未実装。レビュー用 home を使うが通常の project 内ではなく隔離 cwd。Ouroboros QA は direct home から起動し、既存の Ouroboros 設定の backend=codex と permission_mode=default を確認。プロキシ利用が必要なら人間が無圧縮・メモリ無しの経路を検証して別運用する。本キットは自動で経路を迂回しない。
