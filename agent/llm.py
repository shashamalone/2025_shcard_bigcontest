"""Gemini 호출을 한 곳에 모은다. 에이전트는 자유 텍스트가 아니라 스키마(Pydantic) 객체를 돌려받는다.

    from llm import invoke_structured
    cards = invoke_structured(StrategyCardsOutput, prompt, role="strategy", temperature=0.7)

역할(role)마다 모델 목록을 쓴다. 첫 모델이 할당량 초과(429)나 과부하(503)면 다음 모델로 넘어간다(무료 한도는 모델별로 따로).
.env 의 GEMINI_MODEL_<ROLE>(쉼표로 구분)로 목록을 바꿀 수 있다. 예) GEMINI_MODEL_STRATEGY=gemini-3.1-flash-lite
키(GOOGLE_API_KEY)는 부르는 쪽이 저장소 루트 .env 를 읽어 환경변수로 넣는다.
"""
import os
from typing import List, Optional, Type, TypeVar

from pydantic import BaseModel

# 역할별 모델: [기본, 대체...]. 기본은 gemini-3.5-flash, 의도 분류만 모든 요청의 입구라 가장 가벼운 Lite 로 빠르게 끝낸다.
# 의도 분류는 실패하면 부르는 쪽이 규칙 분류로 넘어가므로 3.5 Flash(하루 20회)를 대체로 쓰지 않는다.
# 2026-12-07 실제 호출에서 실패해 뺀 모델: gemini-3.8-flash·gemini-3.6-flash(503 과부하·504 시간 초과), gemini-2.5-flash-lite(404 신규 사용자 불가)
DEFAULT_MODEL = "gemini-3.5-flash"
LITE_MODEL = "gemini-3.1-flash-lite"
MODELS = {
    "intent": [LITE_MODEL],
    "strategy": [DEFAULT_MODEL, LITE_MODEL],
    "report": [DEFAULT_MODEL, LITE_MODEL],
    "tactic": [DEFAULT_MODEL, LITE_MODEL],
    "content": [DEFAULT_MODEL, LITE_MODEL],
}
# 한 번 호출의 제한 시간(초). 의도 분류가 늦으면 부르는 쪽이 규칙 분류로 넘어간다
TIMEOUTS = {"intent": 10}
DEFAULT_TIMEOUT = 120

T = TypeVar("T", bound=BaseModel)


def models_for(role: str) -> List[str]:
    """역할의 모델 목록. .env 의 GEMINI_MODEL_<ROLE> 이 있으면 그것을 쓴다."""
    if role not in MODELS:
        raise ValueError(f"모르는 역할: {role} (가능: {', '.join(MODELS)})")
    override = os.environ.get(f"GEMINI_MODEL_{role.upper()}", "")
    names = [m.strip() for m in override.split(",") if m.strip()]
    return names or MODELS[role]


def _is_quota_error(e: Exception) -> bool:
    """할당량 초과(429)나 과부하(503 high demand)인가. 다른 모델은 여유가 있을 수 있다. google.api_core 가 없을 때도 메시지로 판단한다."""
    try:
        from google.api_core.exceptions import ResourceExhausted, ServiceUnavailable
        if isinstance(e, (ResourceExhausted, ServiceUnavailable)):
            return True
    except ImportError:
        pass
    return any(s in str(e) for s in ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE"))


def _call(model: str, schema: Type[T], messages, temperature: float, timeout: float):
    # 지연 import: marketing_helpers 는 langchain 이 없어도 규칙 분류로 폴백한다
    from langchain_google_genai import ChatGoogleGenerativeAI

    llm = ChatGoogleGenerativeAI(google_api_key=os.environ["GOOGLE_API_KEY"], model=model, temperature=temperature)
    # timeout, retry 는 Google API 호출까지 그대로 전달된다. retry=None: API 쪽 자체 재시도를 꺼서 429 를 바로 받는다
    # shortcut: langchain-google-genai 2.0.8 은 자체 재시도(최대 2회)를 끌 수 없다, 패키지를 올리면 max_retries 로 끈다
    return llm.with_structured_output(schema).invoke(messages, timeout=timeout, retry=None)


def invoke_structured(schema: Type[T], prompt: str, role: str, temperature: float = 0.7, system: Optional[str] = None) -> T:
    """프롬프트를 보내고 schema 객체로 돌려받는다. 429·503 이면 다음 모델로, 다른 오류나 모델이 다 막히면 예외를 낸다."""
    messages = ([("system", system)] if system else []) + [("human", prompt)]
    timeout = TIMEOUTS.get(role, DEFAULT_TIMEOUT)
    models = models_for(role)
    for i, model in enumerate(models):
        try:
            result = _call(model, schema, messages, temperature, timeout)
        except Exception as e:
            if _is_quota_error(e) and i + 1 < len(models):
                print(f"⚠️ {model} 할당량 초과·과부하, {models[i + 1]} 로 대체")
                continue
            raise
        if result is None:
            raise ValueError(f"{schema.__name__}: {model} 이 구조화 출력을 돌려주지 않았다")
        return result


if __name__ == "__main__":
    # 자체 점검 (API 호출 없음): 역할별 목록, 429 대체, 429 가 아닌 오류는 그대로 올라가는지
    class _Ping(BaseModel):
        answer: str

    calls = []

    def _fake(fail):
        def call(model, schema, messages, temperature, timeout):
            calls.append((model, timeout))
            if model in fail:
                raise fail[model]
            return schema(answer=model)
        return call

    _call = _fake({DEFAULT_MODEL: RuntimeError("429 RESOURCE_EXHAUSTED")})
    assert invoke_structured(_Ping, "hi", role="strategy").answer == LITE_MODEL
    assert calls == [(DEFAULT_MODEL, 120), (LITE_MODEL, 120)]

    calls.clear()
    _call = _fake({})
    assert invoke_structured(_Ping, "hi", role="intent").answer == LITE_MODEL
    assert calls == [(LITE_MODEL, 10)]

    _call = _fake({m: RuntimeError("429") for m in MODELS["content"]})
    try:
        invoke_structured(_Ping, "hi", role="content")
        raise AssertionError("모든 모델이 429 면 예외가 나야 한다")
    except RuntimeError:
        pass

    calls.clear()
    _call = _fake({DEFAULT_MODEL: ValueError("bad schema")})
    try:
        invoke_structured(_Ping, "hi", role="report")
        raise AssertionError("429 가 아닌 오류는 대체하지 않는다")
    except ValueError:
        assert calls == [(DEFAULT_MODEL, 120)]

    assert _is_quota_error(RuntimeError("503 This model is currently experiencing high demand"))
    assert all(m in (DEFAULT_MODEL, LITE_MODEL) for chain in MODELS.values() for m in chain), "실패한 모델이 목록에 있다"
    os.environ["GEMINI_MODEL_TACTIC"] = f"{LITE_MODEL}, {DEFAULT_MODEL}"
    assert models_for("tactic") == [LITE_MODEL, DEFAULT_MODEL]
    print("llm.py 자체 점검 통과")
