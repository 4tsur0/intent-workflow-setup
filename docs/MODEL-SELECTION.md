# モデル選定 (2026-12-03)

## 根拠
OpenAI 6.2 発表: FrontierCode 2.0 6.1 Sol 39.0%, 6.2 Sol 43.8%; SecureSWE 49.7%, 55.6%; PatchBench 71.0%, 75.6%; GDPval v2 +5.3pt. API単価は両Solとも入力$2、キャッシュ$0.10、出力$10/100万 tokens。サブスク枠の倍率とは別。

VulcanBench Frontier v4 (各セル23タスク、6.1/6.2で採点版・CLI版・時期が異なる):

| Effort | 6.1 総合 | 6.2 総合 | 6.1 品質 | 6.2 品質 | 6.1 分 | 6.2 分 | 6.1 $/task | 6.2 $/task |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| low |86.22|88.44|70.79|70.31|6.9|2.8|0.31|0.23|
| medium |86.44|88.94|70.25|71.78|10.6|4.4|0.40|0.33|
| high |88.23|88.86|73.67|71.43|10.2|5.1|0.33|0.41|
| xhigh |88.78|89.01|74.99|71.91|15.4|8.2|0.43|0.46|
| max |88.35|88.74|73.80|71.06|14.5|11.3|0.46|0.55|

6.2は全23件成功、6.1はlow 20/23、medium 22/23、high以上23/23。高努力の品質差は示唆的だが交絡があり優越を証明しない。Terminal-Bench (max) 6.2 61.5% ±2.8、6.1 60.9% ±3.0。差は誤差より小さい。独立した比較で評価の偏りを抑える。

## 配置
- 6.2 Sol High: leader/planner。Highは複雑な調整に対する保守的初期値。リーダー専用の比較ベンチはない。
- 6.2 Sol Medium: executor/debugger/researcher。通常実装。深刻な複雑性/未解決テストのみXHighへ。
- 6.2 Sol Low: explore。ファイル名、行番号、定義、参照の抽出。Lunaの直接的なリポジトリ探索比較は確認できず、枠に余裕があるため当面Solを選択。ファイル一覧や完全一致の検索は安全な決定論的ツールを使用しLLMを不要にする。意味解析へはMedium。軽量Luna Lowは探索A/B試験後に切替可能。
- 6.1 Sol High: code-reviewer。品質観点の独立レビュー。難所のみXHigh。6.2より常に優れているという意味ではない。
- Astra High: architect; XHigh: critic, Cold Readの重大案件、最終意図評価候補。Astraの各役割専用Effortベンチはない。
- Maxは既定値にしない。
- Claude Sonnet通常、難しい意思決定だけOpus。事実探索はCodex。
- 6.1 TerraはAPI単価が低いが、利用可能性・探索精度・実測速度が未確認。既定値にしない。

OMXのrole mapは全ワーカーに常に適用される保証ではない。tmux workerの実モデル/effortを確認。親CLIの -m/-c が子へ継承される場合があるので、通常起動はネイティブconfigの既定値を推奨。変更が必要な場合は公式の役割指定手順で検証。Cold ReadとQAは通常の実装履歴を共有しない。

## 自分の業務で比較する
同一の読み取り専用タスクを6.2 Sol Low、Luna Low、利用可能ならTerra Lowで各5〜10回、同じCLI/同じスナップショット/同じproxy状態で実施。正解ファイル一覧・行番号・取りこぼし・幻覚・時間・使用量を記録。必須ファイルのrecall=100%を満たす候補から速いものを選ぶ。実装も同一仕様・独立worktree・同一テストで比較。実測データはまだない。

## Sources
- https://openai.com/index/introducing-gpt-6-2-astra-sol/
- https://www.datacamp.com/blog/gpt-6-2-astra-and-sol
- https://vulcanbench.com/benchmarks/swe-v4-gpt62-sol-v331.html
- https://www.tbench.ai/?efforts=all
- https://github.com/joonlab/gpt-6.1-sol-benchmark/blob/main/README.md
- https://github.com/Yeachan-Heo/oh-my-codex/blob/main/docs/reference/omx-config-schema-routing.md

## v4 overrides (2026-12-03)
Sol low/medium/xhigh only: 6.2 Low exploration, 6.2 Medium routine work and leader, 6.2 XHigh complex leader, 6.1 XHigh spec review and maintainability-sensitive work. Astra High design, XHigh mandatory intent/adversarial reviews where selected. Claude Opus 5.5 medium. Benchmark is 23 coding tasks, not an evaluation of review accuracy. Astra Low/Medium/High/XHigh/Max combined 87.68/88.89/89.26/89.05/89.42; cost $0.52/0.67/1.00/1.30/2.42. https://vulcanbench.com/benchmarks/swe-v4-gpt62-astra-v333.html
