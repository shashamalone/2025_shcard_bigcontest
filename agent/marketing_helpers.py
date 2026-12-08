"""마케팅 AI 상담의 입력 규칙(작업 종류, 실행 인자, 가맹점 목록), 의도 분류, 무드보드 이미지 검색.

Streamlit 페이지(streamlit/pages/2_🪽마케팅 AI Agent.py)와 FastAPI(api/main.py)가 같이 쓴다.
키(GOOGLE_API_KEY, PEXELS_API_KEY)는 부르는 쪽이 저장소 루트 .env 를 읽어 환경변수로 넣는다.
"""
import os
import random
import re
from datetime import date, timedelta

import requests

from pydantic import BaseModel
from typing import Literal, Optional

from prompt import render  # 프롬프트 문구는 agent/prompt/*.j2

class IntentClassification(BaseModel):
    """Intent 분류 결과"""
    task_type: Literal["종합_전략_수립", "상황_전술_제안", "콘텐츠_생성_가이드"]
    confidence: float
    reasoning: str

# ============================================================================
# 화면 입력 → 에이전트 실행 인자. 규칙은 여기 한 곳에만 둔다(api/main.py 는 부르기만 한다)
# ============================================================================
TASKS = {"strategy": "종합_전략_수립", "tactic": "상황_전술_제안", "content": "콘텐츠_생성_가이드"}
TASK_KEYS = {v: k for k, v in TASKS.items()}
MAX_PERIOD_DAYS = 31
FORECAST_DAYS = 15  # Open-Meteo 예보는 오늘+15일까지. 넘으면 API 가 400 을 내고 '상황 정보 없음' 전술이 조용히 만들어진다 (2026-12-07 실제 호출로 확인)
DEFAULT_MARKET = "성수동"

_stores = None


def stores() -> dict:
    """상담할 수 있는 가맹점: 가맹점구분번호 → {id, name, industry, area}. 처음 한 번만 읽는다."""
    global _stores
    if _stores is None:
        import data_store  # 데이터 로딩(pandas)은 목록이 필요할 때만

        df = data_store.load("store_segmentation_final_re")[["가맹점구분번호", "가맹점명", "업종", "상권"]].dropna(subset=["가맹점구분번호", "가맹점명"])
        df = df.astype(object).where(df.notna(), None)  # pd.NA, NaN → None
        _stores = {str(r[0]): {"id": str(r[0]), "name": r[1], "industry": r[2], "area": r[3]} for r in df.itertuples(index=False)}
    return _stores


def build_run_args(store: dict, task: str, query: Optional[str] = None, mode: str = "weather", region: Optional[str] = None,
                   period_start: Optional[date] = None, period_end: Optional[date] = None, situation: Optional[str] = None,
                   today: Optional[date] = None) -> dict:
    """화면 입력을 run_marketing_system 의 인자로 바꾼다. 규칙에 어긋나면 화면에 그대로 보여 줄 문구로 ValueError.

    store: stores() 의 한 항목. task: TASKS 의 키. mode, region, 기간, situation 은 상황 전술(tactic)에서만 쓴다.
    """
    if task not in TASKS:
        raise ValueError("상담 종류를 확인해 주세요.")
    query = (query or "").strip() or None
    args = {"target_store_id": store["id"], "target_store_name": store["name"], "task_type": TASKS[task], "user_query": query}
    if task != "tactic":
        return args
    if mode not in ("weather", "event"):
        raise ValueError("상황 기준은 날씨나 행사 중에서 골라 주세요.")
    today = today or date.today()
    start = period_start or today
    end = period_end or start
    if end < start or (end - start).days > MAX_PERIOD_DAYS:
        raise ValueError(f"기간은 시작일부터 {MAX_PERIOD_DAYS}일 안으로 골라 주세요.")
    last = today + timedelta(days=FORECAST_DAYS)
    if mode == "weather" and end > last:
        raise ValueError(f"날씨 예보는 {last:%m월 %d일}까지만 볼 수 있어요. 끝 날짜를 당겨 주세요.")
    keyword = "날씨" if mode == "weather" else "이벤트"
    situation = (situation or "").strip()
    if query and situation:
        query = f"{query} (상황: {situation})"  # 고민 내용이 있어도 상황 설명을 버리지 않는다
    elif not query:
        query = f"{keyword} 분석: {situation}" if situation else f"{keyword} 분석"
    args.update(
        target_market_id=(region or "").strip() or store.get("area") or DEFAULT_MARKET,  # 입력한 지역 → 가게 상권 → 기본 상권
        period_start=str(start), period_end=str(end),
        collect_mode="weather_only" if mode == "weather" else "event_only",
        user_query=query,
    )
    return args


