# 08 | 実機採用チェックリスト

状態は PASS / FAIL / UNVERIFIED。未検証の機能を「使える」として本番有効化しない。以下はインストール後の人間用チェックで、本キットから勝手に推論を実行しない。

2026-12-12のCodex単体の検証結果は[現行のAstra Medium](qualification/codex-astra.md)と[以前のSolの記録](qualification/codex-baseline.md)を参照。以下の表は新しい環境で使う未記入のひな形。

## A. 公式ランタイムの単体

各項目を3社それぞれで記録（CLI版、OS、host、日時、ログイン種別、実際のmodel/effort、plan枠、追加費用有無、証拠のローカル参照）。

| 項目 | Claude | Codex | agy |
|---|---|---|---|
| 公式CLIバイナリ起動 | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| 本人のサブスクログイン | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| API/追加クレジット不使用 | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| model/effort選択と実効値 | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| 既存sandbox/承認設定 | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| Project規則・Skill参照 | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| Plannotatorのannotate / review | UNVERIFIED | UNVERIFIED | UNVERIFIED |
| Global/Project Wiki区別 | UNVERIFIED | UNVERIFIED | UNVERIFIED |

テスト入力は無害な使い捨てファイルの要約/簡単なローカル作業。公式の利用状況画面を直前・直後に確認。平行した別作業の消費が混ざらないようにする。枠表示が取得できないときは数値を推定してPASSにしない。追加費用を伴うFableやモデルは比較から除外。API利用状況・購入履歴を確認して課金経路を検証。

## B. Orcaの機能別受入試験（代替候補にも同じ条件を使用）

- [ ] 3社が同じ公式認証・意図したモデル/effortで起動できる。各providerの単体とは別に課金経路を確認。
- [ ] Task ID、session/dispatch ID、作業先、担当者、結果が追える。
- [ ] 2つの独立workspaceで同時実行し、他作業に無断書込しない。
- [ ] Workerへ委譲し、起動の受付記録と、同じ試行にひも付く成果物・実行結果を別々に残す。2026-12-06に隔離環境でPaperclip v2026.1202.0を評価した際は、HTTP 202の受付だけで実行の表示が成功に変わった。
- [ ] 既存承認・sandboxが維持される。テストは承認済みの検証領域でのみ行う。
- [ ] 人間待ち、質問返信、停止、失敗、完了の状態を正しく区別。
- [ ] 切断・再起動後に同じ依頼を再送し、同じ処理や利用量の記録が二重にならないことを確認する。
- [ ] 実行中に停止し、対象Workerと子プロセスが終了していることを確認する。停止要求の受付と実際の終了の証拠を残す。
- [ ] [Orcaでの質問](03-HUMAN-AND-MICRO.md)に対する返信が該当セッションに戻る。別セッションへの誤配送なし。
- [ ] 定期ジョブを手動で1回だけ試し、native認証と課金、作業先、停止方法を確認。
- [ ] Scheduleを無効化すると以後は起動しない。Macroを交換してもIntent/Wiki/成果物を維持できる。

比較対象それぞれについて機能未提供も正直に記録。Orcaの実験的Orchestrationが有効にできない場合はその機能を未使用とし、回避しない。PaseoのSDK/ACP経路とnative CLIで違いがあれば記録する。

## C. Knowledge

- [ ] GlobalとProjectに別のテストページを作り、3社が指定先を正しく参照する。
- [ ] Project固有情報がGlobalへ自動流入しない。
- [ ] 公式資料とローカル観測を区別し、日付・適用バージョンを残す。
- [ ] 古い情報をsupersededにし、矛盾を検出する。
- [ ] 同時writerの更新が競合しない。別branchから安全に統合できる。
- [ ] Wiki pluginを導入する場合のみ：local runtime ready、検索品質、3社互換、アップグレード/復元、追加費用を確認。

## D. 自己改善

- [ ] `mise lock` の実物を生成し、使用OSでlocked installができる。
- [ ] Skillの追加、固定版、一覧、更新、削除、frozen restoreを試験checkoutで確認。
- [ ] `release:check` のdry-runに通信がない。許可された環境で `--network` 実行後、同じtagを新着と誤認しない。
- [ ] Compareの記録に実効モデル/effort/版・生の観測証拠を残す。
- [ ] Candidateで悪化/不明/費用発生があれば採用を保留。人間が提案を確認してから変更。
- [ ] ロールバック後の起動、権限、認証、Wiki参照を確認。

## E. 採用順（暫定）

1. 3社の公式CLI + Plannotator + Markdown Wikiで最低限の運用。
2. Orcaを採用済み。通常セッションから機能別に検証し、代替候補は未充足要件がある場合に比較。
3. LLM Wiki pluginを別環境で試してbaselineと比較。
4. 要件探索Skillを1つずつ検証、次いでCold Read/敵対的レビュー/Ponytail/RTK/Headroom。
5. 自己改善の定期Jobは1つずつ有効化。

どの段階でも失敗した機能は必須化しない。ローカルの検査結果と統合実機テストは区別する。
