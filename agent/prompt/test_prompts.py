"""agent/prompt 템플릿 점검. 실행: python agent/prompt/test_prompts.py"""
import sys
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # agent/

import jinja2  # noqa: E402
import prompt  # noqa: E402
from prompt import render  # noqa: E402

# 1. 모든 템플릿이 문법 오류 없이 읽힌다
names = sorted(p.stem for p in Path(prompt.__file__).parent.glob("*.j2"))
assert names, "템플릿이 없다"
for name in names:
    prompt._env.get_template(f"{name}.j2")

# 2. 변수를 빠뜨리면 빈칸이 아니라 에러가 난다
try:
    render("intent_classify")
    raise AssertionError("변수 누락인데 에러가 나지 않았다")
except jinja2.UndefinedError:
    pass

# 3. 목록에 없는 채널은 Instagram 예시로 대체된다
assert render("content_channel", channel="없는채널") == render("content_channel", channel="Instagram")
assert "네이버 블로그" in render("content_channel", channel="Naver Blog")

# 4. 분석 자료 블록: 값이 있는 경우와 비어 있는 경우 (marketing_system.build_analysis_context 의 반환 모양)
bench = dict(month="2024-12", past_month="2024-06", peer_label="같은 업종 40곳 평균", grade="양호",
             metrics=[dict(name="재방문 손님 비중", store="10.9%", peer="25.2%", past=None, note="높을수록 단골이 많다")],
             scores=[dict(name="고객 충성도", store=15, avg=31)],
             features=[dict(name="경쟁 강도", value="0.96", top_pct=51, count=40, note="클수록 주변 경쟁이 세다")])
ctx = dict(
    store_name="가게", industry="카페", area="성수",
    cluster_name="군집A", cluster=NS(characteristics="성장률 높음", store_count=12),
    risk_top_pct=12.3, risk_store_count=4185, bench=bench,
    data_4p={"Product": [dict(source="운영 데이터", metrics="재방문율 22.2%", insights="배달_의존도 높음")]},
)
empty_ctx = dict(ctx, area=None, cluster=None, risk_top_pct=None, bench=None, data_4p={})

block = render("strategy_4p", ctx=ctx, has_user_query=False, user_query="")
for must in ("군집A — 성장률 높음 (같은 유형 12곳)", "위험도 상위 12.3%", "## 핵심 지표 비교 (2024-12 기준)",
             "| 재방문 손님 비중 | 10.9% | 25.2% | 자료 없음 | 높을수록 단골이 많다 |", "- 고객 충성도: 우리 가게 15점, 전체 평균 31점",
             "- 경쟁 강도: 40곳 중 상위 51%", "### Product", "재방문율 22.2% (분류: 배달_의존도 높음)"):
    assert must in block, must
assert "PC1" not in block.split("# 작성 순서")[0] and "# 사장님 요청" not in block  # 분석 용어는 자료에 싣지 않는다
empty_block = render("strategy_4p", ctx=empty_ctx, has_user_query=True, user_query="20대 타겟")
assert "데이터 없음" in empty_block and "폐업 위험:" not in empty_block and "핵심 지표 비교 (" not in empty_block
assert '# 사장님 요청\n"20대 타겟"' in empty_block

# 5. 보고서 프롬프트: 카드 3장이 모두 들어가고 추천 카드가 표시된다
cards = [NS(card_id=i, title=f"전략{i}", priority="High", positioning_concept="컨셉", expected_outcome="효과", data_evidence=["지표 1%"],
            strategy_4p=dict(product="P", price="P", place="P", promotion="P")) for i in (1, 2, 3)]
report_prompt = render("report", ctx=ctx, cards=cards, selected=cards[1], recommendation_reason="이유", has_user_query=False, user_query="")
assert all(f"## 카드 {i}: 전략{i}" in report_prompt for i in (1, 2, 3)) and report_prompt.count("← 추천") == 2  # 카드 표시 + 지침 문구

# 6. 보고서·전술·전략 프롬프트 모두 두 가지 규칙(정확한 근거, 구체적인 제안)을 싣고, 보고서 구성은 모델에게 맡긴다
assert "구성, 목차, 분량, 표와 도식은 당신이 가장 좋다고 판단하는 대로" in report_prompt
for text in (report_prompt, block):
    assert "근거는 정확하게" in text and "제안은 매우 구체적으로" in text

# 7. 상황 전술 카드: 날씨/행사/사용자 요청 분기, 렌더에서 예산 합계
base = dict(ctx=ctx, selected=cards[0], situation_summary="요약", signals_text="- 시그널", citations_text="- 출처", user_query="폭염 대응")
wx = dict(temp_mean=30, tmin=24, tmax=33, pop_mean=10, rain_mm=0.0)
weather = render("tactical_card", **base, has_weather=True, has_events=False, has_user_query=False, weather=wx)
assert "평균 기온 30°C (최저 24°C, 최고 33°C), 강수확률 평균 10%" in weather and "위 예보 수치를 그대로 반영" in weather and "근거는 정확하게" in weather
assert "폭염 대응" not in weather and "시작 전·진행 중" not in weather

events_query = render("tactical_card", **base, has_weather=False, has_events=True, has_user_query=True, weather=None)
assert "시작 전·진행 중" in events_query and '# 사장님 요청\n"폭염 대응"' in events_query and "평균 기온" not in events_query
nothing = render("tactical_card", **dict(base, signals_text="", citations_text=""), has_weather=False, has_events=False, has_user_query=False, weather=None)
assert "수집된 날씨·행사 정보가 없다" in nothing and "주요 신호:" not in nothing

assert "비용이 적게 드는 액션을 우선" in weather and "비용이 적게 드는 액션을 우선" not in render("tactical_card", **dict(base, ctx=empty_ctx), has_weather=False, has_events=False, has_user_query=False, weather=None)

# 8. 콘텐츠 프롬프트: 분석 결과가 없어도(단독 실행) 렌더된다
content = render("content_user", has_user_query=False, user_query="", ctx=None, store_name="가게", industry="카페",
                 strategy_title="", positioning_concept="", strategy_4p={}, targeting="", market_analysis="",
                 situation_summary="성수 이번 주: 우천", situation_signals=["우천 신호(강수합 12mm)"],
                 selected_channels=["Instagram"], channel_templates_str="{}")
assert "- 가맹점명: 가게" in content and "- Promotion: SNS 홍보 권장" in content and "# 분석 자료" not in content
assert "# 현재 상황\n성수 이번 주: 우천\n- 우천 신호(강수합 12mm)\n" in content

# 9. LLM 실패 대체 본문: 실패 안내와 추천 전략이 들어가고, 상황 요약은 있을 때만 나온다
fb = render("output_fallback", heading="⚡ 상황 전술 카드", what="상황 전술", selected=cards[1], recommendation_reason="", situation_summary="성수 이번 주: 우천")
assert "상황 전술을 만들지 못했어요" in fb and "## 추천 전략: 전략2" in fb and "- **상황**: 성수 이번 주: 우천" in fb and "- **Price**: P" in fb and "추천 이유" not in fb
assert "**상황**" not in render("output_fallback", heading="보고서", what="보고서 본문", selected=cards[1], recommendation_reason="이유", situation_summary="")

print(f"ok ({len(names)} templates)")
