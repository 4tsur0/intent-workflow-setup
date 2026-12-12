# 06 | 自己改善：更新収集・知識・実験・採用

## 初期設定

`config/jobs.json` は実行予定（全件disabled）、`jobs/` は登録する本文。Macroの実際のschedulerへ必要なものだけ人間が登録する。非LLMの公開release検知はOSのscheduler/既存CIを使える。いずれか1つのschedulerに責任を持たせ、重複起動しない。タイムゾーンAsia/Tokyo、保守ジョブの同時実行は最初1件。固定時間は運用案で、ユーザーの実際の時間割に合わせる。

| Job | 初期頻度案 | 処理 | LLM |
|---|---|---|---|
| Release Monitor | 毎日07:00 | 公開repoのrelease tag差分 | 不要 |
| Research | 火/金08:00 | 新情報の調査、候補と出典 | agy候補 |
| Global Ingest | 新資料がある場合 | 知識更新案 | Codex候補 |
| Project Learn | タスク完了時 | 証拠のある教訓 | 担当/ Codex |
| Wiki Lint | 土09:00 | 古さ・矛盾・リンク | Codex候補 |
| Harness Audit | 毎月1日10:00 | 不要な制約・設定を分析 | Claude候補 |
| Experiment | 承認された候補ごと | 同条件の対照実験 | 各公式CLI |
| Improvement Proposal | 結果がある時 | 差分・採否案 | Codex候補 |

### 決定論的な情報収集

```sh
python3 scripts/releases.py                 # allowlistの表示のみ、通信なし
python3 scripts/releases.py --network       # 明示的に公開GitHub APIを取得
```

出力JSONに変更されたtag・取得状況を表示し、`.state/releases.json` に前回結果を保存する。tokenやAPIキーを使わず、release本文を実行せず、インストールもしない。初回観測は「最新リリースが出た」の意味ではない。releaseなしのrepoは404となり得る。403/429で停止、次回に調査。エラー時に以前の成功データを消さない。exit 2は部分失敗、exit 1は処理異常。詳細情報やコミットのみの更新は公式changelog・Git履歴を手動/承認された調査agentで確認。初回実行が成功してからcron/launchd/systemd/Task Schedulerなどの人間管理スケジュールに登録し、ログをローカルに保持。最新情報を毎回LLMに調べ直させない。

実験用ジョブはMacroの公式Schedule/Botsに `jobs/research.md` 等の本文を登録する（[02-MACRO](02-MACRO.md)）。`jobs.json` の`enabled`は現状記録であり、本キットは登録・解除を自動化しない。承認済みモデル、実行host、workspace、Gitブランチ、許可範囲、実行上限、結果保存先を選ぶ。Fable等の課金が不明なモデルを非対話ジョブにしない。利用枠が少ない場合は開発優先で保守ジョブを一時停止。タイムアウトや資源上限は実際に使える量を明示し、目的を達成できない小さ過ぎる制限を避ける。上限そのものは維持する。

## 採用サイクル

1. Observe: 受入条件失敗、人間の訂正、時間、モデル、利用枠を観測。改善すべき問題を具体化。
2. Research/Learn: 公式資料と観測結果をGlobal/Project Wikiに分ける。資料と実測の違いを明記。
3. Hypothesis: 例「Grill with Docsが大規模構想の手戻りを減らす」。必要のない追加を避け、候補の削除も検討。
4. Experiment: baselineと候補を同じケース・初期状態・受入条件で比較。変更軸を1つにする。必須安全制御は両方で維持。
5. Evaluate: test oracle、人間の評価、ログ、課金画面を使い、モデル自身の自信を根拠にしない。
6. Approve: `templates/review-decision.md` に変更案・結果・副作用・復元方法を記載。Plannotator/Gitで人間が確認。
7. Apply/Reject: 採用、条件付き、棄却、追加試験を記録。採用時だけ実環境へ変更し再度チェックする。棄却結果も残す。

## 実験計画

