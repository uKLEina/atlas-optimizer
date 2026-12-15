# 開発ロードマップ

進捗状況と作業計画。設計決定事項は `DESIGN.md` を参照。

## フェーズ全体

| フェーズ | 内容 | 状態 |
|---|---|---|
| 1 | Python リファレンス実装(`pyref/`) | ✅ 完了 |
| 2 | TypeScript ソルバー + Web UI(`web/`) | ✅ 完了、GitHub Pages 公開済み |
| 3 | 木分解 Steiner DP への置換 | ✅ 完了(2026-08-15) |
| 4 | PoE2 パッシブツリー版 | 🚧 進行中(2026-12-15〜) |

## フェーズ2 マイルストーン

ロジックとUIを分離し、正しさの検証(1〜3)を UI 着手前に完了させる。
UIから作ると「動いているように見えるが正しさが不明」な状態に陥るため。

1. **足場 + highs-js スモークテスト** — ✅ 完了(2026-08-12)
   `web/` に Vite+TS+Vitest の雛形を作り、highs-js で小さいLPが解けることを確認する。
   WASMソルバーの動作が最大の技術リスクのため最優先で潰す。
   Vitest(Node)2件パス・`vite build` で WASM バンドル確認済み。
   ブラウザ(`npm run dev`)でも Optimal/目的値5 の表示を実地確認済み
2. **ロジック移植(UI無し)** — ✅ 完了(2026-08-12)
   `graph.py` → `reduction.py` → `ilp_reduced.py` → `export.py` の順に移植。
   pyref の pytest も Vitest へ移植して通す。
   `web/src/{data,solver,export}` に移植済み、Vitest 25件パス。
   highspy のプログラム的 API は LP 形式テキスト生成(`solver/lp.ts`)に置換。
   オラクル系(brute/ilp_naive)と CLI は移植対象外(照合はマイルストーン3)。
   pyref 実行結果のゴールデン3件(K=10 の 81pt 含む)で points 一致を確認済み
3. **pyref照合** — ✅ 完了(2026-08-12)
   pyref 側でランダムケース+期待解を JSON に出力し、TS側の全一致を検証する
   (fuzz ピラミッドの越境版)。これが通って初めて「TS版は正しい」とみなす。
   `pyref/crosscheck.py`(生成)+ `web/tests/crosscheck.test.ts`(照合)。
   標準 fixture(seed 0、104ケース)で全一致、別 seed 54ケースでも全一致、
   期待値改変時に失敗することも確認済み。実行は `cd web && npm run crosscheck`
4. **UI** — ✅ 完了(2026-08-12、見た目の最終確認はユーザレビュー待ち)
   canvas 描画 → 3状態クリック → 最適化実行 → PoE Planner エクスポート。
   フル描画(スプライトのアイコン/状態別フレーム/mastery/スタート装飾/グループ背景、
   接続線・軌道弧は canvas 線)+ Web Worker 自動ソルブ(300ms デバウンス+世代管理)。
   Playwright E2E で描画・クリック3状態・mastery一括・ignored表示・エクスポートを検証済み。
   起動: `cd web && npm run dev`

## フェーズ3: treewidth DP への置換 — ✅ 完了(2026-08-15)

### 動機と実測(アルゴリズム再考の結果)

グラフ実測(903ノード・1003辺):

| 観点 | 実測値 |
|---|---|
| サイクル空間次元 | 101 |
| 行き止まり(葉刈りだけで消える) | 48%(437ノード) |
| ブロック分解 | 橋469本 + 非自明ブロック33個 |
| 非自明ブロックの内訳 | 巨大1個(253ノード, rank 58)+ 残り全部 \|V\|≤11, rank≤4 |
| 巨大ブロックの treewidth 上界(min-fill) | **6** |
| 密ビルド(K=90)の縮約後 ILP | \|V\|=202, 変数≈1200 |

つまり構造は「巨大な木 + 中央の網1枚 + 豆サイクル約30個」。
現行 ILP の遅さの原因はサイズではなく、(a) フロー制約 f≤K·x の big-M で
LP緩和が K とともに緩むこと、(b) タイブレーク(フェーズ2)の LP 下界が弱いこと。

事前知識として使える構造則:
- terminal と root を分離する橋・関節点は必ず解に入る(選択の余地なし)
- Steiner 木はブロック(2連結成分)ごとに厳密に分解できる。探索が本当に必要なのは
  中央の網 + terminal を含む豆サイクルだけ
