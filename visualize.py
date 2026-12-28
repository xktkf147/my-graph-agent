"""바꾸기 전과 후를 같은 조건(시작 노드, 반경, 노드 상한)으로 그리고 개수 변화를 적는다."""
import sys
from collections import Counter

import networkx as nx
from pyvis.network import Network

from build_graph import ROOT, build_both, key, rel_counts

KO = {"ACTED_IN": "출연", "DIRECTED": "연출", "WORKED_WITH": "함께함", "WON_AWARD": "수상",
      "HAS_GENRE": "장르", "PRODUCED_OR_DISTRIBUTED_BY": "제작·배급", "SET_IN": "배경", "HAS_THEME": "소재"}
REL_COLOR = {"ACTED_IN": "#5b72dd", "DIRECTED": "#d63a4c", "WORKED_WITH": "#0f8a4f", "WON_AWARD": "#d99a1c"}
KIND_COLOR = {"Person": "#3f5bd9", "Film": "#d63a4c", "Award": "#d99a1c", "Genre": "#2fae85"}


def cut(g, center, radius, max_nodes):
    """중심에서 반경만큼 자르고, 넘치면 선이 많은 점부터 남긴다."""
    near = nx.single_source_shortest_path_length(g.to_undirected(as_view=True), center, cutoff=radius)
    order = sorted(near, key=lambda n: (near[n], -g.degree(n), n))
    return g.subgraph(order[:max_nodes])


def to_html(sub, focus=(), height="560px", font=17, spring=130):
    net = Network(height=height, width="100%", directed=True, cdn_resources="in_line", bgcolor="#ffffff")
    net.barnes_hut(gravity=-6000, spring_length=spring)
    for n, d in sub.nodes(data=True):
        net.add_node(n, label=d["name"], title=f"{d['name']} ({d['kind']})", size=28 if n in focus else 15,
                     color=KIND_COLOR.get(d["kind"], "#7b8390"), font={"size": font, "strokeWidth": 4, "strokeColor": "#fff"})
    for u, v, d in sub.edges(data=True):
        r, c = d["rel"], d.get("count")
        tip = f"{KO.get(r, r)} {c}편: {', '.join(d['films'])}" if c else f"{KO.get(r, r)} / 출처: {', '.join(d['sources'])}"
        net.add_edge(u, v, color=REL_COLOR.get(r, "#9aa0aa"), title=tip, width=1 + (c or 0) * 1.5,
                     label=f"{c}편" if c and c > 1 else "")
    return net.generate_html(notebook=False)


def compare(center="김지운", radius=1, max_nodes=60):
    graphs, out = build_both(), ROOT / "output"
    out.mkdir(exist_ok=True)
    lines = [f"시작 노드 {center}, 반경 {radius}, 노드 상한 {max_nodes}", "",
             "| 항목 | 바꾸기 전 | 바꾼 뒤 |", "|---|---:|---:|"]
    row = lambda name, f: lines.append(f"| {name} | {f(graphs['before']):,} | {f(graphs['after']):,} |")
    row("전체 노드", lambda g: g.number_of_nodes())
    row("전체 엣지", lambda g: g.number_of_edges())
    for r in sorted(KO, key=lambda r: -rel_counts(graphs["before"])[r]):
        row(f"{r} ({KO[r]})", lambda g: rel_counts(g)[r])
    c = key("Person", center)
    subs = {k: cut(g, c, radius, max_nodes) for k, g in graphs.items()}
    lines += [f"| 그림 속 노드 | {len(subs['before'])} | {len(subs['after'])} |",
              f"| 그림 속 엣지 | {subs['before'].number_of_edges()} | {subs['after'].number_of_edges()} |"]
    for name, sub in subs.items():
        (out / f"{name}.html").write_text(to_html(sub, {c}, "720px", font=30, spring=70), encoding="utf-8")
    ww = [(graphs["after"].nodes[u]["name"], d["count"]) for u, _, d in graphs["after"].edges(data=True) if d["rel"] == "WORKED_WITH"]
    lines += ["", "WORKED_WITH 가 많이 몰린 감독: " + ", ".join(f"{n} {k}명" for n, k in Counter(n for n, _ in ww).most_common(5)),
              "", "함께한 편수 분포: " + ", ".join(f"{k}편 {v}쌍" for k, v in sorted(Counter(c for _, c in ww).items()))]
    (out / "compare.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    compare(*(sys.argv[1:2] or ["김지운"]))
