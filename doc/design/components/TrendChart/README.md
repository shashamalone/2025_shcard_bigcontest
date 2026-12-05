# TrendChart

시계열 그래프와 그 해석을 한 카드에 담는 추이 차트다 — 내 가게 블루 실선, 비교 집단 그레이 점선, 이번 기간에 빨간 점.

**넣을 것**
- 카드 머리: `card-title`(객단가 추이) + `meta`(최근 6주), 오른쪽에 `oe-legend`(점 · 점선)와 그래프 기간 칩.
- 인라인 SVG `viewBox="0 0 860 210"`: 그림 영역 x 0–724, 끝 라벨 x 740–. 1440px 화면에서 높이 약 212px.
  - `oe-chart__mine` + `oe-chart__dot-mine`, `oe-chart__compare` + `oe-chart__dot-compare`, 마지막 지점 `oe-chart__focus`, 두 선 사이 `oe-chart__guide`와 차이 라벨
  - 끝 라벨 `oe-chart__end` + `oe-chart__end-label`, 가로 격자 2개, 아래 축, x 라벨(`is-now`), `title`·`desc`
- 맨 아래 `InsightNote` 한두 문장.

**배치** — 상세 분석 왼쪽(2/3).
**Don't** 선 아래를 칠하지 않는다. 시리즈 4개 이상, 세로 격자를 쓰지 않는다.
