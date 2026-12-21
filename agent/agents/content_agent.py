# agents/content_agent.py
"""
Content Agent (콘텐츠 크리에이터)
- 역할: 전략팀의 채널 제안을 받아 실행 가능한 콘텐츠 가이드라인 생성
- 출력: 채널별 포스팅 형식, 카피 예시, 해시태그, 무드보드 등
"""
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field
import os
from pathlib import Path
from dotenv import dotenv_values, load_dotenv
import sys

sys.path.append(str(Path(__file__).resolve().parents[1]))  # agent/ (prompt)
from prompt import render  # 프롬프트 문구는 agent/prompt/content_*.j2
from llm import invoke_structured  # 출력은 ContentGuide 스키마로 고정

# .env 파일 로드
env_path = Path(__file__).resolve().parents[2] / '.env'  # 저장소 루트 .env
load_dotenv(dotenv_path=env_path)
# Gemini 키는 저장소 루트 .env 를 우선하고 GOOGLE_API_KEY만 사용합니다.
google_api_key = dotenv_values(env_path, interpolate=False).get("GOOGLE_API_KEY")
if google_api_key is not None:
    os.environ["GOOGLE_API_KEY"] = google_api_key

# === 데이터 모델 ===
class ChannelGuideline(BaseModel):
    """채널별 콘텐츠 가이드라인"""
    channel_name: str = Field(description="채널명 (인스타그램, 네이버블로그 등)")
    post_format: str = Field(description="포스팅 형식 (예: 릴스, 피드, 스토리)")
    visual_direction: List[str] = Field(description="시각적 방향성 키워드")
    copy_examples: List[str] = Field(description="카피라이팅 예시 3개")
    hashtags: List[str] = Field(description="필수 해시태그 리스트")
    posting_frequency: str = Field(description="추천 게시 빈도")
    best_time: str = Field(description="최적 게시 시간대")
    content_tips: List[str] = Field(description="채널 특성 맞춤 팁")


class ContentGuide(BaseModel):
    """전체 콘텐츠 가이드"""
    target_store: str = Field(description="가맹점명")
    target_audience: str = Field(description="타겟 고객층")
    brand_tone: str = Field(description="브랜드 톤앤매너")
    mood_board: List[str] = Field(description="무드보드 키워드 - 한글 (사용자 표시용)")
    mood_board_en: List[str] = Field(description="무드보드 키워드 - 영어 (이미지 API 검색용)")
    channels: List[ChannelGuideline] = Field(description="채널별 가이드라인")
    overall_strategy: str = Field(description="전체 콘텐츠 전략 요약")
    do_not_list: List[str] = Field(description="금기 사항 (피해야 할 것)")


