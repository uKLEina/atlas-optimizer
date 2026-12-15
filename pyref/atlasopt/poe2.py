"""PoE2 パッシブツリー(grindinggear/poe2-skilltree-export)からのグラフ構築。

Atlas と同じスキーマだが、次の点が違う:

- スタートノードがクラスごとに6個ある(擬似ノード "root" の out)。
  各スタートは `classStartIndex` で `classes` 配列の添字(2クラスずつ共有)を持つ。
  選んだクラスのスタートを root(コスト0)とし、**他クラスのスタートはグラフから外す**
  (ゲーム上、他クラスのスタートノードは取得も経由もできない)
- アセンダンシーノード(`ascendancyId` 持ち)は別ポイントの別ツリーなので外す
- `unlockConstraint` 付きノード(Oracle アセンダンシーでのみ解放される領域)は外す
- Mastery(`isMastery`)は stat を持たない飾りで取得できない。PoE2 データでは
  隣の Notable との間に辺があるが、経由点に使えてしまうので外す
- 自己ループ辺(データ上に存在する)は捨てる

グラフ以外(コスト規則・AtlasGraph 型)は Atlas と共通なので、そのまま
dp / pruned_dp / ilp 系ソルバーに渡せる。
"""

from __future__ import annotations

import json
from pathlib import Path

from .graph import AtlasGraph, reachable_from

_PSEUDO_ROOT = "root"
_REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA = _REPO_ROOT / "vendor" / "poe2-skilltree-export" / "data.json"


def _read(path: str | Path | None) -> dict:
    p = Path(path) if path else DEFAULT_DATA
    if not p.is_file():
        raise FileNotFoundError(
            f"{p} not found — run `git submodule update --init vendor/poe2-skilltree-export`"
        )
    return json.loads(p.read_text())


def class_starts(raw: dict) -> dict[str, str]:
    """クラス名(基本クラス)→ スタートノードid。"""
    names = [c["name"] for c in raw["classes"]]
    out: dict[str, str] = {}
    for sid in raw["nodes"][_PSEUDO_ROOT]["out"]:
        for ci in raw["nodes"][sid].get("classStartIndex", []):
            out[names[ci]] = sid
    return out


def load(class_name: str = "Witch", path: str | Path | None = None) -> AtlasGraph:
    raw = _read(path)
    nodes = raw["nodes"]
    starts = class_starts(raw)
    if class_name not in starts:
        raise ValueError(f"unknown class '{class_name}' (known: {sorted(starts)})")
    root = starts[class_name]
    other_starts = set(starts.values()) - {root}

    def is_graph_node(nid: str) -> bool:
        nd = nodes[nid]
        return (
            nid != _PSEUDO_ROOT
            and nid not in other_starts
            and "ascendancyId" not in nd
            and "unlockConstraint" not in nd
            and not nd.get("isMastery")
        )

    adj: dict[str, set[str]] = {n: set() for n in nodes if is_graph_node(n)}
    for nid in adj:
        nd = nodes[nid]
        for other in list(nd.get("out", [])) + list(nd.get("in", [])):
            if other != nid and other in adj:
                adj[nid].add(other)
                adj[other].add(nid)

    # root から届かない成分(他クラス始点の向こうにしか繋がらない孤島など)は落とす
    frozen = {n: frozenset(s) for n, s in adj.items()}
    reach = reachable_from(frozen, root)
    adj_r = {n: frozenset(s & reach) for n, s in frozen.items() if n in reach}
    return AtlasGraph(
        adj=adj_r,
        info={n: nodes[n] for n in adj_r},
        mastery_notables={},
        root=root,
    )
