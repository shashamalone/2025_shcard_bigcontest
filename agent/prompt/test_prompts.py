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

# 4. 분석 결과 블록: 값이 있는 경우와 비어 있는 경우 (marketing_system.build_analysis_context 의 반환 모양)
ctx = dict(
    store_name="가게", industry="카페", area="성수",
    axes=[dict(name="PC1", score=1.234, interpretation="생존 vs 이탈", features="생존개월수(0.56)"),
          dict(name="PC2", score=-1.0, interpretation="매출 vs 적합도", features="")],
    cluster_name="군집A", cluster=NS(characteristics="성장률 높음", store_count=12),
    competitors=[dict(store_name="옆집", cluster="군집A", distance=0.2)],
    white_space=NS(pc1_coord=1.0, pc2_coord=2.0, opportunity_score=0.5),
    risk_top_pct=12.3, risk_store_count=4185,
    data_4p={"Product": [dict(source="운영 데이터", metrics="재방문율 22.2%", insights="만족도 중간")]},
)
empty_ctx = dict(ctx, area=None, cluster=None, competitors=[], white_space=None, risk_top_pct=None, data_4p={})

block = render("strategy_4p", ctx=ctx, has_user_query=False, user_query="")
for must in ("PC1 점수 1.23: 생존 vs 이탈 (주요 요인: 생존개월수(0.56))", "군집A — 성장률 높음 (매장 12곳)", "옆집 (군집A, 거리 0.2)",
             "위험도 상위 12.3%", "### Product", "재방문율 22.2% → 판단: 만족도 중간"):
    assert must in block, must
empty_block = render("strategy_4p", ctx=empty_ctx, has_user_query=True, user_query="20대 타겟")
assert "데이터 없음" in empty_block and "폐업 위험" not in empty_block.split("# 작성 원칙")[0] and "20대 타겟" in empty_block

# 5. 보고서 프롬프트: 카드 3장이 모두 들어가고 추천 카드가 표시된다
cards = [NS(card_id=i, title=f"전략{i}", priority="High", positioning_concept="컨셉", expected_outcome="효과", data_evidence=["지표 1%"],
            strategy_4p=dict(product="P", price="P", place="P", promotion="P")) for i in (1, 2, 3)]
report_prompt = render("report", ctx=ctx, cards=cards, selected=cards[1], recommendation_reason="이유", has_user_query=False, user_query="")
assert all(f"## 카드 {i}: 전략{i}" in report_prompt for i in (1, 2, 3)) and report_prompt.count("← 추천") == 2  # 카드 표시 + 지침 문구

# 6. 보고서 렌더: 목차가 고정으로 나온다
report = NS(summary="요약", diagnosis=["진단"], stp_interpretation="해석", alternatives=["대안"], risks=["주의"],
            recommended_strategy=NS(product="P", price="P", place="P", promotion="P"),
            action_plan=[NS(action="쿠폰", timing="1주차", kpi="재방문율")])
md = render("report_render", report=report, ctx=empty_ctx, selected=cards[1], recommendation_reason="")
headings = [line for line in md.split("\n") if line.startswith("## ")]
assert headings == ["## 1. 요약", "## 2. 가맹점 개요", "## 3. 현황 진단", "## 4. 시장 내 위치 해석", "## 5. 추천 전략: 전략2",
                    "## 6. 대안 전략", "## 7. 실행 계획", "## 8. 리스크와 주의점", "## 9. 데이터 근거"], headings

# 7. 상황 전술 카드: 날씨/이벤트/사용자 요청 분기, 렌더에서 예산 합계
base = dict(ctx=ctx, selected=cards[0], situation_summary="요약", signals_text="시그널", citations_text="출처",
            user_query="폭염 대응", temp_mean=30, pop_mean=10)
weather = render("tactical_card", **base, has_weather=True, has_events=False, has_user_query=False)
assert "날씨 기반 전략" in weather and "이벤트 중심 전략" not in weather
assert "기온 30°C" in weather and "폭염 대응" not in weather

events_query = render("tactical_card", **base, has_weather=False, has_events=True, has_user_query=True)
assert "이벤트 중심 전략" in events_query and '**"폭염 대응"**' in events_query and "기온 30°C" not in events_query

card = NS(headline="한 줄", expected_sales="a", expected_new_customers="b", expected_revisit="c",
          actions=[NS(name=f"액션{i}", how="h", store_basis="s", situation_link="l", expected_effect="e", budget_manwon=10 * i) for i in (1, 2, 3)])
assert "**총 예산**: 60만원" in render("tactical_render", card=card, ctx=ctx, selected=cards[0], situation_summary="요약")

# 8. 콘텐츠 프롬프트: 분석 결과가 없어도(단독 실행) 렌더된다
content = render("content_user", has_user_query=False, user_query="", ctx=None, store_name="가게", industry="카페",
                 strategy_title="", positioning_concept="", strategy_4p={}, targeting="", market_analysis="",
                 situation_summary="성수 이번 주: 우천", situation_signals=["우천 신호(강수합 12mm)"],
                 selected_channels=["Instagram"], channel_templates_str="{}")
assert "- 가맹점명: 가게" in content and "- Promotion: SNS 홍보 권장" in content and "# 분석 결과" not in content
assert "# 현재 상황\n성수 이번 주: 우천\n- 우천 신호(강수합 12mm)\n" in content

# 9. LLM 실패 대체 본문: 실패 안내와 추천 전략이 들어가고, 상황 요약은 있을 때만 나온다
fb = render("output_fallback", heading="⚡ 상황 전술 카드", what="상황 전술", selected=cards[1], recommendation_reason="", situation_summary="성수 이번 주: 우천")
assert "상황 전술을 만들지 못했어요" in fb and "## 추천 전략: 전략2" in fb and "- **상황**: 성수 이번 주: 우천" in fb and "- **Price**: P" in fb and "추천 이유" not in fb
assert "**상황**" not in render("output_fallback", heading="보고서", what="보고서 본문", selected=cards[1], recommendation_reason="이유", situation_summary="")

print(f"ok ({len(names)} templates)")
