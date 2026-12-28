"""피어리뷰에서 지적받은 질문을 넣고 답을 저장한다.

python review_check.py before   고치기 전 답을 review/before.csv 에 저장 (한 번만)
python review_check.py          지금 답을 review/after.csv 에 저장
"""
import csv
import sys

from agent import ask
from build_graph import ROOT

name = "before" if "before" in sys.argv[1:] else "after"
out = ROOT / f"review/{name}.csv"
if name == "before" and out.exists():
    sys.exit("고치기 전 기록은 덮어쓰지 않습니다.")
with open(ROOT / "data/review_cases.csv", encoding="utf-8") as f:
    cases = list(csv.DictReader(f))
with open(out, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["번호", "질문", "답"])
    for c in cases:
        a = ask(c["question"])["answer"]
        w.writerow([c["id"], c["question"], a])
        print(f"\n[{c['id']}] {c['question']}\n{a}")
