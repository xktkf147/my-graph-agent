"""삼중항 파일을 읽어 '바꾸기 전' 그래프와 '바꾼 뒤' 그래프를 만든다.

바꾸기 전: 수업에서 쓴 스키마 그대로 (출연, 연출, 수상, 장르, 제작·배급, 배경, 소재)
바꾼 뒤  : 출연, 연출만 남기고 (감독)-[WORKED_WITH {count, films}]->(배우) 를 더한다
"""
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import networkx as nx

ROOT = Path(__file__).parent
KEEP = {"DIRECTED", "ACTED_IN"}  # 바꾼 뒤에 남기는 관계

# 같은 영화인데 표기가 갈라진 이름. 원문을 보고 확인한 것만 손으로 적었다.
SAME_FILM = {
    "공동경비구역 Jsa": "공동경비구역 JSA",
    "커밍 아웃": "커밍아웃",
    "초록 물고기": "초록물고기",
    "해피 엔드": "해피엔드",
}
SAME_AWARD = {"칸 국제 영화제": "칸 영화제", "칸 국제영화제": "칸 영화제", "칸국제영화제": "칸 영화제", "칸영화제": "칸 영화제"}

# 이름은 같지만 다른 사람. 《극한직업》의 이병헌 감독은 배우 이병헌이 아니다.
OTHER_PERSON = {("이병헌", "DIRECTED", "극한직업"): "이병헌 (감독)"}


def clean(name, kind):
    """'괴물 (2006년 영화)' -> '괴물' 처럼 뒤에 붙은 설명을 뗀다."""
    name = re.sub(r"\s*\((?:\d{4}년 )?(?:영화|영화 감독|감독|배우)\)$", "", name).strip()
    return {"Film": SAME_FILM, "Award": SAME_AWARD}.get(kind, {}).get(name, name)


def load_triples():
    rows = json.loads((ROOT / "data/triples.json").read_text(encoding="utf-8"))
    for t in rows:
        t["h"], t["t"] = clean(t["h"], t["h_type"]), clean(t["t"], t["t_type"])
        t["h"] = OTHER_PERSON.get((t["h"], t["r"], t["t"]), t["h"])
    return rows


def key(kind, name):
    """영화 '괴물'과 장르 '괴물'이 한 점으로 합쳐지지 않게 종류를 함께 적는다."""
    return f"{kind}:{name}"


def add_edge(g, h, r, t, **attr):
    for kind, name in (h, t):
        g.add_node(key(kind, name), name=name, kind=kind)
    g.add_edge(key(*h), key(*t), key=r, rel=r, **attr)


def build_before():
    g, sources = nx.MultiDiGraph(), defaultdict(set)
    rows = load_triples()
    for t in rows:
        sources[(t["h_type"], t["h"], t["r"], t["t_type"], t["t"])].add(t["source"])
    for (hk, h, r, tk, tn), src in sources.items():
        add_edge(g, (hk, h), r, (tk, tn), sources=sorted(src))
    return g


def build_after(before=None):
    before = before or build_before()
    g = nx.MultiDiGraph()
    directors, actors = defaultdict(set), defaultdict(set)
    for u, v, d in before.edges(data=True):
        if d["rel"] not in KEEP:
            continue
        a, b = before.nodes[u], before.nodes[v]
        add_edge(g, (a["kind"], a["name"]), d["rel"], (b["kind"], b["name"]), sources=d["sources"])
        (directors if d["rel"] == "DIRECTED" else actors)[b["name"]].add(a["name"])

    together = defaultdict(set)
    for film, ds in directors.items():
        for d in ds:
            for a in actors.get(film, ()):
                if a != d:  # 감독이 자기 영화에 나온 경우는 콤비가 아니다
                    together[(d, a)].add(film)
    for (d, a), films in together.items():
        add_edge(g, ("Person", d), "WORKED_WITH", ("Person", a),
                 count=len(films), films=sorted(films), sources=["계산"])
    return g


def build_both():
    before = build_before()
    return {"before": before, "after": build_after(before)}


def rel_counts(g):
    return Counter(d["rel"] for _, _, d in g.edges(data=True))


if __name__ == "__main__":
    for name, g in build_both().items():
        print(name, "노드", g.number_of_nodes(), "엣지", g.number_of_edges(), dict(rel_counts(g)))
