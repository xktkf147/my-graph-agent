"""감독과 배우 콤비를 찾는 LangGraph 에이전트.

find_start -> route -> lookup -> (근거 있음) compose / (근거 없음) no_evidence

기본은 LLM 없이 규칙으로 답을 쓴다. OPENAI_API_KEY 가 있고 USE_LLM=1 이면
조회한 삼중항만 근거로 주고 문장을 다듬게 한다.
"""
import os
import re
import sys
from functools import lru_cache
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from build_graph import build_both, key

KO = {"DIRECTED": "연출", "ACTED_IN": "출연", "WORKED_WITH": "함께함", "WON_AWARD": "수상"}


SHOW_TIES = 5  # 모두 1편으로 같을 때 예로 보여 줄 사람 수


class State(TypedDict, total=False):
    question: str
    version: str       # before / after
    people: list       # 질문에서 찾은 인물
    films: list        # 질문에서 찾은 영화
    intent: str        # 질문 종류
    need: list         # 답하려면 꼭 있어야 하는 관계
    minimum: int       # "N편 이상"의 N
    triples: list      # 조회한 근거
    result: dict       # 계산한 답의 재료
    reason: str        # 근거가 없을 때 그 이유
    answer: str
    trace: list        # 지나온 길


@lru_cache
def graphs():
    return build_both()


@lru_cache
def names():
    out = {"Person": set(), "Film": set()}
    for _, d in graphs()["before"].nodes(data=True):
        if d["kind"] in out and len(d["name"]) >= 2:
            out[d["kind"]].add(d["name"])
    return out


def edges(g, node, rel, way):
    if node not in g:
        return []
    it = g.out_edges(node, data=True) if way == "out" else g.in_edges(node, data=True)
    return [(u, v, d) for u, v, d in it if d["rel"] == rel]


def row(g, u, v, d):
    r = {"h": g.nodes[u]["name"], "r": d["rel"], "t": g.nodes[v]["name"], "h_kind": g.nodes[u]["kind"],
         "t_kind": g.nodes[v]["kind"], "sources": d["sources"]}
    if "count" in d:
        r.update(count=d["count"], films=d["films"])
    return r


# ---------- 노드 ----------
def find_start(s: State):
    """긴 이름부터 찾고, 찾은 자리는 지워서 이름 속 이름이 또 잡히지 않게 한다."""
    left, found = s["question"], {"Person": [], "Film": []}
    # "이병헌 (감독)" 같은 이름은 질문에서 "이병헌 감독"이라고 불러도 찾는다
    pool = [(n.replace("(", "").replace(")", ""), n, k) for k, ns in names().items() for n in ns]
    for said, n, k in sorted(pool, key=lambda x: (-len(x[0]), x[2] == "Film")):
        m = re.search(r"(?:^|[\s《\"'(와과,])" + re.escape(said), left)
        if m:
            found[k].append((m.start(), n))
            left = left[:m.start()] + " " + "□" * (m.end() - m.start() - 1) + left[m.end():]
    ppl, films = ([n for _, n in sorted(found[k])] for k in ("Person", "Film"))
    return {"people": ppl, "films": films, "trace": [f"시작 노드 찾기: {', '.join(ppl + films) or '없음'}"]}


def route(s: State):
    q, ppl, films = s["question"], s["people"], s["films"]
    least = re.search(r"(\d+)\s*편\s*이상", q)
    together = re.search(r"함께|콤비|호흡", q) or re.search(r"(작업|같이|일한).*(배우|감독)", q)
    if re.search(r"않은|않는|안 한|못 한|빼고|제외", q):
        # "함께하지 않은"을 "함께한"으로 읽으면 반대로 답하게 된다
        intent, need = "negative", []
    elif re.search(r"수상|받은 상|상을 받|무슨 상", q) and (ppl or films):
        intent, need = "awards", ["WON_AWARD"]
    elif len(ppl) >= 2:
        intent, need = "pair_films", ["DIRECTED", "ACTED_IN"]
    elif together and len(ppl) == 1:
        after = re.findall(r"배우|감독", q[together.start():])
        intent = "top_directors" if after and after[-1] == "감독" else "top_actors"
        need = ["WORKED_WITH"]
    elif not ppl and re.search(r"콤비|감독(과|이랑|하고) 배우|배우(와|랑|하고) 감독", q):
        intent, need = "top_pairs", ["WORKED_WITH"]
    elif films and "감독" in q:
        intent, need = "director_of", ["DIRECTED"]
    elif films and re.search(r"배우|출연|나온", q):
        intent, need = "cast_of", ["ACTED_IN"]
    elif ppl and re.search(r"연출|감독한|만든", q):
        intent, need = "directed_by", ["DIRECTED"]
    elif ppl and re.search(r"출연|나온|영화|작품", q):
        intent, need = "acted_by", ["ACTED_IN"]
    else:
        intent, need = "unknown", []
    return {"intent": intent, "need": need, "minimum": int(least[1]) if least else 0,
            "trace": s["trace"] + [f"질문 종류: {intent} / 필요한 관계: {', '.join(need) or '없음'}"]}


