# DashboardHome

주간 매장 리포트 화면의 대표 조합이다 — 1440×900에서 요약·추천 액션·KPI 4개와 상세 분석 그래프가 첫 화면에, 1920×1080에서는 매출 분석 줄 전체까지 들어온다.

**구성** — `StoreBar` → `PageHeader`(WEEKLY EDIT 주간 매장 리포트, 기간은 오른쪽) → `InsightHeadline` : `ActionCard` = 3 : 2 → `KpiStat` 4카드 → `SALES 매출 분석`(`TrendChart` 2/3 | `ComparePair` + `RankMeter` 한 카드 1/3) → `CUSTOMER 고객 분석`(`ChannelBars` | `DayStrip`) → `MENU 메뉴 분석`(`RankedList` 7 | 리뷰 `EmptyState` 5).

**읽는 순서** — 모든 카드가 한 이야기를 한다: 순위가 올랐다 → 화요일이 약하다 → 화요일 쿠폰을 보내자.

**Do** 블록 사이 24px, 카드 사이 12px. 스크롤을 줄이려고 글자를 더 줄이지 않는다.
