"""Atlas グラフ上で pruned_dp が全体 DP と辞書式最適値まで一致すること。"""

import random

import pytest

from atlasopt import dp, pruned_dp
from atlasopt.decomposition import build_decomposition
from atlasopt.validate import validate


@pytest.fixture(scope="module")
def td(g):
    return build_decomposition(g.adj, g.root)


def test_empty(g):
    res = pruned_dp.solve(g, [])
    assert res.points == 0 and res.nodes == frozenset({g.root})


@pytest.mark.parametrize("seed", range(6))
def test_matches_full_dp(g, td, seed):
    rng = random.Random(seed)
    nodes = sorted(set(g.adj) - {g.root})
    terms = rng.sample(nodes, rng.randint(1, 40))
    excluded = rng.sample(nodes, rng.randint(0, 10))
    weights = {n: rng.choice([0, 1, 2, 5]) for n in nodes} if seed % 2 else None
    a = dp.solve(g, terms, excluded, node_weights=weights, td=td)
    b = pruned_dp.solve(g, terms, excluded, node_weights=weights)
    assert not validate(g, b, terms, excluded)
    eps = lambda r: sum((weights or {}).get(n, 0) for n in r.nodes)  # noqa: E731
    assert (b.points, eps(b)) == (a.points, eps(a))
    assert b.ignored_terminals == a.ignored_terminals
