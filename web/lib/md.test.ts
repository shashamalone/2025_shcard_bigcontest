// 실행: node lib/md.test.ts (Node 22.18 이상은 .ts 를 바로 돌린다)
import assert from 'node:assert/strict';
import { md } from './md.ts';

// 표는 진짜 표가 된다
assert.equal(md('| 지표 | 값 |\n|---|:--:|\n| 재방문 | 10.9% |'),
  '<div class="jc-table"><table><thead><tr><th>지표</th><th>값</th></tr></thead><tbody><tr><td>재방문</td><td>10.9%</td></tr></tbody></table></div>');
// 제목 단계, 굵게, 인용
assert.equal(md('# 큰 제목\n### 작은 제목\n**굵게** 본문\n> 인용'), '<h3>큰 제목</h3><h4>작은 제목</h4><p><b>굵게</b> 본문</p><blockquote>인용</blockquote>');
// 해시태그 줄은 제목이 아니고, 가맹점명 가림표는 굵게가 아니다
assert.equal(md('#일식당 #릴스맛집'), '<p>#일식당 #릴스맛집</p>');
assert.equal(md('가가** 는 좋고 **진짜 굵게** 다'), '<p>가가** 는 좋고 <b>진짜 굵게</b> 다</p>');
// 목록: 번호, 중첩, 이어지는 줄
assert.equal(md('1. 첫째\n   - 시기: 1주차\n   - 지표: 재방문\n2. 둘째'), '<ol><li>첫째<ul><li>시기: 1주차</li><li>지표: 재방문</li></ul></li><li>둘째</li></ol>');
assert.equal(md('- 하나\n- 둘\n\n문단'), '<ul><li>하나</li><li>둘</li></ul><p>문단</p>');
// 태그는 글자로 나온다(주입 방지). 코드 블록은 공백을 지킨다
assert.equal(md('<script>x</script>'), '<p>&lt;script&gt;x&lt;/script&gt;</p>');
assert.equal(md('```\na   b\n```'), '<pre>a   b</pre>');
assert.equal(md(''), '');
console.log('ok');
