# Release Monitor (non-LLM)
人間/承認済みschedulerで環境repoを作業dirにし `python3 scripts/releases.py --network` を実行。公開tag差分のみ。初回観測と更新を区別。exit 2は部分失敗。更新候補は調査Jobへ、インストールや推論は行わない。
