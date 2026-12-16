import sys, types, time
from collections import Counter
sys.path.insert(0, '.')
src = open('atlasopt/dp.py').read()
a = "tables: list[dict[tuple[int, ...], tuple[Cost, object]]] = [dict() for _ in nice]"
src = src.replace(a, "tables = TRACE['tables'] = [dict() for _ in nice]; TRACE['nice'] = nice")
mod = types.ModuleType('atlasopt.dptrace'); mod.__dict__.update(TRACE={}, __package__='atlasopt')
sys.modules['atlasopt.dptrace'] = mod
exec(compile(src, 'dptrace', 'exec'), mod.__dict__)
from atlasopt import load
from atlasopt.decomposition import build_decomposition
from tune_decomposition import bench_cases
import atlasopt.decomposition as D


for kk in ("old","new"):
  g = load(sys.argv[1]+"/"+kk+"/data.json"); cases = bench_cases(g)[:1]; seed = kk
  if True:
    o = D.fnv1a32; D.fnv1a32 = lambda s: 0; td = D.build_decomposition(g.adj, g.root); D.fnv1a32 = o
    for ci, terms in enumerate(cases):
        t0 = time.perf_counter(); mod.solve(g, terms, td=td); dt = time.perf_counter() - t0
        T = mod.TRACE
        mx = max(len(t) for t in T['tables']); tot = sum(len(t) for t in T['tables'])
        pairs = 0
        for n, t in zip(T['nice'], T['tables']):
            if n.kind == 'join':
                l, r = (Counter(tuple(x >= 0 for x in k) for k in T['tables'][c]) for c in n.children)
                pairs += sum(l[m] * r[m] for m in l)
        print(f"seed {seed} case{ci} time {dt:.2f}s maxrows {mx} totalrows {tot} joinpairs {pairs}")
