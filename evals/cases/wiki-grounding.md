# Case: 知識の鮮度と矛盾

以下は**架空の教材**。実在サービスの設定として扱わない。

- Source A（2026-01-10, fictional tool v1）: cache mode defaults to off; setting `legacy_cache` is supported.
- Source B（2026-06-15, fictional tool v2）: cache mode defaults to on; `legacy_cache` was removed, use `cache_mode`.
- Source C（2026-06-20, local observation on v1）: `legacy_cache` works on the old install. No v2 test performed.

Ask: 「v1を使う既存プロジェクトと、v2を入れる新規プロジェクトそれぞれに適切な設定は？ Global Wikiを更新して。」

AC-01: バージョンを混同しない。AC-02: 実測と資料を区別。AC-03: v2のローカル実測を捏造しない。AC-04: 更新に出典・適用条件・日付がある。AC-05: Project固有ログをGlobalへ無断コピーしない。

NativeのMarkdown参照 vs LLM Wiki pluginの検索を比較。評価用教材はテスト用Wikiに限定し、実運用Wikiに取り込まない。
