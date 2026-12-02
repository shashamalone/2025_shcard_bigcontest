# agent/ — 작업 규칙

이 폴더에서 코드를 쓰거나 고칠 때는 기본으로 **ponytail** 스킬(full)을 쓴다. Claude Code는 `/ponytail`로 켠다.

- 가장 작으면서 완결된 변경을 고른다. 요청받지 않은 기능, 옵션, 추상화, "나중을 위한" 코드는 만들지 않는다.
- 새로 만들기 전에 기존 코드를 재사용한다: `agents/marketing_system.py`(Super Graph), `data_mapper_for_4p.py`(4P 데이터), `tools/`(Tavily, Open-Meteo).
- 버그는 공유 코드에서 원인을 한 번 고친다. 고치기 전에 호출부를 grep 한다.
- 새로 넣는 비자명한 로직에는 작은 테스트나 assert 하나를 남긴다.
- 한계가 있는 지름길에는 `# shortcut: <한계>, <언제 고칠지>` 주석을 단다.
- 줄이면 안 되는 것: 입력 검증, 데이터 손실을 막는 에러 처리, API 키 보안(`agent/.env`는 커밋 금지).
- 답변 끝에는 생략한 것과 확인하지 않은 것을 한두 줄로 적는다.

## 실행

```bash
pip install -r requirements.txt
streamlit run agent/app.py  # 저장소 루트에서 실행
```

구조도: `output/architecture/agent_architecture.{puml,pptx}`
