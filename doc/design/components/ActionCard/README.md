# ActionCard

상단 오른쪽(2/5)의 추천 액션 카드다 — 흰 바탕에 2px Primary Blue(`key`) 테두리, 할 일 한 문장, 근거, 근거 숫자와 CTA를 한 줄에.

**넣을 것**
- `oe-action__eyebrow eyebrow`: NEXT ACTION · 추천 액션, 글자는 `key-text`(앞의 빨간 점은 CSS).
- `oe-action__title section-title`: 동사로 끝나는 할 일 한 문장.
- `oe-action__why body-sm`: 근거 두 문장 이내, 핵심 숫자는 `<strong class="oe-em">`(굵게 + `point-text`).
- `oe-action__foot`: 왼쪽 근거 숫자 1–2개(`numeral-md` + `meta`), 오른쪽 버튼 — 보조 `oe-btn--secondary`(#333d4b), 주 `oe-btn--primary`(#3182f6), 높이 36.

**Do** 화면에 하나. 실행 버튼은 실제로 그 일을 시작하게.
**Don't** 효과를 장담하는 예측 숫자를 쓰지 않는다 — 지난 실적만. 그림자를 더하지 않는다. 파란 테두리 카드는 화면에 하나뿐 — 다른 카드에 테두리를 주지 않는다.
