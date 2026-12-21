"""API 자체 점검. 에이전트는 가짜로 바꿔 키와 LLM 없이 돈다.  실행(저장소 루트): python -m api.test_api"""
import time
from datetime import date, timedelta

import numpy as np
from fastapi.testclient import TestClient

import api.main as m
import marketing_helpers as h  # api.main 이 agent/ 를 sys.path 에 넣는다


class Card(m.BaseModel):
    title: str
    score: float


def fake_agent(progress_callback=None, note_callback=None, **kw):
    progress_callback("시장 분석팀 시작", "market")
    note_callback("우리 가게 숫자를 비교했어요")
    progress_callback("시장 분석팀 완료")  # 단계 없는 메시지는 stage 를 지우지 않는다
    assert kw["task_type"] in h.TASKS.values()
    return {"task_type": kw["task_type"], "query": kw["user_query"], "market": kw.get("target_market_id"),
            "strategy_cards": [Card(title="카드", score=1.5)], "n": np.int64(3), "x": np.float64("nan"), "tactical_card": "**글**"}


def wait(c, job_id):
    for _ in range(100):
        j = c.get(f"/marketing/jobs/{job_id}").json()
        if j["status"] != "running":
            return j
        time.sleep(0.05)
    raise AssertionError("잡이 끝나지 않음")


def test_api():
    m._run_agent = fake_agent
    c = TestClient(m.app)
    assert c.get("/healthz").json() == {"ok": True}
    stores = c.get("/stores").json()
    sid = stores[0]["id"]
    assert len(stores) > 1000 and {"id", "name", "industry", "area"} <= stores[0].keys()
    assert c.post("/intent", json={"text": "비 오는 날 매출"}).json()["task"] == "tactic"

    j = wait(c, c.post("/marketing/run", json={"store_id": sid, "task": "strategy", "query": "전략"}).json()["job_id"])
    assert j["status"] == "done" and j["messages"] == ["시장 분석팀 시작", "시장 분석팀 완료"] and j["stage"] == "market", j
    assert [n["text"] for n in j["notes"]] == ["우리 가게 숫자를 비교했어요"] and j["notes"][0]["t"] >= 0, j["notes"]  # 화면용 안내는 로그와 따로
    r = j["result"]
    assert r["n"] == 3 and r["x"] is None and r["strategy_cards"][0] == {"title": "카드", "score": 1.5}

    # 상황 전술: 질문이 없으면 Streamlit 처럼 '날씨 분석: 상황' 으로 만든다
    j = wait(c, c.post("/marketing/run", json={"store_id": sid, "task": "tactic", "situation": "주말 비", "region": "성수동"}).json()["job_id"])
    assert j["result"]["query"] == "주말 비" and j["result"]["market"] == "성수동", j

    # 고민 내용과 상황 설명이 둘 다 있으면 합친다. 지역이 비면 가게 상권을 쓴다
    j = wait(c, c.post("/marketing/run", json={"store_id": sid, "task": "tactic", "query": "매출 올리기", "situation": "주말 비"}).json()["job_id"])
    assert j["result"]["query"] == "매출 올리기 (상황: 주말 비)" and j["result"]["market"] == (stores[0]["area"] or "성수동"), j
    # 상권 기본값 순서: 입력한 지역 → 가게 상권 → 성수동
    s = {"id": "1", "name": "가게", "area": "연남동"}
    assert h.build_run_args(s, "tactic", region=" 홍대 ")["target_market_id"] == "홍대"
    assert h.build_run_args(s, "tactic")["target_market_id"] == "연남동"
    assert h.build_run_args({**s, "area": None}, "tactic")["target_market_id"] == "성수동"
    assert "target_market_id" not in h.build_run_args(s, "strategy", region="홍대", situation="비")  # 전술이 아니면 상황 입력을 쓰지 않는다

    # 날씨는 예보 범위(오늘+15일)까지만. 행사는 그 뒤도 된다
    far = str(date.today() + timedelta(days=h.FORECAST_DAYS + 1))
    r = c.post("/marketing/run", json={"store_id": sid, "task": "tactic", "period_start": far, "period_end": far})
    assert r.status_code == 422 and "예보" in r.json()["detail"], r.text
    assert c.post("/marketing/run", json={"store_id": sid, "task": "tactic", "period_end": str(date.today() + timedelta(days=h.FORECAST_DAYS))}).status_code == 200
    assert c.post("/marketing/run", json={"store_id": sid, "task": "tactic", "mode": "event", "period_start": far, "period_end": far}).status_code == 200

    # 키워드 규칙: 한 글자 '비', '눈' 이 다른 낱말 안에서 걸리지 않는다
    for text, want in [("비 오는 날 매출", "tactic"), ("눈이 오면 손님이 줄어요", "tactic"), ("내일 행사 대비", "tactic"),
                       ("서비스를 개선하고 싶어요", "strategy"), ("눈에 띄는 가게가 되고 싶어요", "strategy"), ("비용을 줄이고 싶어요", "strategy"),
                       ("인스타 홍보 글", "content")]:
        assert h.TASK_KEYS[h.rule_intent(text).task_type] == want, text

    # 입력 검증
    assert c.post("/marketing/run", json={"store_id": "없는번호", "task": "strategy"}).status_code == 404
    assert c.post("/marketing/run", json={"store_id": sid, "task": "모름"}).status_code == 422
    assert c.post("/marketing/run", json={"store_id": sid, "task": "tactic", "period_start": "2026-12-10", "period_end": "2026-12-01"}).status_code == 422
    assert c.get("/marketing/jobs/없음").status_code == 404

    # 에이전트가 실패하면 일반 문구만
    m._run_agent = lambda **kw: 1 / 0
    j = wait(c, c.post("/marketing/run", json={"store_id": sid, "task": "content"}).json()["job_id"])
    assert j["status"] == "error" and "ZeroDivision" not in j["error"]


if __name__ == "__main__":
    test_api()
    print("ok")