- タイブレークの選択はブロック内に閉じる(局所性)

### 決定: treewidth DP(温存していた切り札)を投入する

- 幅≤6 が実測で確定したため、木分解上の Steiner DP で厳密解が多項式時間で出る
- DP の値を **(points, ε) の辞書式ペア**にすれば、ポイント最適化とタイブレークが
  **1パスで両方とも厳密に**解ける(現行の2フェーズ ILP + ベストエフォートより強い保証)
- 計算量が terminal 数 K に依存しない → 「指定が増えるほど遅い」が構造的に消える。
  目標: 密ビルド含め <0.2 秒
- 決定的アルゴリズムなので同一入力→同一ルートが保証される(ILP の探索順依存が消える)
- HiGHS は本番経路から不要になる(ILP は照合オラクルとしてテストに残す)。
  web バンドルから WASM 3.4MB が消える

### マイルストーン

0. ✅ **共通前処理: 隣接 terminal 縮約**(DP と独立、現行 ILP にも即効)
   ノード重み Steiner では辺コストが無いため、「隣接する terminal 間の辺は使って損が
   ない」が成立し、**指定ノードの連結成分を1個のスーパーターミナルへ縮約してよい**
   (root も同性質なので root に隣接する成分は root へ融合)。厳密性は不変。
   実測効果: Map Mod Effect 16→1、クイックセット全部 68→13、密ビルド 91→35。
   縮約内部はタイブレーク対象からも消える。reduction(pyref/TS 両方)に実装し、
   通常の検証フルコース(pytest / fuzz / crosscheck)を通す
1. ✅ **pyref: 木分解**(width=7、構築0.03秒) — min-fill ヒューリスティック + 幅・正当性検証ユーティリティ
2. ✅ **pyref: 辞書式 Steiner DP**(`dp.py`)— rooted・ノード重み・除外・ignored terminal 対応
3. ✅ **pyref: fuzz ピラミッドに DP 層を追加**(累計400ケース all OK) — vs ilp_reduced で points 一致(100+ケース)、
   小ケースでは ε 目的値も厳密照合。既存 pytest 全件を DP でも通す。
   **ここが品質ゲート。通るまで次に進まない**
4. ✅ **pyref: デフォルトソルバーを DP に切替**(ILP はオラクルとして温存)、ベンチ更新
5. ✅ **TS: DP 移植**(逐語移植。crosscheck 104ケースでノード集合完全一致) — crosscheck を「pyref DP vs TS DP」に拡張。決定的になるため
   points だけでなく**ノード集合の完全一致**まで照合を格上げする
6. ✅ **web: worker を DP に差し替え**(バンドル 3.4MB→336KB、デバウンス150msへ) — highs-js を dev 依存(テスト専用)へ降格。
   プリエンプション機構・デバウンスは現状維持
7. ✅ ベンチ・実機確認・DESIGN.md / CLAUDE.md 更新(ブラウザ実測: ソルブ0.12秒)

フォールバック: ステージ3の照合が難航した場合は「ブロック分解 + 中央網のみ ILP +
局所交換タイブレーク」(中規模工事案)へ切り替える。

## フェーズ4: PoE2 パッシブツリー版 — 🚧 進行中(2026-12-15〜)

設計と実測は DESIGN.md「PoE2 パッシブツリー版」。atlas-optimizer に同居させ、
ソルバーと照合基盤を共有する(2026-12-15 ユーザ決定)。

1. ✅ **pyref: PoE2 グラフ読み込み**(`poe2.py`、submodule `vendor/poe2-skilltree-export`)
2. ✅ **pyref: 双対上昇刈り込み DP**(`dual_ascent.py` + `pruned_dp.py`)と
   多品種フロー ILP オラクル(`ilp_mcf.py`)。CLI は `--tree poe2 --class <名前>`
3. ✅ **pyref: 検証** — `fuzz_poe2.py` 100/100、`fuzz.py` に pruned_dp 層を追加して 100/100、
   pytest 59件
4. ○ **TS: `poe2` ローダー・`dualAscent`・`prunedDp` の逐語移植**、crosscheck(PoE2 版 fixture)
5. ○ **web: PoE2 ページ**(クラス選択、PoE2 ツリー描画、worker を prunedDp で)
6. ○ Atlas 側の worker も prunedDp に切り替えるか判断(約50倍速い)
7. ○ 後回し項目(アセンダンシー、Weapon Set、エクスポート)の要否をユーザと決める
