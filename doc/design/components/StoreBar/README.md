# StoreBar

가게 선택, 화면 탭, 데이터 시각을 한 줄(56px)에 담는 상단 바다.

**넣을 것**
- 왼쪽 `oe-topbar__store`: 가게 선택 필터 칩(`label`, 오른쪽 ⌄).
- 가운데 `SectionTabs`: 홈 · 매출 · 고객 · 상권 · 리뷰.
- 오른쪽 `oe-topbar__status meta`: `oe-flag--key` '실시간'과 마지막 업데이트 시각.

**Don't** 분석 기간을 여기에 두지 않는다 — 기간은 `PageHeader` 오른쪽이 맡는다. 지표나 알림 배지를 넣지 않는다.
