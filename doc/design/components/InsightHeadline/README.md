# InsightHeadline

상단 왼쪽(3/5) 성과 요약 카드다 — 순위와 핵심 인사이트를 26px로, 핵심 숫자만 파랑으로 강조한다.

**넣을 것**
- `oe-summary__label label`: 이번 주 성과 요약.
- `oe-summary__title insight-title`: 순위·인사이트 한 문장, 핵심 숫자 하나만 `<span class="oe-mark">`(`key`).
- `oe-summary__dek body`: 이유 1–2문장, 핵심 말은 `oe-key`.
- `oe-summary__foot`: 왼쪽 `VerdictTag` 1–2개, 오른쪽 `meta` 데이터 기준.

**Do** `ActionCard`와 같은 줄(`oe-row--top`)에 두고 높이를 맞춘다.
**Don't** 문장 전체를 파랗게 칠하지 않는다.
