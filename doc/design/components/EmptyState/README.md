# EmptyState

데이터가 모자라거나 불러오는 중일 때, 원래 그 데이터가 들어갈 카드 안에서 이유와 남은 양과 할 수 있는 일을 보여 준다.

**넣을 것** (데이터 부족)
- `eyebrow` NOT ENOUGH DATA, `card-title` 무엇이 얼마나 더 필요한지, `body-sm` 이유 한두 문장.
- `oe-progress`: 쌓인 양 / 필요한 양(`role="progressbar"`, 파란 막대), 열리는 날짜.
- `oe-btn--outline oe-btn--sm` 지금 할 수 있는 일 하나.

**불러오는 중** — `aria-busy="true"` 카드 본문에 `oe-skeleton` + `oe-skel--line | --title | --metric | --chart`, 실제와 같은 자리·크기로. 움직이지 않는다.

**Don't** 0으로 채운 차트나 "데이터 없음" 한 줄로 끝내지 않는다.