def lookup(s: State):
    g, it = graphs()[s["version"]], s["intent"]
    got, res, reason = [], {}, ""
    have = {d["rel"] for _, _, d in g.edges(data=True)}
    miss = [r for r in s["need"] if r not in have]
    P = [key("Person", n) for n in s["people"]]
    F = [key("Film", n) for n in s["films"]]
    if it == "unknown":
        reason = "질문에 나온 이름을 그래프에서 찾지 못했거나, 다룰 수 없는 종류의 질문입니다."
    elif it == "negative":
        reason = "'~하지 않은'처럼 없는 관계를 묻는 질문은 다루지 못합니다. 그래프에 없다고 해서 실제로 함께하지 않았다고 말할 수 없기 때문입니다."
    elif miss:
        reason = f"이 그래프의 스키마에는 {', '.join(miss)} 관계가 없습니다."
    elif it in ("top_actors", "top_directors", "top_pairs"):
        if it == "top_pairs":
            es = [(u, v, d) for u, v, d in g.edges(data=True) if d["rel"] == "WORKED_WITH"]
        else:
            es = edges(g, P[0], "WORKED_WITH", "out" if it == "top_actors" else "in")
        es = sorted((row(g, *e) for e in es), key=lambda r: (-r["count"], r["h"], r["t"]))
        if s["minimum"]:
            got = [r for r in es if r["count"] >= s["minimum"]]
        elif es:
            fifth = es[min(4, len(es) - 1)]["count"]
            got = [r for r in es if r["count"] >= max(fifth, 2)] or es[:SHOW_TIES]
        # 동점이 많아 일부만 보여 줄 때도 모두 몇 명인지는 잃지 않는다
        res = {"ranking": got, "tied": sum(r["count"] == es[0]["count"] for r in es) if es else 0}
    elif it == "pair_films":
        # 두 사람을 (감독, 배우)로 바꿔 가며 영화를 거쳐 가는 2홉 길을 찾는다
        common = set()
        for d, a in ((P[0], P[1]), (P[1], P[0])):
            made = {v: (u, v, x) for u, v, x in edges(g, d, "DIRECTED", "out")}
            for u, v, x in edges(g, a, "ACTED_IN", "out"):
                if v in made:
                    common.add(g.nodes[v]["name"])
                    got += [row(g, *made[v]), row(g, u, v, x)]
        res = {"films": sorted(common), "how": "감독과 배우로"}
        if not common:  # 감독과 배우 사이가 아니면 함께 출연한 영화를 찾는다
            first, second = ({v: (u, v, x) for u, v, x in edges(g, p, "ACTED_IN", "out")} for p in P[:2])
            both = sorted(first.keys() & second.keys())
            got = [row(g, *m[v]) for v in both for m in (first, second)]
            res = {"films": [g.nodes[v]["name"] for v in both], "how": "배우로"}
    else:
        node, rel, way = {"awards": ((F or P or [None])[0], "WON_AWARD", "out"),
                          "director_of": ((F or [None])[0], "DIRECTED", "in"),
                          "cast_of": ((F or [None])[0], "ACTED_IN", "in"),
                          "directed_by": ((P or [None])[0], "DIRECTED", "out"),
                          "acted_by": ((P or [None])[0], "ACTED_IN", "out")}[it]
        got = sorted((row(g, *e) for e in edges(g, node, rel, way)), key=lambda r: (r["h"], r["t"]))
        res = {"items": sorted({r["h"] if way == "in" else r["t"] for r in got})}
    if not got and not reason:
        reason = "관계 종류는 있지만, 이 질문에 맞는 삼중항이 하나도 없습니다."
    return {"triples": got, "result": res, "reason": reason,
            "trace": s["trace"] + [f"그래프 조회({'바꾸기 전' if s['version'] == 'before' else '바꾼 뒤'}): 삼중항 {len(got)}개"]}


