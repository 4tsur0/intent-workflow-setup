# Global Wiki log

- 2026-12-09: 4層+2の初期設計と記事の知見を記録。実機テスト・比較実験は未実施。
- 2026-12-12 · [Markdown運用手順](../docs/04-WIKI.md)と検査方法を索引に追加。Project固有の情報は各Projectで管理する。
- 2026-12-12 · [モデルと委譲の選び方](models/current.md)を追加。既存の比較資料と回帰試験を参照し、作業別の選択例は仮説として記載。
- 2026-12-12 · [Claude Code・Codexの連携、最小起動、worktreeでの受け渡し](harness/claude-codex-collaboration.md)を追加。呼び出し経路、承認を転送するフックで入れ子の非対話実行が止まる問題、最小起動の設定キー、worktree間でのローカルコミットによる受け渡しを記録。小規模な実測。
- 2026-12-12 · [Claude Code・Codex相互呼び出しと最小起動の検証](verification/2026-12-12-claude-codex-routes.md)を追加。stagentの承認転送が230秒の待機の原因だったこと、連携解除後の双方向テスト、codex-plugin-ccの確認、起動時の読み込みの削減を記録。
