"""확인 문항을 바꾸기 전과 후의 에이전트에 똑같이 넣고, 직접 적은 판정과 함께 표로 만든다.

판정은 코드가 하지 않는다. data/verdicts.csv 에 답을 읽고 적는다.
"""
import csv

from agent import ask
from build_graph import ROOT


def read(name):
    with open(ROOT / "data" / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    verdict = {r["id"]: r for r in read("verdicts.csv")}
    rows = []
    for c in read("checks.csv"):
        a = {v: ask(c["question"], v)["answer"].replace("\n", " / ") for v in ("before", "after")}
        v = verdict.get(c["id"], {})
        rows.append({**c, "before_answer": a["before"], "before_verdict": v.get("before", ""),
                     "after_answer": a["after"], "after_verdict": v.get("after", ""), "cause": v.get("cause", "")})
    out = ROOT / "output/check_results.csv"
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, rows[0])
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(f"{r['id']:>2} {r['question']}\n   전 [{r['before_verdict']}] {r['before_answer']}\n   후 [{r['after_verdict']}] {r['after_answer']}")
    for side in ("before", "after"):
        got = [r[f"{side}_verdict"] for r in rows]
        print(side, {k: got.count(k) for k in ("맞음", "일부 맞음", "틀림")})


if __name__ == "__main__":
    main()
