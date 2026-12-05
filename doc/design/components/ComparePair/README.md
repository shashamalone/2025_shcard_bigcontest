# ComparePair

오늘 매출을 내 가게와 동네 평균으로 나란히 놓고, 차이는 아래 `InsightNote`로 말하는 비교 블록이다.

**넣을 것** — 양쪽에 범례 점(`oe-dot` 내 가게 / `oe-dot--compare` 평균) + `body-sm` 이름, `numeral-md` 값 + 단위, `delta` 줄(기준 → 증감). 아래 `oe-note`에 차이 한 문장.

**배치** — 상세 분석 오른쪽 카드에 `RankMeter`와 함께 담는다(사이는 `oe-card__divider` + `oe-card__subhead`).
**Don't** 세 곳 이상 비교하지 않는다. 왼쪽은 항상 내 가게.