# '비', '눈' 은 한 글자라 낱말로 쓰였을 때만 잡는다('서비스', '비용', '눈에 띄는' 제외)
_TACTIC_RE = re.compile(r"날씨|우천|장마|폭설|행사|이벤트|긴급|오늘|내일|(?<![가-힣])[비눈](?=[가이도는와오올\s]|$)")
_CONTENT_RE = re.compile(r"콘텐츠|인스타|블로그|포스팅|sns|해시태그")


def rule_intent(user_input: str) -> IntentClassification:
    """키워드 규칙 분류. LLM 분류가 실패했을 때 쓴다."""
    text = user_input.lower()
    if _TACTIC_RE.search(text):
        return IntentClassification(task_type="상황_전술_제안", confidence=0.7, reasoning="키워드 매칭")
    if _CONTENT_RE.search(text):
        return IntentClassification(task_type="콘텐츠_생성_가이드", confidence=0.7, reasoning="키워드 매칭")
    return IntentClassification(task_type="종합_전략_수립", confidence=0.6, reasoning="기본값")


def classify_user_intent(user_input: str) -> IntentClassification:
    """사용자 입력 의도 분류 (초고속)"""

    try:
        from llm import invoke_structured  # langchain 이 없거나 호출이 실패하면 아래 규칙 분류로 폴백

        return invoke_structured(IntentClassification, render("intent_classify", user_input=user_input), role="intent", temperature=0.0)

    except Exception as e:
        print(f"⚠️ LLM 분류 실패: {e}, 룰 베이스 사용")
        return rule_intent(user_input)


# ============================================================================
# Pexels API - Moodboard Image Fetching
# ============================================================================


def fetch_moodboard_image(keyword: str, orientation: str = "portrait") -> dict:
    """
    Pexels API를 사용하여 키워드에 맞는 이미지 1장 가져오기

    Args:
        keyword: 검색할 키워드
        orientation: 이미지 방향 (portrait, landscape, square)

    Returns:
        dict: 이미지 정보 (img, alt, photographer, photographer_url, avg_color)
    """
    PEXELS_API_KEY = os.getenv("PEXELS_API_KEY")  # .env 를 읽은 뒤에 불려도 되게 호출할 때 읽는다
    if not PEXELS_API_KEY:
        print("⚠️ PEXELS_API_KEY가 설정되지 않았습니다.")
        return None

    try:
        # URL 인코딩으로 한글 키워드 처리
        import urllib.parse
        encoded_keyword = urllib.parse.quote(keyword)

        url = f"https://api.pexels.com/v1/search?query={encoded_keyword}&per_page=15&page=1&orientation={orientation}"
        headers = {"Authorization": PEXELS_API_KEY}

        response = requests.get(url, headers=headers, timeout=15)

        # 상세 에러 로깅
        if response.status_code == 401:
            print(f"❌ API 인증 실패 ({keyword}): API 키가 유효하지 않습니다.")
            return None
        elif response.status_code == 429:
            print(f"⚠️ API 요청 한도 초과 ({keyword}): 잠시 후 다시 시도하세요.")
            return None

        response.raise_for_status()

        photos = response.json().get("photos", [])
        if not photos:
            print(f"⚠️ '{keyword}'에 대한 검색 결과가 없습니다. 다른 키워드로 재시도합니다.")

            # 영어로 재시도 (한글 키워드인 경우)
            if any('\uac00' <= c <= '\ud7a3' for c in keyword):
                # 일반적인 폴백 키워드 사용
                fallback_keyword = "food" if "음식" in keyword or "맛" in keyword else "lifestyle"
                encoded_fallback = urllib.parse.quote(fallback_keyword)
                url = f"https://api.pexels.com/v1/search?query={encoded_fallback}&per_page=15&page=1&orientation={orientation}"
                response = requests.get(url, headers=headers, timeout=15)
                response.raise_for_status()
                photos = response.json().get("photos", [])

                if not photos:
                    return None

        # 랜덤하게 하나 선택
        photo = random.choice(photos)

        src = photo.get("src", {})
        img_url = src.get("portrait") or src.get("large") or src.get("large2x") or src.get("medium")

        if not img_url:
            print(f"⚠️ '{keyword}' 이미지 URL을 찾을 수 없습니다.")
            return None

        return {
            "img": img_url,
            "alt": photo.get("alt") or keyword,
            "photographer": photo.get("photographer", "Unknown"),
            "photographer_url": photo.get("photographer_url", "#"),
            "avg_color": photo.get("avg_color", "#999999")
        }
    except requests.exceptions.Timeout:
        print(f"⏱️ 이미지 로딩 시간 초과 ({keyword})")
        return None
    except requests.exceptions.RequestException as e:
        print(f"❌ 네트워크 오류 ({keyword}): {str(e)}")
        return None
    except Exception as e:
        print(f"❌ 이미지 로딩 실패 ({keyword}): {str(e)}")
        return None
