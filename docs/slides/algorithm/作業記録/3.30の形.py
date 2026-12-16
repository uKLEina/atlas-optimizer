"""3.29と3.30のグラフの形を比べる（第4部「3.30では、スタートから出る道が…」の数字）。
使い方: .venv/bin/python 3.30の形.py <old/data.json と new/data.json を置いたフォルダ>
  old は vendor/atlastree-export の 3.29.3、new は 3.30.0 preview 2 の data.json
出すもの: id順の分解の一番大きい袋とスタートからの歩数、スタートから R 歩以内のサイクル数、スタートから出る道の数"""
import sys
import networkx as nx
import atlasopt.decomposition as D
from atlasopt.graph import load
S = sys.argv[1]
for k, seed in (("old", None), ("new", None), ("new", 18)):
    g = load(f"{S}/{k}/data.json")
    H = nx.Graph([(u, v) for u, vs in g.adj.items() for v in vs])
    dist = nx.single_source_shortest_path_length(H, g.root)
    orig = D.fnv1a32
    if seed is None: D.fnv1a32 = lambda s: 0
    td = D.build_decomposition(g.adj, g.root, seed=seed or 0)
    D.fnv1a32 = orig
    big = set().union(*[b for b in td.bags if len(b) >= td.width + 1])
    bigw = set().union(*[b for b in td.bags if len(b) >= td.width])
    print(k, seed, "width", td.width, "maxbag dist", sorted(dist[n] for n in big),
          "| bags>=width dist", sorted(dist[n] for n in bigw))
    # 中心からの距離ごとのサイクル: 距離<=R の誘導部分グラフの辺-ノード+成分
    for R in (3, 5, 8, 12):
        sub = H.subgraph([n for n, d in dist.items() if d <= R])
        print(f"   R<={R}: nodes {sub.number_of_nodes()} edges {sub.number_of_edges()} cyc {sub.number_of_edges()-sub.number_of_nodes()+nx.number_connected_components(sub)}")
    print("   root degree", len(g.adj[g.root]))