| 変更軸 | Baseline | 候補例 | 主な指標 |
|---|---|---|---|
| Human | 通常の対話 | Orcaでの質問・Plannotatorでの試作確認 | 方向修正・判断時間・誤配送 |
| Macro | Orca（採用済み）と公式CLI単体 | Paseo/AionUi/Omnigent | 復元、Job重複、進捗正確性、設定負担 |
| Micro | 同じモデルのnative | Brainstorming/Grill/Prototype/Wayfinder/Deep Interview/Cold Read/反証/Ponytail | 受入条件、誤読、真の欠陥、保守性 |
| Knowledge | Markdown | Wiki plugin検索/learn | 出典正確性、古い情報、再調査、更新負担 |
| Tools | native出力/検索 | RTK、Headroom、MCP | 情報欠落、失敗率、時間、利用枠 |
| Model | 現行model/effort | 新版、低/高effort、異なるハーネスの比較 | 品質、時間、実利用枠、追加料金 |

モデルの変更にMicroの変更も不可避（異なるprovider）なら単独軸の因果効果を主張しない。比較対象を「provider+model+microのbundle」として別途記録し、個々の寄与は不明とする。本キットの厳格なペア集計は他軸が同一の場合だけ対象。

### 実際に比較する

`evals/cases/` に意図探索、コード互換性、知識鮮度、Macroの4つの小規模ケースがある。実タスクから機密除去したケースを追加する。原則各3ペア以上のpilot、順序を交互/ランダム化、独立した新規セッション、別worktree、固定入力。人間が前回の選択肢を学習する要件探索試験では同じケースの単純反復を過信しない。評価者に腕名を隠せる場合は隠す。実験に未使用のケースで再検証する。

`evals/run-record.template.json` をコピーして実測値を入力する。サブスク認証と追加料金なし・安全制御維持が確認できなければ `null` にし、合格としない。時間、質問数、人間の判断時間、回帰、保守工数は同じ単位で記録。トークンや利用枠は取得可能な場合のみ、比較可能なbucketと計測方法を記録する。異なるproviderのパーセント・token数を金額換算で足さない。公開ベンチマークは候補選びの参考に留める。

```sh
python3 scripts/evaluate.py evals/local-results/baseline-01.json evals/local-results/candidate-01.json
```

このツールは同一case/pair、base revision、input/acceptance hash、criterion ID、6軸の差分を検証し、適合するペアのみ集計。全必須条件PASS・回帰0・課金確認・制御維持が記録された結果をqualificationとして数える。中央値の差と候補によるqualificationの増減を出す。これは人間が入力した観測記録の集計であって、証拠の真実性や統計的有意性を保証するものではない。

## 採否の初期基準（調整可）

- 追加課金なし、権限維持、必須受入条件に違反しないことが前提。不明なら採用保留。
- Pilotで効果があり、未使用ケースでも再現、導入/保守/復元コストを上回る場合に採用。どの条件で使うかを明記。
- 品質が同等なら時間・利用枠・人間の負担・設定の少なさを比較。意味のある差の閾値は試験前に決める（例: 所要時間20%削減、ただし回帰・誤検出増なし）。すべてのタスクに一律適用しない。
- 効果がない、または既存のネイティブ機能と重複する場合は棄却。検証せず使い続けない。
- 新モデルや重大CLI更新後は関連するケースだけ再評価。全候補の再実験を毎回強制しない。

## 変更管理

候補ブランチで設定差分、mise lock、Skill lock、実験結果、Wikiを更新。公開する情報に機密がないことを確認。`templates/review-decision.md` をPlannotatorで確認。変更前のコミット/版を残す。採用後は元のworktreeの途中runを変更せず、新しいセッションから適用。rollbackは人間が旧commitと対応lock/公式設定を復元し、認証や権限を古い状態へ無断で戻さない。

Claude公式の [Unhobbling agent harnesses](https://claude.dev/blog/unhobbling-agent-harnesses/) で紹介されるprompt-audit/harness-audit（実行時の公式CLI/Skillで存在を確認）も任意の監査候補。手順そのものを強制する長いプロンプトを削る。WikiプラグインのEvolveも候補だが、外部model runnerや追加課金を確認できない場合は使わず、上記の比較実験を公式CLIから実施する。
