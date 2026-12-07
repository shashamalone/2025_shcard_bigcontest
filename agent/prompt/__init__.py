"""LLM 프롬프트 로더. 프롬프트 문구는 이 폴더의 .j2 파일(Jinja2)에서만 고친다.

    from prompt import render
    text = render("report", store_name=..., stp=...)   # prompt/report.j2

분기(사용자 요청 유무, 날씨/이벤트)는 템플릿 안의 {% if %} 로 둔다. 코드는 값과 플래그만 넘긴다.
"""
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

_env = Environment(
    loader=FileSystemLoader(Path(__file__).parent),
    undefined=StrictUndefined,  # 변수를 빠뜨리면 빈칸으로 넘어가지 않고 에러
    keep_trailing_newline=True,
)


def render(name: str, **variables) -> str:
    """prompt/<name>.j2 를 변수로 채워 문자열로 돌려준다."""
    return _env.get_template(f"{name}.j2").render(**variables)