# === Main Node ===
def content_agent_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Content Agent 노드
    - 입력: state에서 analysis_context(앞 단계 분석 결과), strategy_4p, situation 등 참조
    - 출력: {"content_guide": ContentGuide, "log": [...]}
    """
    logs = state.get("log") or []
    logs.append("[content] 콘텐츠 가이드 생성 시작")

    # ========================================
    # Step 1: 입력 데이터 수집
    # ========================================
    store_name = state.get("target_store_name", "가맹점")
    industry = state.get("industry", "일반 음식점")

    # 🔥 사용자 선택 채널 가져오기
    selected_channels = state.get("content_channels", ["Instagram", "Naver Blog"])
    logs.append(f"[content] 선택된 채널: {selected_channels}")

    # 🔥 사용자 요청 가져오기
    user_query = state.get("user_query", "")
    if user_query and user_query.strip():
        logs.append(f"[content] 사용자 요청: {user_query}")

    # 전략팀 산출물 (추천 전략 카드)
    strategy_4p = state.get("strategy_4p") or {}

    # 분석팀 산출물
    targeting = state.get("targeting_positioning", "")
    market_analysis = state.get("market_customer_analysis", "")

    # 상황 정보 (방어 코드)
    situation = state.get("situation", {})
    if situation and isinstance(situation, dict):
        situation_summary = situation.get("summary") or "특이 상황 없음"
        situation_signals = [s.get("description") for s in (situation.get("signals") or [])[:3] if s.get("description")]
    else:
        situation_summary = "특이 상황 없음"
        situation_signals = []

    # ========================================
    # Step 2: LLM 프롬프트 구성 (문구는 prompt/content_*.j2)
    # ========================================
    has_user_query = bool(user_query and user_query.strip() and user_query != f"Analyze {store_name}")

    # 🔥 선택된 채널마다 JSON 예시를 하나씩 붙인다
    channel_templates_str = ",\n    ".join(
        "{" + render("content_channel", channel=ch) + "}"
        for ch in selected_channels
    )

    system_prompt = render("content_system")
    user_prompt = render(
        "content_user",
        has_user_query=has_user_query,
        user_query=user_query,
        ctx=state.get("analysis_context"),  # marketing_system.build_analysis_context(), 없으면 가맹점명·업종만 쓴다
        store_name=store_name,
        industry=industry,
        strategy_title=state.get("strategy_title", ""),
        positioning_concept=state.get("positioning_concept", ""),
        strategy_4p=strategy_4p,
        targeting=targeting,
        market_analysis=market_analysis,
        situation_summary=situation_summary,
        situation_signals=situation_signals,
        selected_channels=selected_channels,
        channel_templates_str=channel_templates_str,
    )

    # ========================================
    # Step 3: LLM 호출
    # ========================================
    try:
        content_guide = invoke_structured(ContentGuide, user_prompt, role="content", temperature=0.7, system=system_prompt,
                                           used=state.get("models_used"))  # 부르는 쪽 목록에 실제 모델 이름을 덧붙인다

        logs.append(f"[content] 가이드 생성 완료: {len(content_guide.channels)}개 채널")
        
        return {
            "content_guide": content_guide.dict(),
            "log": logs
        }
        
    except Exception as e:
        logs.append(f"[content] 생성 실패: {e}")
        
        # Fallback: 기본 가이드
        fallback_guide = ContentGuide(
            target_store=store_name,
            target_audience="일반 고객",
            brand_tone="친근한, 따뜻한",
            mood_board=["아늑한 분위기", "신선한 음식", "따뜻한 조명", "자연스러운 재료", "일상적인 느낌"],
            mood_board_en=["cozy atmosphere", "fresh food", "warm lighting", "natural ingredients", "daily life"],
            channels=[
                ChannelGuideline(
                    channel_name="인스타그램",
                    post_format="피드 + 스토리",
                    visual_direction=["음식 사진", "가게 분위기"],
                    copy_examples=[
                        f"{store_name}에서 특별한 하루 시작하세요!",
                        "오늘의 추천 메뉴를 소개합니다",
                        "고객님들의 사랑에 감사드립니다"
                    ],
                    hashtags=["#맛집", "#일상", "#데일리"],
                    posting_frequency="주 2-3회",
                    best_time="점심/저녁 시간대",
                    content_tips=["정기적 업로드", "고객 소통 중요"]
                )
            ],
            overall_strategy=f"{store_name}의 일상적 매력을 SNS로 전달",
            do_not_list=["과장 광고", "부정적 표현"]
        )
        
        return {
            "content_guide": fallback_guide.dict(),
            "log": logs
        }


# === 채널별 템플릿 생성 헬퍼 ===
def generate_channel_display_template(guide: ChannelGuideline) -> str:
    """
    채널별 표시용 템플릿 생성 (모든 채널 지원)

    Args:
        guide: ChannelGuideline 객체

    Returns:
        채널별 포맷팅된 템플릿 문자열
    """
    channel_emoji = {
        "인스타그램": "📸",
        "Instagram": "📸",
        "네이버 블로그": "📝",
        "Naver Blog": "📝",
        "유튜브 쇼츠": "🎥",
        "YouTube Shorts": "🎥",
        "틱톡": "🎵",
        "TikTok": "🎵",
        "카카오톡 채널": "💬",
        "카카오톡": "💬"
    }

    emoji = channel_emoji.get(guide.channel_name, "📱")

    template = f"""
{emoji} {guide.channel_name} 콘텐츠 가이드

## 포스팅 형식
{guide.post_format}

## 시각적 방향
{', '.join(guide.visual_direction)}

## 카피/제목 예시
{chr(10).join(f"{i+1}. {ex}" for i, ex in enumerate(guide.copy_examples))}

## 해시태그/키워드
{' '.join(f'#{tag}' if not tag.startswith('#') else tag for tag in guide.hashtags[:15])}

## 게시 빈도
{guide.posting_frequency}

## 최적 게시 시간
{guide.best_time}

## 콘텐츠 팁
{chr(10).join(f"• {tip}" for tip in guide.content_tips)}
"""
    return template


# 레거시 호환성 유지
def generate_instagram_template(guide: ChannelGuideline) -> str:
    """인스타그램 포스팅 템플릿 생성 (레거시)"""
    return generate_channel_display_template(guide)


def generate_blog_template(guide: ChannelGuideline) -> str:
    """블로그 포스팅 템플릿 생성 (레거시)"""
    return generate_channel_display_template(guide)


# === 테스트용 ===
if __name__ == "__main__":
    test_state = {
        "target_store_name": "성수 브런치 카페",
        "industry": "카페",
        "content_channels": ["Instagram"],  # 🔥 인스타그램만 선택
        "strategy_4p": {
            "promotion": "인스타그램 릴스 + 네이버 블로그로 2030 직장인 타겟 홍보"
        },
        "targeting_positioning": "직장인 밀집 지역, 런치/브런치 수요 높음",
        "market_customer_analysis": "평일 점심 시간대 매출 집중",
        "situation": {
            "summary": "주변 팝업스토어 이벤트 예정"
        },
        "log": []
    }

    result = content_agent_node(test_state)
    print("=== Content Guide ===")
    guide = result["content_guide"]
    print(f"타겟: {guide['target_audience']}")
    print(f"톤앤매너: {guide['brand_tone']}")
    print(f"\n무드보드 (한글): {', '.join(guide['mood_board'])}")
    print(f"무드보드 (영어): {', '.join(guide['mood_board_en'])}")
    print(f"\n채널 수: {len(guide['channels'])}")

    for ch in guide["channels"]:
        print(f"\n[{ch['channel_name']}]")
        print(f"  형식: {ch['post_format']}")
        print(f"  시각 방향: {', '.join(ch['visual_direction'][:3])}...")
        print(f"  해시태그: {', '.join(ch['hashtags'][:5])}...")
        print(f"  게시 빈도: {ch['posting_frequency']}")
        print(f"  최적 시간: {ch['best_time']}")
