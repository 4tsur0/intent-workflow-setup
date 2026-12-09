# Evaluation

実行を強制するハーネスではない。試験計画は [docs/06-EVOLUTION.md](../docs/06-EVOLUTION.md)。`cases/` は固定の小規模テストセット、`run-record.template.json` は記録のひな形。

1. 比較したい軸を1つ選び、同じ入力（commit、ユーザー要求、fixture）と受入条件を固定する。各armを新規の隔離された作業コピー・新規sessionで実施。
2. 事前に `input_sha256` と `acceptance_sha256` を記録（同一内容をバイト単位でハッシュ、例 `python -c "import hashlib,pathlib; print(hashlib.sha256(pathlib.Path('task.md').read_bytes()).hexdigest())"`）。複数ファイルなら固定したmanifestをハッシュ。実際の全環境のバージョンを記録する。複数差分をセットで評価する場合は1つの軸のbundleとして明記し、個別効果とは扱わない。
3. 結果をテンプレートから `evals/local-results/` に記録。各criterionに具体的な証拠（失敗/未検証の理由も可）。サブスクと安全制御の確認ができないrunは合格扱いしない。
4. `python scripts/evaluate.py evals/local-results/baseline-01.json evals/local-results/candidate-01.json`。比較対象の全記録を引数に渡せる。`mise run eval:compare -- <files>` でも可。出力は記述統計のみ。負の差は候補が小さいことを示す。異なるトークナイザーの比較や異なるサブスク枠の足し合わせはしない。
5. 少なくとも3ペアの小規模pilot、別の未使用タスク、観測された回帰・コスト・メンテナンス負担を人間が確認。単一成功で採用しない。テンプレートの値は未検証なので置換が必要。

生ログに機密がある場合は許可された場所に保持し、Globalへは集計値と再現可能な一般知見だけ。評価の合格は自動マージや本番構成変更の許可ではない。
