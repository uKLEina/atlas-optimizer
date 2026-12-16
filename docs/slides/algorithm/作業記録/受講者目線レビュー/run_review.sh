#!/bin/bash
# 計画を渡さないレビュー役（受け手1人につき1つ）を、プロジェクトの外の空のフォルダで動かす。
# レビュー役は、プロジェクトの CLAUDE.md・計画・振り返りを読めない。渡すのは人物像・問い・読む物だけ。
# 使い方: run_review.sh <人物像のフォルダ> <問いのファイル> <読む物のファイル> <出力フォルダ> [画像のフォルダ]
#   人物像のフォルダの 人物像_<名前>.md を1つずつ読み、<出力フォルダ>/review_<名前>.md に書く
#   画像のフォルダを渡すと、その中の slide-*.png を作業フォルダに写し、レビュー役に Read だけを持たせる
#   読む物が要らない段（見た目）は、空のファイルを渡す
#   モデルは環境変数 REVIEW_MODEL（既定 claude-fable-5-2）、effort は REVIEW_EFFORT（既定 high）
set -eu
P=$(realpath "$1"); Q=$(realpath "$2"); IN=$(realpath "$3"); mkdir -p "$4"; OUT=$(realpath "$4"); IMG=${5:+$(realpath "$5")}
MODEL=${REVIEW_MODEL:-claude-fable-5-2}
EFFORT=${REVIEW_EFFORT:-high}
W=$(mktemp -d)
TOOLS=""
if [ -n "$IMG" ]; then cp "$IMG"/slide-*.png "$W"/; TOOLS="Read"; fi
shopt -s nullglob
NAMES=()
for f in "$P"/人物像_*.md; do
  k=$(basename "$f" .md); k=${k#人物像_}; NAMES+=("$k")
  cat "$f" "$Q" "$IN" > "$W/prompt_$k.md"
  if [ -n "$IMG" ]; then printf '\n開く画像のファイル名（このフォルダにある物の全部）: %s\n' "$(cd "$W" && ls slide-*.png | sort -V | tr '\n' ' ')" >> "$W/prompt_$k.md"; fi
  (cd "$W" && timeout 1200 claude -p --tools "$TOOLS" --setting-sources "" --no-session-persistence --model "$MODEL" --effort "$EFFORT" < "prompt_$k.md" > "$OUT/review_$k.md" 2>&1) &
done
wait
rm -rf "$W"
[ ${#NAMES[@]} -gt 0 ] || { echo "人物像_*.md がありません: $P"; exit 1; }
for k in "${NAMES[@]}"; do [ -s "$OUT/review_$k.md" ] || echo "空: $OUT/review_$k.md"; done
