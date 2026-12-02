"""실행: python test/check_api_keys.py

기본값은 agent/.env이며 --env 경로로 변경할 수 있습니다.
Gemini는 모델 목록, Pexels는 이미지 검색, Tavily는 기본 검색을 요청합니다.
Tavily 검색은 API 크레딧을 사용할 수 있습니다. 키와 응답 본문은 출력하지 않습니다.
"""

import argparse
from pathlib import Path

import httpx
from dotenv import dotenv_values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--env", type=Path,
        default=Path(__file__).resolve().parents[1] / "agent" / ".env",
        help="읽을 .env 파일 경로 (기본: agent/.env)",
    )
    args = parser.parse_args()
    if not args.env.is_file():
        print(f"[FAIL] .env 파일 없음: {args.env}")
        return 1

    # 시스템 환경변수와 섞지 않고 지정한 .env 파일의 키 자체를 검증합니다.
    values = dotenv_values(args.env, interpolate=False)
    print(f"설정 파일: {args.env.resolve()}")
    print("실제 API 요청으로 확인합니다. Tavily는 검색 크레딧을 사용할 수 있습니다.")
    failed = False
    with httpx.Client(timeout=20, follow_redirects=False) as client:
        for name in ("GOOGLE_API_KEY", "TAVILY_API_KEY", "PEXELS_API_KEY"):
            key = (values.get(name) or "").strip()
            if not key:
                print(f"[FAIL] {name}: .env에 없거나 값이 비어 있음")
                failed = True
                continue
            print(f"[FOUND] {name}: .env에서 읽음")
            try:
                if name == "GOOGLE_API_KEY":
                    response = client.get(
                        "https://generativelanguage.googleapis.com/v1beta/models",
                        headers={"x-goog-api-key": key}, params={"pageSize": 1},
                    )
                elif name == "TAVILY_API_KEY":
                    response = client.post(
                        "https://api.tavily.com/search",
                        headers={"Authorization": f"Bearer {key}"},
                        json={"query": "coffee shop", "search_depth": "basic", "max_results": 1},
                    )
                else:
                    response = client.get(
                        "https://api.pexels.com/v1/search",
                        headers={"Authorization": key},
                        params={"query": "coffee", "per_page": 1},
                    )
            except httpx.RequestError:
                print(f"[FAIL] {name}: 네트워크 또는 연결 시간 초과; 키 유효성 확인 불가")
                failed = True
                continue

            if response.is_success:
                print(f"[PASS] {name}: API 요청 성공 (HTTP {response.status_code})")
            else:
                failed = True
                reason = {
                    400: "요청 또는 키 오류",
                    401: "인증 실패",
                    403: "키·권한·접근 제한 확인 필요",
                    429: "요청 한도 또는 사용량 제한",
                    432: "Tavily 사용량 한도 확인 필요",
                    433: "Tavily 검색 한도 확인 필요",
                }.get(response.status_code, "API 요청 실패; 서비스 상태·사용량 확인 필요")
                print(f"[FAIL] {name}: HTTP {response.status_code} ({reason})")

    print("결과: " + ("일부 항목 실패" if failed else "세 API 모두 요청 성공"))
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())



    
