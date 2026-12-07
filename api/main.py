"""장사친구 AI 마케팅 상담 API.

에이전트(agent/agents/marketing_system.py)는 그대로 두고 HTTP 로 감싼다. 실행이 1~2.5분이라
POST /marketing/run 은 잡 번호만 돌려주고, 화면은 GET /marketing/jobs/{id} 를 몇 초마다 조회한다.

실행: 저장소 루트에서  uvicorn api.main:app --port 8000
키: 저장소 루트 .env (GOOGLE_API_KEY, TAVILY_API_KEY, PEXELS_API_KEY). marketing_system 이 import 될 때 읽는다.
"""
import math
import os
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from typing import Literal, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

AGENT_DIR = Path(__file__).resolve().parent.parent / "agent"
sys.path.insert(0, str(AGENT_DIR))
load_dotenv(AGENT_DIR.parent / ".env")  # 이미 환경변수가 있으면(배포) 덮지 않는다

import data_store  # noqa: E402  agent/data_store.py
from marketing_helpers import classify_user_intent, fetch_moodboard_image  # noqa: E402

TASKS = {"strategy": "종합_전략_수립", "tactic": "상황_전술_제안", "content": "콘텐츠_생성_가이드"}
TASK_KEYS = {v: k for k, v in TASKS.items()}

app = FastAPI(title="장사친구 AI 마케팅 상담")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000").split(",") if o.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

_stores = None


def stores() -> dict:
    """가맹점구분번호 → {id, name, industry, area}. 처음 한 번만 읽는다."""
    global _stores
    if _stores is None:
        df = data_store.load("store_segmentation_final_re")[["가맹점구분번호", "가맹점명", "업종", "상권"]].dropna(subset=["가맹점구분번호", "가맹점명"])
        df = df.astype(object).where(df.notna(), None)  # pd.NA, NaN → None
        _stores = {str(r[0]): {"id": str(r[0]), "name": r[1], "industry": r[2], "area": r[3]} for r in df.itertuples(index=False)}
    return _stores


def to_json(x):
    """에이전트 결과(pydantic, numpy, NaN 섞임)를 JSON 으로 보낼 수 있는 값으로."""
    if hasattr(x, "model_dump"):
        x = x.model_dump()
    if isinstance(x, dict):
        return {str(k): to_json(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set)):
        return [to_json(v) for v in x]
    if hasattr(x, "item") and not isinstance(x, (str, bytes)):  # numpy 스칼라
        x = x.item()
    if isinstance(x, float) and not math.isfinite(x):
        return None
    if isinstance(x, (str, int, float, bool)) or x is None:
        return x
    return str(x)


# ---------------------------------------------------------------- 잡
# shortcut: 잡을 프로세스 메모리에 둔다(서버가 재시작되면 사라지고 워커가 여럿이면 못 찾는다), 동시 사용자가 늘면 Redis 같은 저장소로 옮긴다
JOBS: dict = {}
_lock = threading.Lock()
_pool = ThreadPoolExecutor(max_workers=int(os.getenv("MAX_JOBS", "2")))
JOB_TTL = 60 * 60  # 끝난 잡은 1시간 보관


def _run_agent(**kwargs):
    # 무거운 import(langchain, 데이터 로딩)는 첫 실행 때만. 서버는 이것 없이도 뜬다.
    from agents.marketing_system import run_marketing_system
    return run_marketing_system(**kwargs)


def _work(job_id: str, kwargs: dict):
    def progress(message: str, stage: Optional[str] = None):
        # stage: 방금 시작한 단계 키(agent 의 STAGES: market → strategy → output). 화면이 지금 도는 단계를 표시한다
        with _lock:
            JOBS[job_id]["messages"].append(message)
            if stage:
                JOBS[job_id]["stage"] = stage

    try:
        result = to_json(_run_agent(progress_callback=progress, **kwargs))
        update = {"status": "done", "result": result}
    except Exception as e:  # 화면에는 일반 문구, 자세한 내용은 서버 로그
        print(f"[job {job_id}] 실패: {e!r}")
        update = {"status": "error", "error": "분석 중 오류가 났어요. 잠시 뒤 다시 시도해 주세요."}
    with _lock:
        JOBS[job_id].update(update, finished=time.time())


