"""Super Graph 점검. LLM 과 날씨·행사 수집은 가짜로 바꿔 키와 네트워크 없이 돈다(agent/data 의 parquet 은 필요).

    python agent/test_graph.py

확인하는 것: 세 작업 모두 시장 분석팀 → 전략 수립팀 → 출력 순서로 돌고 그 진행이 progress_callback 으로 나간다,
messages 가 늘지 않는다, 보고서·전술 LLM 이 실패해도 시장 분석과 전략 카드는 남는다, 팀이 빈 결과를 내면 바로 끝난다.
"""
import sys
import types
import typing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # agent/ (api/main.py 와 같은 경로)

from pydantic import BaseModel  # noqa: E402

import data_store  # noqa: E402
import agents.content_agent as ca  # noqa: E402
import agents.marketing_system as ms  # noqa: E402


def fake(tp, name=""):
    """타입에 맞는 가짜 값. LLM 출력 스키마(Pydantic)를 채우는 데 쓴다."""
    origin, args = typing.get_origin(tp), typing.get_args(tp)
    if isinstance(tp, type) and issubclass(tp, BaseModel):
        return tp(**{n: fake(f.annotation, n) for n, f in tp.model_fields.items()})
    if origin is typing.Literal:
        return args[0]
    if origin in (typing.Union, types.UnionType):  # Optional[X]
        return fake(next(a for a in args if a is not type(None)), name)
    if origin is list:
        return [fake(args[0], name) for _ in range(3)]
    return {str: f"가짜 {name}", int: 1, float: 1.0, bool: True}[tp]


fail_schemas = set()  # 여기 넣은 스키마 이름은 LLM 실패(예외)로 흉내 낸다
events = []  # progress_callback 으로 나온 (메시지, 단계)
llm_at = []  # LLM 이 불린 순간의 마지막 진행 메시지
notes = []  # note_callback 으로 나온 사장님 화면용 안내


def fake_llm(schema, prompt, role, temperature=0.7, system=None, used=None):
    llm_at.append(events[-1][0])
    if used is not None:
        used.append("가짜모델")
    if schema.__name__ in fail_schemas:
        raise RuntimeError("429 RESOURCE_EXHAUSTED (가짜)")
    return fake(schema)


def fake_text(prompt, role, temperature=0.7, system=None, used=None):
    """보고서·전술 본문(긴 글) 호출의 가짜."""
    llm_at.append(events[-1][0])
    if role in fail_schemas:
        raise RuntimeError("429 RESOURCE_EXHAUSTED (가짜)")
    if used is not None:
        used.append("가짜모델")
    return "# 가짜 본문\n" + "| 지표 | 값 |\n|---|---|\n| 재방문 | 10% |\n" * 40


ms.invoke_structured = ca.invoke_structured = fake_llm
ms.invoke_text = fake_text
ms._collect_situation = lambda *a, **k: None  # 날씨·행사 API 를 부르지 않는다

# supervisor 에 들어올 때마다 messages 길이를 적는다 (예전에는 1, 2, 4 로 늘었다)
message_counts = []
_supervisor = ms.top_supervisor_node
ms.top_supervisor_node = lambda state: (message_counts.append(len(state["messages"])), _supervisor(state))[1]

STORE_ID = str(data_store.load("store_segmentation_final_re")["가맹점구분번호"].iloc[0])
TACTIC = dict(target_market_id="성수", period_start="2026-12-07", period_end="2026-12-09")


def run(task_type, store_id=STORE_ID, **kw):
    events.clear(), llm_at.clear()
    notes.clear()
    result = ms.run_marketing_system(store_id, "점검가게", task_type=task_type, progress_callback=lambda m, s: events.append((m, s)),
                                     note_callback=notes.append, **kw)
    return result, list(events)


# 1. 세 작업 모두 두 팀이 실제로 돌고, 시작/완료가 순서대로 콜백에 나간다
for task_type, out_name, out_key, kw in [("종합_전략_수립", "종합 보고서 작성", "final_report", {}),
                                         ("상황_전술_제안", "상황 전술 카드 작성", "tactical_card", TACTIC),
                                         ("콘텐츠_생성_가이드", "콘텐츠 가이드 작성", "content_guide", {})]:
    message_counts.clear()
    result, events = run(task_type, **kw)
    assert [s for _, s in events if s] == ["market", "strategy", "output"], events
    assert [m for m, _ in events][-6:] == ["시장 분석팀 시작", "시장 분석팀 완료", "전략 수립팀 시작", "전략 수립팀 완료",
                                           f"{out_name} 시작", f"{out_name} 완료"], events
    assert result["stp_output"].store_current_position and len(result["strategy_cards"]) == 3 and result[out_key], task_type
    assert message_counts == [1, 1, 1], message_counts  # supervisor 3번, messages 는 늘지 않는다
    # 시작 콜백은 그 단계가 돌기 전에 나간다(화면의 진행 중 표시가 여기에 달려 있다). LLM 은 전략·출력 단계에서 한 번씩 불린다
    assert len(llm_at) == 2 and all(m.endswith("시작") for m in llm_at), llm_at
    # 화면용 안내: 단계마다 실제 값으로 나오고, 시스템 로그 말투(팀 시작/완료)는 섞이지 않는다
    assert any("개 유형으로 나눴어요" in n or "한 무리로 보고" in n for n in notes) and any("전략 카드 3장을 만들었어요" in n for n in notes), notes
    assert notes[-1].startswith("결과를 정리했어요") and not any("팀 시작" in n for n in notes), notes
    # 화면이 그리는 구조화 결과와 모델 기록이 함께 나온다
    assert result["models"] == ["가짜모델"] * 2, result["models"]
    if task_type == "상황_전술_제안":  # 화면이 전술 본문 위에 보여 주는 상황 요약
        assert result["situation"]["summary"] and result["situation"]["period"] == ["2026-12-07", "2026-12-09"], result["situation"]

