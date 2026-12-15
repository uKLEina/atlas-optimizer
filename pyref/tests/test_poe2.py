"""PoE2 パッシブツリーのグラフ構築と pruned_dp の照合。"""

import random
from collections import deque

import pytest

from atlasopt import ilp_mcf, poe2, pruned_dp
from atlasopt.validate import validate


@pytest.fixture(scope="module")
def raw():
    return poe2._read(None)


@pytest.fixture(scope="module")
def witch():
    return poe2.load("Witch")


def bfs(g):
    dist = {g.root: 0}
    q = deque([g.root])
    while q:
        x = q.popleft()
        for y in g.adj[x]:
            if y not in dist:
                dist[y] = dist[x] + 1
                q.append(y)
    return dist


def test_class_starts(raw):
    starts = poe2.class_starts(raw)
    assert len(starts) == 12
    assert len(set(starts.values())) == 6  # 2クラスずつ同じスタートを共有
    assert starts["Witch"] == starts["Sorceress"]


def test_graph_shape(raw, witch):
    # data.json (1.0.0 preview) の実測値。データ更新時はここを更新する
    assert len(witch.adj) == 4262
    assert sum(len(s) for s in witch.adj.values()) // 2 == 4950
    nodes = raw["nodes"]
    others = set(poe2.class_starts(raw).values()) - {witch.root}
    for n in witch.adj:
        nd = nodes[n]
        assert n not in others
        assert "ascendancyId" not in nd and "unlockConstraint" not in nd
        assert not nd.get("isMastery")
        assert n not in witch.adj[n]
    assert witch.cost(witch.root) == 0
    assert set(bfs(witch)) == set(witch.adj)


def test_single_terminal_is_bfs_distance(witch):
    dist = bfs(witch)
    rng = random.Random(0)
    for t in rng.sample(sorted(set(witch.adj) - {witch.root}), 15):
        res = pruned_dp.solve(witch, [t])
        assert not validate(witch, res, [t])
        assert res.points == dist[t]


def test_excluded_and_ignored(witch):
    t = next(n for n in sorted(witch.adj) if n != witch.root)
    res = pruned_dp.solve(witch, [t], excluded=[t])
    assert res.ignored_terminals == (t,)
    assert res.points == 0
    # スタートの隣を全部除外すると何も取れない
    far = max(bfs(witch).items(), key=lambda kv: kv[1])[0]
    res = pruned_dp.solve(witch, [far], excluded=sorted(witch.adj[witch.root]))
    assert res.ignored_terminals == (far,)


@pytest.mark.parametrize("cls,seed", [("Witch", 1), ("Warrior", 2), ("Druid", 3)])
def test_matches_mcf_oracle(cls, seed):
    g = poe2.load(cls)
    dist = bfs(g)
    rng = random.Random(seed)
    pool = sorted(n for n, d in dist.items() if d <= 40 and g.info[n].get("isNotable"))
    for _ in range(3):
        terms = rng.sample(pool, rng.randint(3, 10))
        res = pruned_dp.solve(g, terms)
        ref = ilp_mcf.solve(g, terms)
        assert ref.status == "optimal"
        assert not validate(g, res, terms)
        assert not validate(g, ref, terms)
        assert res.points == ref.points


def test_tiebreak_keeps_points(witch):
    rng = random.Random(5)
    pool = sorted(set(witch.adj) - {witch.root})
    terms = rng.sample(sorted(n for n in pool if witch.info[n].get("isNotable")), 12)
    base = pruned_dp.solve(witch, terms)
    w = {n: rng.choice([0, 1, 5]) for n in pool}
    res = pruned_dp.solve(witch, terms, node_weights=w)
    assert res.points == base.points
    assert not validate(witch, res, terms)
