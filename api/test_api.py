"""API 자체 점검. 에이전트는 가짜로 바꿔 키와 LLM 없이 돈다.  실행(저장소 루트): python -m api.test_api"""
import time

import numpy as np
from fastapi.testclient import TestClient

import api.main as m


class Card(m.BaseModel):
    title: str
    score: float


def fake_agent(progress_callback=None, **kw):
    progress_callback("시장 분석팀 시작", "market")
    progress_callback("시장 분석팀 완료")  # 단계 없는 메시지는 stage 를 지우지 않는다
    assert kw["task_type"] in m.TASKS.values()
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
    r = j["result"]
    assert r["n"] == 3 and r["x"] is None and r["strategy_cards"][0] == {"title": "카드", "score": 1.5}

    # 상황 전술: 질문이 없으면 Streamlit 처럼 '날씨 분석: 상황' 으로 만든다
    j = wait(c, c.post("/marketing/run", json={"store_id": sid, "task": "tactic", "situation": "주말 비", "region": "성수동"}).json()["job_id"])
    assert j["result"]["query"] == "날씨 분석: 주말 비" and j["result"]["market"] == "성수동", j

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
