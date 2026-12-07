"""Gemini 호출을 한 곳에 모은다. 에이전트는 자유 텍스트가 아니라 스키마(Pydantic) 객체를 돌려받는다.

    from llm import invoke_structured
    cards = invoke_structured(StrategyCardsOutput, prompt, temperature=0.7)

키(GOOGLE_API_KEY)는 부르는 쪽이 저장소 루트 .env 를 읽어 환경변수로 넣는다.
"""
import os
from typing import Optional, Type, TypeVar

from pydantic import BaseModel

MODEL_NAME = "gemini-3.5-flash"

T = TypeVar("T", bound=BaseModel)


def invoke_structured(schema: Type[T], prompt: str, temperature: float = 0.7, system: Optional[str] = None) -> T:
    """프롬프트를 보내고 schema 객체로 돌려받는다. 스키마에 맞는 답이 없으면 예외를 낸다."""
    # 지연 import: marketing_helpers 는 langchain 이 없어도 규칙 분류로 폴백한다
    from langchain_google_genai import ChatGoogleGenerativeAI

    llm = ChatGoogleGenerativeAI(google_api_key=os.environ["GOOGLE_API_KEY"], model=MODEL_NAME, temperature=temperature)
    messages = ([("system", system)] if system else []) + [("human", prompt)]
    result = llm.with_structured_output(schema).invoke(messages)
    if result is None:
        raise ValueError(f"{schema.__name__}: 모델이 구조화 출력을 돌려주지 않았다")
    return result
