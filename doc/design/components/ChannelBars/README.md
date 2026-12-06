# ChannelBars

유입 채널별 비중과 변화를 회색 막대 목록으로 보여 주고, 눈여겨볼 하나만 빨간 막대로 짚는다.

**넣을 것**
- 카드 머리: `card-title`(유입 채널) + `meta`, 오른쪽에 막대 기준(`meta`).
- 행마다 `body` 이름, `oe-bar__track` 안 `oe-bar__fill`(`--v`: 가장 큰 채널 대비 0–1), `label` 비중, `delta` 증감(%p). 짚을 행에 `is-focus` + `oe-flag--point`.
- 맨 아래 `InsightNote`.

**Do** 큰 순서로, "기타"는 맨 아래. 7행 이하.
**Don't** `is-focus`를 두 행 이상에 쓰지 않는다.
