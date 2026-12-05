# KpiStat

매출, 주문, 객단가, 다시 온 손님을 같은 구조의 독립 카드 4개로 한 줄에 놓는 핵심 지표다.

**구조** (카드마다, 위에서 아래로) — `label` 지표명 → `metric` 수치(30px) + `oe-unit` 단위(14px) → `delta` 줄(`meta` '지난주보다' + `oe-delta`) → `meta` 동네 평균(빈 점).

```html
<div class="oe-kpis">
  <section class="oe-kpi" aria-label="이번 주 매출">
    <p class="oe-kpi__label label">이번 주 매출</p>
    <p class="oe-kpi__value metric">1,540<span class="oe-unit">만원</span></p>
    <p class="oe-kpi__delta delta"><span class="oe-kpi__basis meta">지난주보다</span><span class="oe-delta oe-delta--up">86만원<span class="oe-sr">증가</span></span></p>
    <p class="oe-kpi__compare meta"><span class="oe-dot oe-dot--compare"></span>동네 평균 1,320만원</p>
  </section>
  …
</div>
```

**배치** — `repeat(4, minmax(0, 1fr))`, 간격 12px, 안쪽 여백 16px. 900px 이하 2열, 520px 이하 1열.
**Don't** 칸마다 다른 정보 구조를 쓰지 않는다. 비교 기준 없는 칸을 만들지 않는다.
