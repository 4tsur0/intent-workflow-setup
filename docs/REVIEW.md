# 独立レビュー v4
small: 明確な局所変更のみ。実動作検証。standard: intent + spec + behavior。complex: 4種類全部。API/UI変更、移植、セキュリティ、データ整合性、複数モジュール間の不変条件は complex を初期選択。分類は Claude が提案し、人間が承認。変更時は再署名。レビューの手法は Superpowers / Metaswarm に着想を得た独自の短いプロンプトであり、両OSSの完全移植ではない。

実行前に人間が direct 評価用 Codex 環境を準備する（HEADROOM.md 参照）。`review.py` は承認署名を確認して独立した codex exec を順番に実行、JSON schema による要件別判定を保存。実装ワーカーの履歴は渡さず、実際のコードと原文と仕様を参照する。実動作検証は read-only の範囲で許可される検証のみ。書き込みを要するテストは承認された別のテスト環境で実行して証拠を渡す。未検証なら UNVERIFIED。レビュアーは証拠を検証するが真実性はモデル依存。自動修正は OMX が担当。外部強制完了ゲートは未実装。

```sh
python3 ~/.config/intent-workflow/scripts/review.py --project . --direct-home /path/to/approved-direct-codex --criteria .workflow/approved/criteria.json
```
criteria.json は必須受入条件 ID と文言の辞書。承認署名に含まれる。レビュー毎に全 ID を判定し、FAIL/UNVERIFIED/欠落を非合格とする。出力は .workflow/reviews/ 以下の新規ディレクトリ。再レビューは新規 exec。CLIの成功だけでは完成としない。QA は別途実行。実際のモデル/effort/ルートをログで人間が検証。

参考: https://github.com/obra/superpowers/blob/main/skills/subagent-driven-development/task-reviewer-prompt.md ; https://github.com/dsifry/metaswarm
