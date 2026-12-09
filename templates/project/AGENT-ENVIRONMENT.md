# Project agent environment

- Project Wiki: `wiki/index.md`。Global Wikiの実パスは `.agent-env/local.json` に記録されている（ローカルのみ）。許可された場所から必要なページだけ参照する。
- `intents/` に重要な要求、承認された意思決定、受入条件を保管。実装方法は必要なときだけ固定する。人間が承認した内容を無断変更しない。
- Plannotatorを提案・選択肢・試作・差分の確認に利用。実装開始/公開に必要な承認は通常の権限・安全設定に従う。
- Claude Code、Codex、Antigravityの公式認証で作業。APIへの無断切替、認証共有、セキュリティ制御回避は禁止。
- Projectの知見を証拠付きで更新する。Globalへ昇格する内容は一般化・機密除去し、承認を得る。
- このファイルは既存のプロジェクト規則を置換しない。
