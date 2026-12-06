# RankMeter

"N곳 중 M등"을 눈금자로 보여 주는 순위 표시다 — 내 위치는 파란 막대, 지난 위치는 점선, 상위 10% 구간은 옅은 띠.

**넣을 것**
- 루트 `figure`에 `--n`(전체 곳 수), `--top`(상위 구간 칸 수), `aria-label`에 순위 문장 전체.
- 머리: `numeral-md` 순위 + `body-sm` "/ 24곳" + 증감(계단).
- `oe-rank__track` 안에 `oe-rank__band` 하나와 `oe-rank__tick` n개(내 칸 `is-mine`, 지난 칸 `is-prev`), `oe-rank__pin`(`--pos`), 양 끝 라벨, `oe-rank__keys` 범례.

**배치** — `ComparePair`와 같은 카드, 소제목 '동네 순위'.
**Don't** 40곳이 넘으면 눈금이 뭉개진다 — 백분위 문장으로 바꾼다.