def _sweep():
    now = time.time()
    with _lock:
        for k in [k for k, j in JOBS.items() if j.get("finished") and now - j["finished"] > JOB_TTL]:
            del JOBS[k]


# ---------------------------------------------------------------- 요청 모양
class IntentIn(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


class RunIn(BaseModel):
    store_id: str = Field(min_length=1, max_length=20)
    task: Literal["strategy", "tactic", "content"]
    query: Optional[str] = Field(None, max_length=1000)
    # 상황 전술에서만 쓴다
    mode: Literal["weather", "event"] = "weather"
    region: Optional[str] = Field(None, max_length=50)
    period_start: Optional[date] = None
    period_end: Optional[date] = None
    situation: Optional[str] = Field(None, max_length=500)


# ---------------------------------------------------------------- 엔드포인트
@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/stores")
def list_stores():
    return list(stores().values())


@app.post("/intent")
def intent(body: IntentIn):
    r = classify_user_intent(body.text)
    return {"task": TASK_KEYS[r.task_type], "confidence": r.confidence, "reasoning": r.reasoning}


@app.post("/marketing/run")
def run(body: RunIn):
    store = stores().get(body.store_id)
    if not store:
        raise HTTPException(404, "이 가맹점은 AI 상담 자료가 없어요. 다른 가맹점을 골라 주세요.")
    query = (body.query or "").strip() or None
    kwargs = {"target_store_id": store["id"], "target_store_name": store["name"], "task_type": TASKS[body.task], "user_query": query}
    if body.task == "tactic":
        start = body.period_start or date.today()
        end = body.period_end or start
        if end < start or (end - start).days > 31:
            raise HTTPException(422, "기간은 시작일부터 31일 안으로 골라 주세요.")
        # Streamlit 화면과 같은 방식: 질문이 없으면 '날씨/이벤트 분석: 상황 설명' 으로 만든다
        keyword = "날씨" if body.mode == "weather" else "이벤트"
        situation = (body.situation or "").strip()
        kwargs.update(
            target_market_id=(body.region or "").strip() or store["area"] or "성수동",
            period_start=str(start), period_end=str(end),
            collect_mode="weather_only" if body.mode == "weather" else "event_only",
            user_query=query or (f"{keyword} 분석: {situation}" if situation else f"{keyword} 분석"),
        )
    _sweep()
    job_id = uuid.uuid4().hex
    with _lock:
        JOBS[job_id] = {"status": "running", "task": body.task, "store": store, "started": time.time(), "stage": None, "messages": [], "result": None, "error": None}
    _pool.submit(_work, job_id, kwargs)
    return {"job_id": job_id}


@app.get("/marketing/jobs/{job_id}")
def job(job_id: str):
    with _lock:
        j = JOBS.get(job_id)
        if not j:
            raise HTTPException(404, "상담 기록을 찾지 못했어요. 서버가 다시 시작됐을 수 있어요. 다시 시작해 주세요.")
        end = j.get("finished") or time.time()
        return {"status": j["status"], "task": j["task"], "store": j["store"], "elapsed": round(end - j["started"], 1),
                "stage": j["stage"], "messages": j["messages"][-20:], "result": j["result"], "error": j["error"]}


@app.get("/images")
def images(keyword: str, orientation: Literal["portrait", "landscape", "square"] = "portrait"):
    if not keyword.strip() or len(keyword) > 60:
        raise HTTPException(422, "키워드를 확인해 주세요.")
    return fetch_moodboard_image(keyword.strip(), orientation) or {}
