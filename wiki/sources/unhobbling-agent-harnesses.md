---
title: Unhobbling agent harnesses
status: documented
checked_at: 2026-12-09
source: https://claude.dev/blog/unhobbling-agent-harnesses/
published: 2026-12-08
---

# モデルの発展に合わせてハーネスを簡素化する

Lance MartinのClaude開発ブログ。重要なのは目標・完了基準と実際の時間/資源の制約を明確にし、不要になった手順の固定を外すこと。記事のtoy support-desk評価では冗長な再確認でコスト約23%増、全tool callレビューで約89%増、委譲強制で約55%増。これらは今回のコーディング環境の実測値ではない。

この環境では、最終的な実証、権限と承認を維持しつつ、ルーチンのAIレビューや固定役割は必要なときだけ試す。実測で効果がなくなった構造は削る。記事は単に安全制御を外すことを勧めるものではない。
