# Card

연회색 페이지 위에 관련된 정보를 한데 담는 흰 상자다 — 반경 16px, 안쪽 여백 20px, 그림자·테두리 없음.

**넣을 것**
- `oe-card__head`(선택): 왼쪽 `oe-card__title card-title` + `oe-card__sub meta`(같은 줄), 오른쪽 `oe-card__aside`에 범례·칩·`oe-card__link`. 머리 아래 선은 없다.
- `oe-card__body`: 내용. 결론이 있으면 맨 아래 `InsightNote`. 두 묶음을 한 카드에 담을 때는 `<hr class="oe-card__divider">` + `oe-card__subhead`(`label` 소제목 + `meta`).

```html
<section class="oe-card">
  <header class="oe-card__head">
    <div class="oe-card__heading"><h3 class="oe-card__title card-title">잘 팔린 메뉴</h3><p class="oe-card__sub meta">이번 주 매출 순</p></div>
    <div class="oe-card__aside"><a class="oe-card__link meta" href="…">전체 보기</a></div>
  </header>
  <div class="oe-card__body">…</div>
</section>
```

**배치** — 카드 사이 `space-12`. 줄 구성은 `oe-row--top`(3 : 2, 높이 맞춤), `oe-row--detail`(2 : 1), `oe-row--half`, `oe-row--wide-left`(7 : 5) — 상단 줄 말고는 카드가 자기 높이만큼만.

**Don't** 카드 안에 카드를 넣지 않는다. 그림자, 색 테두리, `min-height`를 주지 않는다.
