# Button

주 CTA(#3182f6), 보조 CTA(#333d4b), 테두리 버튼, 회색 '더보기', 원형 이동 버튼으로 된 높이 32–36px의 버튼 세트다.

**변형**
- `oe-btn--primary` — 화면의 주된 실행 하나. `key` 바탕, `on-key` 글자, 36px, `radius-md`.
- `oe-btn--secondary` — 추천 액션 카드 안의 보조 실행. `action-secondary` 바탕.
- `oe-btn--outline` — 흰 카드 위 보조 실행. `rule` 테두리.
- `oe-btn--more` — 카드 맨 아래 전폭 40px '더보기 →'. `surface-sunken` 바탕.
- `oe-btn--round` — 32px 원형 ‹ ›. `aria-label` 필수.
- `oe-btn--sm` — 32px 높이로 줄인다.

**넣을 것** — `<button type="button" class="oe-btn oe-btn--… label">`, 동사로 시작하는 2–6자.

**상태** — 호버·눌림: 주 `key-hover`, 보조 `action-secondary-hover`, 테두리 버튼 테두리 `field-border`·눌림 `surface-sunken`. 비활성 `surface-sunken` + `muted`. 포커스 2px `focus-ring`.

**접근성** — 스펙의 #3182f6 위 흰 글자는 3.7:1이다. 엄격한 기준이 필요하면 주 CTA 바탕을 `key-hover`로.
**Don't** 주 CTA를 한 화면에 둘 이상 두지 않는다. `point`로 버튼을 칠하지 않는다.
