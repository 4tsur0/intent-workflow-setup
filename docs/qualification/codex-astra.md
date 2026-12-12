# Codexの第一候補とEffort比較

2026-12-12 JST ｜ 対象はCodex CLI 0.177.1 ｜ [モデル台帳](../../config/models.json)

**通常はGPT-6.3 Astra Mediumを使う。** 日々のコード修正、調査、実装を一つの設定で始められるよう、コーディングの正確さと完了までの時間を優先した。本人が切り替えを承認し、ユーザー設定と[配布例](../../config/native/codex.config.fragment.toml)を更新済み。Solの既存試験は[以前の測定記録](codex-baseline.md)として残す。

運用時は[仕事に応じた選択例](../../wiki/models/current.md)を参照する。以下は初期選定の根拠で、全タスクの担当を固定するものではない。

## 第三者による測定

[ModelDialのAstra](https://modeldial.com/en/models/gpt-6.3-astra?axis=overall&config=gpt-6.3-astra~xhigh)・[Sol 6.2](https://modeldial.com/en/models/gpt-6.2-sol?axis=overall&config=gpt-6.2-sol~high)・[Sol 6.1](https://modeldial.com/en/models/gpt-6.1-sol?axis=overall&config=gpt-6.1-sol~xhigh)のコーディング総合点と評価全体の時間を比較した。[Codex Radar](https://codexradar.com/en/?station=codex)は5課題の合計点と実行時間。時間は各評価全体を分単位で丸めた値。課題・評価時点・採点尺度が異なるので、列をまたいだ合算や総合順位づけは行わない。空欄は掲載値を確認できなかった条件。

| モデル | 設定 | ModelDial 総合 | 分 | Radar /150 | 分 |
|---|---|---:|---:|---:|---:|
| 6.3 Astra | Low | 70.6 | 52 | 133.25 | 10.2 |
| 6.3 Astra | **Medium** | **74.2** | **55** | **133.11** | **15.3** |
| 6.3 Astra | High | 74.7 | 112 | 140.34 | 32.7 |
| 6.3 Astra | XHigh | 75.2 | 86 | 139.65 | 55.5 |
| 6.3 Astra | Max | 74.8 | 83 | 138.75 | 66.1 |
| 6.3 Astra | Ultra | — | — | 140.10 | 53.1 |
| 6.3 Astra | Persistent | — | — | 147.51 | 116.4 |
| 6.2 Sol | Low | 58.8 | 77 | 128.26 | 8.8 |
| 6.2 Sol | Medium | 63.6 | 109 | 134.25 | 22.3 |
| 6.2 Sol | XHigh | 64.6 | 163 | 138.75 | 36.9 |
| 6.1 Sol | XHigh | 58.6 | 147 | 134.19 | 39.9 |

### 選択の理由

- 同じMediumで比較するとAstraはModelDialでSol 6.2より10.6点高い。Radarでは1.14点低いものの、約7分早く完了している。小標本の差に統計的な優劣を付けない。
- AstraのLowからMediumへ上げると、ModelDialで約3分の追加で3.6点伸びる。XHighはMediumを1点上回るが約31分長い。RadarではHighがMediumを7.23点上回り、時間は約2.1倍。複雑な依存関係や原因の切り分けに行き詰まったときはHighを先に比較する。
- Maxは[Vals AI](https://www.vals.ai/models/openai_gpt-6.3-astra)のVals Indexで71.74%。異なる業務を含むため、日常の実装でMaxを選ぶ根拠には使わない。[Artificial Analysis](https://artificialanalysis.ai/articles/gpt-6-3-astra-new-number-two-intelligence)ではCodexのFrontierCode-AA 2.0でPersistentが48、Maxが45。長時間作業の候補として、時間上限と中止条件を決めて扱う。
- [OpenAI発表](https://openai.com/index/introducing-gpt-6-3-astra/)は提供元の評価。CLIのモデル一覧ではLow、Medium、High、XHigh、Maxに加えて、自動委譲を伴うUltraと長時間作業のPersistentが選択可能だった。後二者では子の利用量や実行時間も含め、単独の推論量と区別する。
- サブスクの実際の残量は公式の利用状況で確認する。[公式価格資料](https://learn.chatgpt.com/docs/pricing?codex-pricing-plans=individual)のAPI相当額や他プランのメッセージ目安を本人の消費量に換算しない。利用枠重視の比較対照には6.2 Sol Mediumを残す。自動切替は行わない。

## 手元の検証

公式app-serverの設定読取と新規の読み取り専用セッションで `gpt-6.3-astra`、`medium`、OpenAI providerを確認した。[従来と同じコード修正課題](../../evals/cases/coding-regression/task.md)を一度実行し、返された関数を確認後、別の判定テストで6件合格。Sol Mediumも以前6件合格しており、この課題では差を区別できない。全11条件の実機比較、長時間作業、Orca経由の上書きは未検証。

次の比較では同じ入力、権限、合格条件でAstra MediumとSol Mediumを3ペア以上試す。品質、再試行、完了時間、親子を含む入力・出力、利用枠を残す。旧実測のキャッシュ率や順位を新モデルに移さない。
