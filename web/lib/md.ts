// 에이전트 결과와 성적표 문구의 마크다운을 HTML 로 바꾼다. 먼저 escape 하고 아래 블록만 태그로 만든다(속성 없는 태그뿐이라 주입 위험이 없다).
// 지원: 제목, 굵게, 목록(중첩, 번호), 표, 인용, 코드 블록. 링크와 이미지는 글자 그대로 둔다.
// 점검: node lib/md.test.ts

// 원본 문구의 이모지는 화면에서 뺀다 (디자인 시스템: 이모지를 쓰지 않는다)
export const plain = (s = '') => s.replace(/[\p{Extended_Pictographic}️]/gu, '').replace(/ {2,}/g, ' ').trim();
const esc = (s: string) => s.replace(/[&<>]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' })[c] as string);
// 굵게는 ** 바로 안쪽이 글자일 때만. 가맹점명 가림표(가가** 는)가 굵게로 읽히지 않게 한다
const inline = (s: string) => esc(plain(s)).replace(/&lt;(\/?)b&gt;/g, '<$1b>').replace(/\*\*(?=\S)([^*\n]+?)(?<=\S)\*\*/g, '<b>$1</b>').replace(/(^|\s)\*(?=\S)([^*\n]+?)(?<=\S)\*(?=\s|$)/g, '$1$2');
const cells = (line: string) => line.trim().replace(/^\||\|$/g, '').split('|').map(c => inline(c));
const LIST = /^(\s*)([-•*]|\d+[.)])\s+(.*)$/;

export function md(src = ''): string {
  const lines = src.replace(/\r/g, '').split('\n');
  const out: string[] = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    const t = line.trim();
    if (!t || /^-{3,}$/.test(t)) { i++; continue; }
    if (t.startsWith('```')) {  // 코드 블록: 공백을 그대로 둔다(글자로 그린 표)
      const body: string[] = [];
      for (i++; i < lines.length && !lines[i].trim().startsWith('```'); i++) body.push(esc(lines[i]));
      i++; out.push(`<pre>${body.join('\n')}</pre>`); continue;
    }
    if (t.startsWith('|') && /^\|?[\s:|-]+\|[\s:|-]*$/.test((lines[i + 1] ?? '').trim()) && lines[i + 1].includes('-')) {
      const head = cells(t);
      const rows: string[][] = [];
      for (i += 2; i < lines.length && lines[i].trim().startsWith('|'); i++) rows.push(cells(lines[i]));
      out.push(`<div class="jc-table"><table><thead><tr>${head.map(c => `<th>${c}</th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr>${r.map(c => `<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`);
      continue;
    }
    const h = t.match(/^(#{1,6})\s+(.+)$/);  // # 뒤에 빈칸이 있어야 제목이다. 해시태그 줄(#맛집 #릴스)은 제목이 아니다
    if (h) { out.push(`<h${h[1].length <= 2 ? 3 : 4}>${inline(h[2])}</h${h[1].length <= 2 ? 3 : 4}>`); i++; continue; }
    if (t.startsWith('>')) {
      const body: string[] = [];
      for (; i < lines.length && lines[i].trim().startsWith('>'); i++) body.push(inline(lines[i].trim().replace(/^>\s?/, '')));
      out.push(`<blockquote>${body.join('<br>')}</blockquote>`); continue;
    }
    if (LIST.test(line)) {  // 들여쓴 항목은 앞 항목 안의 목록으로 넣는다
      const open: [number, string][] = [];
      let html = '';
      for (; i < lines.length && (LIST.test(lines[i]) || (open.length && /^\s+\S/.test(lines[i]))); i++) {
        const m = lines[i].match(LIST);
        if (!m) { html += `<br>${inline(lines[i])}`; continue; }  // 항목에 딸린 이어지는 줄
        const depth = m[1].length;
        const tag = /\d/.test(m[2]) ? 'ol' : 'ul';
        while (open.length && open[open.length - 1][0] > depth) html += `</li></${open.pop()![1]}>`;
        if (open.length && open[open.length - 1][0] === depth) html += '</li>';
        else { html += `<${tag}>`; open.push([depth, tag]); }
        html += `<li>${inline(m[3])}`;
      }
      while (open.length) html += `</li></${open.pop()![1]}>`;
      out.push(html); continue;
    }
    const para: string[] = [];
    for (; i < lines.length && lines[i].trim() && !/^(#{1,6}\s|>|\||```)/.test(lines[i].trim()) && !LIST.test(lines[i]) && !/^-{3,}$/.test(lines[i].trim()); i++) para.push(inline(lines[i]));
    out.push(`<p>${para.join('<br>')}</p>`);
  }
  return out.join('');
}
