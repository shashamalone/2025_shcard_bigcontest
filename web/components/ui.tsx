'use client';
// 두 화면(가게 성적표, AI 마케팅 상담)이 같이 쓰는 조각. 스타일은 디자인 시스템(public/design) 클래스.
import { useMemo, useState, type ReactNode } from 'react';
import type { StoreIndex } from '../lib/data';

// 원본 문구의 이모지는 화면에서 뺀다 (디자인 시스템: 이모지를 쓰지 않는다)
export const plain = (s = '') => s.replace(/[\p{Extended_Pictographic}️]/gu, '').replace(/ {2,}/g, ' ').trim();
const esc = (s: string) => s.replace(/[&<>]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' })[c] as string);
// 마크다운 일부(굵게, 제목, 목록, 인용)를 HTML 로. 먼저 escape 하고 몇 가지만 바꾼다. 가맹점명 가림표(*)는 굵게 표시로 보지 않는다.
// shortcut: 표와 링크는 글자 그대로 보인다, 에이전트 결과에 표가 자주 나오면 마크다운 라이브러리로 바꾼다
export const md = (s = '') => esc(plain(s)).replace(/&lt;(\/?)b&gt;/g, '<$1b>').replace(/\*\*([^*\n]+?)\*\*/g, '<b>$1</b>').replace(/^\s*#+\s*(.+)$/gm, '<b>$1</b>').replace(/^\s*&gt;\s?/gm, '').replace(/^\s*---\s*$/gm, '')
  .replace(/^\s*[-•*]\s+/gm, '· ').trim().replace(/\n\s*\n+/g, '<br><br>').replace(/\n/g, '<br>');
export const Md = ({ text, className = 'jc-md' }: { text?: string | null; className?: string }) => (text ? <div className={className} dangerouslySetInnerHTML={{ __html: md(text) }} /> : null);

export const Chevron = () => <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3.5 6 8 10.5 12.5 6" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" /></svg>;
export const Note = ({ children, attention }: { children: ReactNode; attention?: boolean }) => <p className={`oe-note body${attention ? ' oe-note--attention' : ''}`}><span>{children}</span></p>;
export const Key = ({ children }: { children: ReactNode }) => <strong className="oe-key">{children}</strong>;

export function Card({ title, sub, aside, children, label }: { title: string; sub?: string; aside?: ReactNode; children: ReactNode; label?: string }) {
  return (
    <section className="oe-card" aria-label={label}>
      <header className="oe-card__head">
        <div className="oe-card__heading"><h3 className="oe-card__title card-title">{title}</h3>{sub && <p className="oe-card__sub meta">{sub}</p>}</div>
        {aside && <div className="oe-card__aside">{aside}</div>}
      </header>
      <div className="oe-card__body">{children}</div>
    </section>
  );
}
export const SectionHead = ({ eyebrow, title, note }: { eyebrow: string; title: string; note?: string }) => (
  <header className="oe-section-head">
    <div className="oe-section-head__text"><p className="oe-section-head__eyebrow eyebrow">{eyebrow}</p><h2 className="oe-section-head__title section-title">{title}</h2></div>
    {note && <p className="oe-section-head__note meta">{note}</p>}
  </header>
);
export const Empty = ({ eyebrow = 'NOT ENOUGH DATA', title, body, children }: { eyebrow?: string; title: string; body: string; children?: ReactNode }) => (
  <div className="oe-empty"><p className="oe-empty__eyebrow eyebrow">{eyebrow}</p><p className="oe-empty__title card-title">{title}</p><p className="oe-empty__body body-sm">{body}</p>{children}</div>
);

export function StoreSearch({ stores, onPick }: { stores: StoreIndex[]; onPick: (id: string) => void }) {
  const [q, setQ] = useState('');
  const [open, setOpen] = useState(false);
  const matches = useMemo(() => {
    const t = q.trim();
    return t ? stores.filter(s => `${s.name} ${s.industry} ${s.area ?? ''} ${s.id}`.includes(t)).slice(0, 30) : [];
  }, [q, stores]);
  const pick = (id: string) => { onPick(id); setQ(''); setOpen(false); };
  return (
    <div className="jc-search" onBlur={e => !e.currentTarget.contains(e.relatedTarget) && setOpen(false)}>
      <input type="search" aria-label="가맹점 검색" placeholder={`가맹점 이름, 업종, 상권으로 찾기 (${stores.length.toLocaleString()}곳)`} value={q}
        onChange={e => { setQ(e.target.value); setOpen(true); }} onFocus={() => setOpen(true)}
        onKeyDown={e => { if (e.key === 'Enter' && matches[0]) pick(matches[0].id); if (e.key === 'Escape') setOpen(false); }} />
      {open && q.trim() && (
        // mousedown 을 막아야 입력창이 포커스를 잃지 않고 클릭이 닿는다 (Safari)
        <ul className="jc-results" onMouseDown={e => e.preventDefault()}>
          {matches.map(s => (
            <li key={s.id}><button type="button" onClick={() => pick(s.id)}>{s.name}<small>{s.industry} / {s.area ?? '상권 정보 없음'}</small></button></li>
          ))}
          {!matches.length && <li className="none">찾는 가맹점이 없어요. 이름 앞 글자나 업종, 상권으로 다시 찾아보세요.</li>}
        </ul>
      )}
    </div>
  );
}

// 상단 바: 서비스 이름, 내 가게(온보딩에서 고른 가게, lib/store.ts), 화면 탭.
// 가게는 여기서 검색해 바꾸지 않고 '가게 바꾸기'로 온보딩의 가게 선택으로 돌아간다. StoreSearch 는 전체 가맹점을 열 때 다시 쓴다.
export function TopBar({ stores, active, storeId }: { stores: StoreIndex[]; active: 'report' | 'agent'; storeId: string | null }) {
  const s = stores.find(x => x.id === storeId);
  return (
    <div className="oe-topbar">
      <div className="oe-topbar__store"><img src="/logo-horizontal.svg" alt="장사친구" height={40} style={{ display: 'block', margin: '4px 0' }} /></div>
      <p className="jc-mine body-sm">{s && <><b>{s.name}</b><span>{s.industry} · {s.area ?? '상권 정보 없음'}</span></>}<a className="label" href="/welcome/?step=store">가게 바꾸기</a></p>
      <nav className="oe-tabs" aria-label="화면">
        <a className="oe-tab tab" href="/" aria-current={active === 'report' ? 'page' : undefined} aria-selected={active === 'report'}>가게 성적표</a>
        <a className="oe-tab tab" href="/agent/" aria-current={active === 'agent' ? 'page' : undefined} aria-selected={active === 'agent'}>AI 마케팅 상담</a>
      </nav>
      <p className="oe-topbar__status meta">공공데이터 분석 결과 기준</p>
    </div>
  );
}
