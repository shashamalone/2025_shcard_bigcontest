"""마케팅 AI 상담의 의도 분류와 무드보드 이미지 검색.

Streamlit 페이지(streamlit/pages/2_🪽마케팅 AI Agent.py)와 FastAPI(api/main.py)가 같이 쓴다.
키(GOOGLE_API_KEY, PEXELS_API_KEY)는 부르는 쪽이 저장소 루트 .env 를 읽어 환경변수로 넣는다.
"""
import os
import random

import requests

from pydantic import BaseModel
from typing import Literal
import json

class IntentClassification(BaseModel):
    """Intent 분류 결과"""
    task_type: Literal["종합_전략_수립", "상황_전술_제안", "콘텐츠_생성_가이드"]
    confidence: float
    reasoning: str

def classify_user_intent(user_input: str) -> IntentClassification:
    """사용자 입력 의도 분류 (초고속)"""

    try:
        from langchain_google_genai import ChatGoogleGenerativeAI  # 없으면 아래 규칙 분류로 폴백
        llm = ChatGoogleGenerativeAI(
            google_api_key=os.environ["GOOGLE_API_KEY"],
            model="gemini-3.5-flash",
            temperature=0.0,
            max_output_tokens=1024  # gemini-3.5-flash 는 답 전에 추론 토큰을 써서 150 이면 답이 잘린다(MAX_TOKENS)
        )

        prompt = f"""사용자 요청을 3가지 중 분류:

1. 종합_전략_수립: 장기 전략, STP 분석, 종합 컨설팅
2. 상황_전술_제안: 날씨/이벤트 대응, 긴급 프로모션
3. 콘텐츠_생성_가이드: SNS 콘텐츠, 인스타/블로그

입력: "{user_input}"

JSON 출력 (예시):
{{"task_type": "상황_전술_제안", "confidence": 0.9, "reasoning": "날씨 키워드 감지"}}"""
        response = llm.invoke(prompt)
        content = response.content.strip()

        # JSON 파싱
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0].strip()
        elif "```" in content:
            content = content.split("```")[1].split("```")[0].strip()

        data = json.loads(content)
        return IntentClassification(**data)

    except Exception as e:
        print(f"⚠️ LLM 분류 실패: {e}, 룰 베이스 사용")
        # 폴백: 키워드 기반
        user_lower = user_input.lower()
        if any(k in user_lower for k in ['날씨', '비', '눈', '행사', '이벤트', '긴급', '오늘', '내일']):
            return IntentClassification(task_type="상황_전술_제안", confidence=0.7, reasoning="키워드 매칭")
        elif any(k in user_lower for k in ['콘텐츠', '인스타', '블로그', '포스팅', 'sns', '해시태그']):
            return IntentClassification(task_type="콘텐츠_생성_가이드", confidence=0.7, reasoning="키워드 매칭")
        else:
            return IntentClassification(task_type="종합_전략_수립", confidence=0.6, reasoning="기본값")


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
