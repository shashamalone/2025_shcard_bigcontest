# PeriodChip

기간 단위(오늘 · 이번 주 · 이번 달), 비교 조건(지역 · 업종 · 평수), 그래프 기간(6주 · 3개월 · 1년)을 고르는 28px 칩이다.

**변형**
- 선택 칩 `oe-chip` — `role="tab"` + `aria-selected`. 선택되면 `surface-inverse` 채움.
- 필터 칩 `oe-chip oe-chip--filter` — 흰 바탕 + 연한 테두리, 오른쪽 ⌄ 12px, `aria-haspopup="listbox"`.

**배치** — 기간 단위는 `PageHeader` 오른쪽, 그래프 기간은 차트 카드 머리 오른쪽.
**Don't** 칩으로 화면을 이동하지 않는다 — 그건 `SectionTabs`.
