"""데모 화면. python app.py 를 실행하고 http://127.0.0.1:7860 을 연다."""
import html

import gradio as gr
import networkx as nx

from agent import KO, ask
from build_graph import key
from visualize import to_html

EXAMPLES = ["김지운 감독과 가장 많이 함께한 배우는?", "황정민과 가장 많이 함께한 감독은?",
            "봉준호 감독과 2편 이상 함께한 배우는?", "가장 많이 함께한 감독과 배우 콤비는?",
            "홍상수와 김민희가 함께한 영화는 몇 편?", "기생충이 받은 상은?"]
HEAD = ["주어", "관계", "목적어", "근거"]


def picture(s):
    """조회한 삼중항만 잘라 그린다."""
    if not s["triples"]:
        return "<div style='padding:48px 16px;text-align:center'>조회한 삼중항이 없어 그릴 그래프가 없습니다.</div>"
    g = nx.MultiDiGraph()
    for r in s["triples"]:
        h, t = key(r["h_kind"], r["h"]), key(r["t_kind"], r["t"])
        g.add_node(h, name=r["h"], kind=r["h_kind"])
        g.add_node(t, name=r["t"], kind=r["t_kind"])
        g.add_edge(h, t, rel=r["r"], **{k: r[k] for k in ("sources", "count", "films") if k in r})
    focus = {key("Person", n) for n in s["people"]} | {key("Film", n) for n in s["films"]}
    doc = html.escape(to_html(g, focus, "430px"), quote=True)
    return f"<iframe title='조회한 그래프' srcdoc=\"{doc}\" style='width:100%;height:490px;border:0;background:#fff'></iframe>"


def table(s):
    return [[r["h"], f"{KO.get(r['r'], r['r'])} ({r['r']})", r["t"],
             f"{r['count']}편: {', '.join(r['films'])}" if "count" in r else ", ".join(r["sources"])] for r in s["triples"]]


def run(question):
    if not question.strip():
        raise gr.Error("질문을 적어 주세요.")
    new, old = ask(question, "after"), ask(question, "before")
    md = lambda s: s["answer"].replace("\n그다음", "\n\n그다음").replace("\n- ", "\n\n- ", 1)
    return md(new), md(old), picture(new), table(new), "\n".join(f"{i}. {t}" for i, t in enumerate(new["trace"], 1))


with gr.Blocks(title="감독과 배우 콤비 찾기") as demo:
    gr.Markdown("# 감독과 배우 콤비 찾기\n한국 영화 그래프에서 감독과 배우가 몇 편을 함께했는지 찾아 줍니다.")
    with gr.Row():
        q = gr.Textbox(EXAMPLES[0], label="질문", scale=5)
        go = gr.Button("찾기", variant="primary", scale=1)
    gr.Examples(EXAMPLES, q, label="예시 질문")
    with gr.Row():
        with gr.Column(scale=5):
            gr.Markdown("### 답 (바꾼 스키마)")
            new = gr.Markdown(container=True)
            gr.Markdown("### 답 (바꾸기 전 스키마)")
            old = gr.Markdown(container=True)
            gr.Markdown("### 에이전트가 지나온 길")
            path = gr.Markdown(container=True)
        with gr.Column(scale=6):
            gr.Markdown("### 조회한 그래프")
            pic = gr.HTML()
    tri = gr.Dataframe(headers=HEAD, label="조회한 삼중항", wrap=True, interactive=False)
    out = [new, old, pic, tri, path]
    go.click(run, q, out)
    q.submit(run, q, out)
    demo.load(run, q, out)

if __name__ == "__main__":
    demo.launch()