# 2. 보고서·전술 LLM 이 실패해도 잡은 끝나고, 시장 분석과 전략 카드는 남는다
fail_schemas.update({"report", "tactic"})
for task_type, out_key, kw in [("종합_전략_수립", "final_report", {}), ("상황_전술_제안", "tactical_card", TACTIC)]:
    result, events = run(task_type, **kw)
    assert "만들지 못했어요" in result[out_key] and result["selected_strategy"].title in result[out_key], result[out_key]
    assert result["stp_output"].store_current_position and len(result["strategy_cards"]) == 3
    assert events[-1][0].endswith("완료"), events
    assert task_type == "종합_전략_수립" or result["situation"]["summary"]  # 본문을 못 만들어도 수집한 상황은 남는다
fail_schemas.clear()

# 2-1. 전략 카드: 근거 칸에 자료에 없는 퍼센트가 나오면 재작성을 한 번만 요청한다. 실행안의 제안 수치는 막지 않는다
src = "재방문 손님 비중 10.9% (같은 업종 평균 25.2%)"
def draft(evidence, product="첫 구매 20% 할인 쿠폰을 제안합니다"):
    d = fake(ms.StrategyCardDraft); d.data_evidence, d.product = evidence, product
    return ms.StrategyCardsOutput(cards=[d] * 3, recommended_card=1, recommendation_reason="이유")
assert ms.unsupported_numbers(draft(["재방문 손님 비중 10.9% (같은 업종 평균 25.2%)"]), src) == []
assert ms.unsupported_numbers(draft(["타겟 비중 2042.9%"]), src) == ["2042.9%"]
answers = [draft(["배달 860%"]), draft(["여전히 40%"]), draft(["세 번째"])]
ms.invoke_structured = lambda schema, prompt, **kw: answers.pop(0)
assert ms._generate(ms.StrategyCardsOutput, src, role="strategy", temperature=0, used=[]).cards[0].data_evidence == ["여전히 40%"] and len(answers) == 1
# 항목 수가 모자라면 재작성을 요청하고, 그래도 모자라면 예외로 올려 대체 본문을 쓰게 한다
two = lambda: ms.StrategyCardsOutput(cards=[fake(ms.StrategyCardDraft)] * 2, recommended_card=1, recommendation_reason="이유")
answers = [two(), fake(ms.StrategyCardsOutput)]
assert len(ms._generate(ms.StrategyCardsOutput, "", role="strategy", temperature=0, used=[]).cards) == 3 and not answers
answers = [two(), two()]
try:
    ms._generate(ms.StrategyCardsOutput, "", role="strategy", temperature=0, used=[])
    raise AssertionError("항목 수가 끝내 모자라면 예외가 나야 한다")
except ValueError:
    pass
assert not ms._has_query("Analyze 다른이름", "가게") and ms._has_query("단골 늘리기", "가게")
ms.invoke_structured = fake_llm

# 2-2. 비교 문구: 손님 구성은 많다/적다, 성과는 강점/보완, 순위는 상위 n% 로 읽는다. 날짜는 사장님 말로
bench = dict(peer_label="같은 업종 10곳 평균", month="2024-12", scores=[dict(name="고객 충성도", store=15, avg=31), dict(name="사업 안정성", store=77, avg=71)],
             metrics=[dict(name="직장 손님 비율", store="50.0%", peer="3.3%", note=""),
                      dict(name="상권 내 매출 순위", store="57.6%", peer="28.5%", note="상위 몇 %인지, 작을수록 좋다"),
                      dict(name="재방문 손님 비중", store="10.9%", peer="25.2%", note="높을수록 단골이 많다")])
lines = ms.bench_highlights(bench)
assert lines[0] == "직장 손님 비율 50.0% — 같은 업종 10곳 평균 3.3%보다 많아요", lines
assert "상권 내 매출 순위 상위 57.6% — 같은 업종 10곳 평균(상위 28.5%)보다 뒤처져요" in lines, lines
assert "재방문 손님 비중 10.9% — 같은 업종 10곳 평균 25.2%보다 낮아서 보완이 필요해요" in lines, lines
assert lines[-1].startswith("6가지 경영 점수 중 '사업 안정성'이 가장 강하고"), lines
assert ms._period("2026-12-12", "2026-12-13") == "12월 12일~13일" and ms._period("2026-12-31", "2027-01-02") == "12월 31일~1월 2일"
assert ms._month("2024-12") == "2024년 12월"

# 3. 팀이 빈 결과를 내면 supervisor 가 재귀 한도(50)까지 다시 부르지 않고 바로 끝난다
for store_id, patch, error in [("없는번호", {}, ValueError),
                               (STORE_ID, {"strategy_4p_agent": lambda state: {**state, "strategy_cards": []}}, RuntimeError)]:
    saved = {name: getattr(ms, name) for name in patch}
    for name, fn in patch.items():
        setattr(ms, name, fn)
    message_counts.clear()
    try:
        run("종합_전략_수립", store_id=store_id)
        raise AssertionError(f"{error.__name__} 가 나야 한다")
    except error:
        assert len(message_counts) <= 2, message_counts  # 같은 팀을 다시 부르지 않았다
    finally:
        for name, fn in saved.items():
            setattr(ms, name, fn)

print("ok")
