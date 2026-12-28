# 감독과 배우 콤비 찾기

한국 영화 지식 그래프에서 감독과 배우가 몇 편을 함께했는지 찾아 주는 LangGraph 에이전트입니다. API 키 없이 실행됩니다.

![데모 화면](output/demo.png)

## 실행

파이썬 3.10 이상이 필요합니다.

```bash
pip install -r requirements.txt
python app.py
```

브라우저에서 http://127.0.0.1:7860 을 엽니다.

## 파일

| 파일 | 하는 일 |
|---|---|
| `build_graph.py` | 바꾸기 전과 바꾼 뒤 그래프 만들기 |
| `visualize.py` | 두 그래프를 같은 조건으로 그리기 (`output/before.html`, `output/after.html`) |
| `agent.py` | LangGraph 에이전트 |
| `app.py` | 데모 화면 |
| `evaluate.py` | 확인 문항 10건을 전후 에이전트에 넣기 |
| `review_check.py` | 피어리뷰에서 지적받은 질문의 답 저장하기 (`review/`) |
| `data/verdicts.csv` | 답을 읽고 적은 판정 |

문장을 LLM으로 다듬고 싶으면 `OPENAI_API_KEY`를 환경 변수로 두고 `USE_LLM=1`로 실행합니다. 키를 파일에 적어 저장소에 올리지 않습니다.

## 데이터 출처

`data/triples.json`은 수업에서 받은 [cinephile-agent-data](https://github.com/88chacha/cinephile-agent-data)의 미리 만든 추출 결과입니다. 원문은 한국어 위키백과(CC BY-SA)입니다.

자세한 내용은 [REPORT.md](REPORT.md)에 있습니다.
