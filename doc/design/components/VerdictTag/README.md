# VerdictTag

판단을 한두 단어로 붙이는 옅은 바탕 태그(24px)와, NEW·실시간 같은 작은 플래그다.

**변형**
- `oe-tag` — 평소와 비슷(회색).
- `oe-tag--good` — 좋은 흐름(`key-weak` + `key-text`).
- `oe-tag--watch` — 살펴보세요(`point-weak` + `point-text`).
- `oe-tag--urgent` — 지금 확인(`surface-inverse`). 한 화면에 하나.
- `oe-flag`, `oe-flag--key`, `oe-flag--point` — 16px 플래그.

**넣을 것** — 태그는 `chip` 타입 클래스, 플래그는 `flag`. 판단은 반드시 단어로.
**Don't** 한 줄에 태그를 셋 이상 늘어놓지 않는다.
