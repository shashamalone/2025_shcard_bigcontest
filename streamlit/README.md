# Streamlit 화면 (이전 버전)

장사친구의 첫 화면은 Streamlit으로 만들었습니다. 지금은 Next.js 웹 화면(`web/`)으로 옮겼고, 공개 주소는 https://jangsa-chingu.vercel.app 입니다.

이 폴더는 이전 화면을 보관하는 곳입니다. 에이전트를 한 화면에서 바로 돌려 보거나 데이터를 확인할 때 쓸 수 있습니다.

| 파일 | 화면 |
|---|---|
| `app.py` | 서비스 소개 (첫 화면) |
| `pages/1_📊사장님 대시보드.py` | 가게 성적표 |
| `pages/2_🪽마케팅 AI Agent.py` | AI 마케팅 상담 |

웹 화면의 성적표 수치는 `pages/1_📊사장님 대시보드.py`의 계산 함수를 그대로 써서 만듭니다(`scripts/build_dashboard_json.py`). 이 파일의 계산식을 고치면 웹 수치도 다시 만들어야 합니다.

## 실행

저장소 맨 위 폴더에서 실행합니다. 테마 설정(`.streamlit/config.toml`)을 실행한 위치에서 찾기 때문입니다.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

python -m streamlit run streamlit/app.py
```

브라우저에서 http://localhost:8501 을 엽니다.

- **API 키**: AI 마케팅 상담 화면은 저장소 맨 위의 `.env`에 `GOOGLE_API_KEY`, `TAVILY_API_KEY`, `PEXELS_API_KEY`가 있어야 합니다. 형식은 `.env.sample`을 참고하세요.
- **데이터**: `agent/data/` 폴더에 parquet 파일이 있어야 합니다. 없으면 `DATA_BASE_URL`에서 내려받습니다(`agent/data_store.py`). 원본 CSV(저장소 맨 위 `data/`)를 바꿨다면 `python scripts/csv_to_parquet.py`로 다시 변환합니다.
