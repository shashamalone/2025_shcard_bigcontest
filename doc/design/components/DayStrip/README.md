# DayStrip

요일별 내 가게 막대(블루)와 동네 평균 점선 눈금을 겹쳐, 평균과 가장 다른 요일 하나를 빨간 막대로 짚는 차트다.

**넣을 것**
- 카드 머리: `card-title`(요일별 주문) + `meta`, 오른쪽에 범례(점 · 점선 · 빨간 점).
- 7개 `oe-day`(`--v` 값/최댓값, `--avg` 평균/최댓값) 안에 `oe-day__bar`, `oe-day__avg`. 아래 `oe-days__labels`에 요일과 건수. 짚는 요일은 막대·라벨 모두 `is-focus`.
- 맨 아래 `InsightNote`(`oe-note--attention`).

**Don't** 막대 위에 숫자를 올리지 않는다 — 숫자는 아래 라벨에.
