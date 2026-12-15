# atlasopt — Python リファレンス実装

Atlas Tree ポイント配分最適化ツールのリファレンス実装。プロダクション実装
(TypeScript + highs-js)の照合オラクルとして機能する。設計の経緯・決定事項は
リポジトリ直下の `DESIGN.md` を参照。

## セットアップ

リポジトリ直下の仮想環境を使う:

```sh
uv pip install --python .venv/bin/python -e pyref/ pytest
```

## 使い方

```sh
# 最適化(ノードIDまたは完全一致の名前で指定)
python -m atlasopt solve --terminals "Apex Predators,57163" --exclude 35180

# ベンチマーク再現
python -m atlasopt bench
```

`solve` は配置ノード一覧・ポイント数・PoE Planner インポートURLを出力する。

## 検証

```sh
cd pyref
python -m pytest             # ユニットテスト
python fuzz.py --cases 100   # 乱数照合(照合ピラミッド、プロセス並列で~2分)
```

fuzz は4層の tier で `ilp_reduced` を検証し、さらに**全 tier で木分解 DP(`dp.py`、
採用ソルバー)も解いて一致を照合**する(large では タイブレーク重み付きの
ポイント不変も確認):

| tier | 内容 |
|---|---|
| ball | 小部分グラフ上で 全列挙 vs Dreyfus-Wagner vs reduced vs dp の一致 |
| dw | 全グラフ・terminal 1〜7 で DW vs reduced vs dp(最適値・無視リスト) |
| naive | terminal 8〜12 で素朴ILP(証明付き)vs reduced vs dp |
| large | terminal 15〜60。妥当性検証+不変量+素朴ILPの上下界区間+dp照合 |

## TS版との照合(crosscheck)

`crosscheck.py` は fuzz と同じ流儀でランダムケースを作り、pyref をオラクルとして
期待値(points / ignored)を JSON に焼き込む。TS 版(`web/`)はこれを読んで全一致を
検証する:

```sh
# 標準 fixture(web/tests/fixtures/crosscheck.json、seed 0)の再生成
python crosscheck.py --cases 100 --seed 0 --out ../web/tests/fixtures/crosscheck.json

# TS 側の照合実行
cd ../web && npm run crosscheck

# 別 seed で新規ケースを回す場合
python crosscheck.py --cases 50 --seed 1 --out /tmp/cc.json
cd ../web && CROSSCHECK_CASES=/tmp/cc.json npm run crosscheck
```

## モジュール構成

- `graph.py` — data.json 読み込み(mastery除外、29045=root・コスト0)
- `decomposition.py` — 木分解(min-fill、タイは seed 付きハッシュで崩す)と妥当性検証
- `dp.py` — **採用ソルバー: 木分解上の辞書式 Steiner DP(TS移植の仕様原本)**
- `poe2.py` — PoE2 パッシブツリーの data.json 読み込み(クラス別スタートを root に)
- `dual_ascent.py` — 双対上昇法の下界と被約費用による証明付き刈り込み
- `pruned_dp.py` — **PoE2 の採用ソルバー: 刈り込み核グラフ上で dp.py を解く(予算を下界から1ずつ上げる)**
- `ilp_mcf.py` — 多品種フロー ILP(LP 緩和が強い。PoE2 用の照合オラクル)
- `reduction.py` — 隣接terminal縮約+葉刈り+チェーン縮約と解の展開(ILP系の前処理)
- `ilp_reduced.py` — 縮約+強化ILP(旧採用。現・照合オラクル、crosscheck 生成にも使用)
- `ilp_naive.py` — 素朴定式化(オラクル)
- `brute.py` — Dreyfus-Wagner DP と全列挙(ILPと独立なオラクル)
- `validate.py` — 解の実行可能性検証
- `export.py` — PoE Planner URL encode/decode
- `cli.py` — CLI(`--solver dp|reduced|naive`、既定 dp)

## リーグ更新時

1. `git submodule update --remote vendor/atlastree-export` で新リーグのデータを取得
2. `tests/test_graph.py` と `web/tests/graph.test.ts` の実測値(ノード数など)を更新
3. `export.py` と `web/src/export/poeplanner.ts` の `TREE_VERSION` を更新
   (<https://cdn.poeplanner.com/json/versions.json> の `atlasVersions` 参照)
4. `python tune_decomposition.py` で木分解の seed を選び直し、推奨値を
   `atlasopt/decomposition.py` と `web/src/solver/decomposition.ts` の
   `DECOMPOSITION_SEED` に書く(数分かかる)
5. `pytest` と `fuzz.py` を再実行
6. crosscheck fixture を再生成し(上記)、`cd web && npm test && npm run crosscheck` を通す

木分解は消去順のタイの崩し方で質が大きく変わり、同じ幅でも DP 時間が10倍以上ばらつく。
seed を選び直さなくても解は正しい(遅くなるだけ)。
`test_decomposition.py` と `web/tests/decomposition.test.ts` は **width ≤ 8 をアサート**しており、
新リーグでグラフが濃くなって幅が上がるとここで落ちる(性能劣化の早期検知が目的)。
落ちた場合は seed を選び直したうえで `python -m atlasopt bench` で DP の実測時間を確認し、
実用域(<1秒)なら上界の数字を更新して続行してよい。幅が大きく跳ねた場合の保険として、
照合オラクルの ILP(`ilp_reduced.py` / `web/src/solver/ilpReduced.ts`)は
本番切り替え可能な完全動作状態で温存している(worker の import を戻すだけ)。