def titles(films):
    return ", ".join(f"《{f}》" for f in films)


def write_by_rule(s: State):
    it, res, ppl = s["intent"], s["result"], s["people"]
    if "ranking" in res:
        rk = res["ranking"]
        boss = lambda n: n if "감독" in n else f"{n} 감독"
        who = lambda r: f"{boss(r['h'])}과 {r['t']}" if it == "top_pairs" else (r["t"] if it == "top_actors" else boss(r["h"]))
        if s["minimum"]:
            return f"{s['minimum']}편 이상 함께한 사람은 {len(rk)}명입니다: " + ", ".join(f"{who(r)} {r['count']}편" for r in rk) + "."
        best = [r for r in rk if r["count"] == rk[0]["count"]]
        if res["tied"] > len(best):
            return (f"가장 많이 함께한 사람을 하나로 고를 수 없습니다. {res['tied']}명이 모두 {best[0]['count']}편으로 같습니다."
                    f"\n예: {', '.join(map(who, best))} (이름순 {len(best)}명)")
        text = f"가장 많이 함께한 {'콤비는' if it == 'top_pairs' else '사람은'} {', '.join(map(who, best))}이고, {best[0]['count']}편입니다."
        text += "".join(f"\n- {who(r)}: {titles(r['films'])}" for r in best)
        rest = [r for r in rk if r not in best]
        return text + (f"\n그다음: {', '.join(f'{who(r)} {r["count"]}편' for r in rest)}" if rest else "")
    if it == "pair_films":
        return f"{ppl[0]}, {ppl[1]} 두 사람이 {res['how']} 함께한 영화는 그래프에서 {len(res['films'])}편입니다: {titles(res['films'])}."
    head = {"awards": "수상한 시상식", "director_of": "감독", "cast_of": "출연 배우", "directed_by": "연출작", "acted_by": "출연작"}[it]
    return f"{head}: {titles(res['items']) if it in ('directed_by', 'acted_by') else ', '.join(res['items'])}."


def compose(s: State):
    text, how = write_by_rule(s), "규칙"
    if os.getenv("USE_LLM") == "1" and os.getenv("OPENAI_API_KEY"):
        try:
            from openai import OpenAI
            facts = "\n".join(f"({r['h']}, {r['r']}, {r['t']})" + (f" {r['count']}편: {', '.join(r['films'])}" if "count" in r else "") for r in s["triples"])
            out = OpenAI().chat.completions.create(model=os.getenv("OPENAI_MODEL", "gpt-5.6-luna"), messages=[
                {"role": "system", "content": "아래 삼중항과 초안에 있는 사실만 써서 한국어로 짧게 답하세요. 이름과 숫자를 바꾸거나 더하지 마세요."},
                {"role": "user", "content": f"질문: {s['question']}\n삼중항:\n{facts}\n초안: {text}"}])
            text, how = out.choices[0].message.content, "LLM"
        except Exception as e:  # LLM이 실패해도 규칙으로 쓴 답은 남긴다
            how = f"규칙 (LLM 호출 실패: {type(e).__name__})"
    return {"answer": text, "trace": s["trace"] + [f"답 쓰기: {how}"]}


def no_evidence(s: State):
    return {"answer": f"근거가 없어 답할 수 없습니다. {s['reason']}", "trace": s["trace"] + ["근거 없음: LLM을 부르지 않고 끝냄"]}


@lru_cache
def app():
    b = StateGraph(State)
    for f in (find_start, route, lookup, compose, no_evidence):
        b.add_node(f.__name__, f)
    b.add_edge(START, "find_start")
    b.add_edge("find_start", "route")
    b.add_edge("route", "lookup")
    b.add_conditional_edges("lookup", lambda s: "compose" if s["triples"] else "no_evidence", ["compose", "no_evidence"])
    b.add_edge("compose", END)
    b.add_edge("no_evidence", END)
    return b.compile()


def ask(question, version="after"):
    return app().invoke({"question": question.strip(), "version": version}, {"recursion_limit": 10})


if __name__ == "__main__":
    q = " ".join(sys.argv[1:]) or "김지운 감독과 가장 많이 함께한 배우는?"
    for v in ("before", "after"):
        s = ask(q, v)
        print(f"\n[{v}] {s['answer']}\n  " + "\n  ".join(s["trace"]))
