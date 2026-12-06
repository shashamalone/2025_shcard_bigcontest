'use client';
// 온보딩: 서비스 소개 3장 → 내 가게 선택 → 사업자 등록증 인증 → 완료. 고른 가게는 lib/store.ts 가 브라우저에 저장한다.
// Skip 은 어느 단계에서든 기본(체험용) 가맹점으로 성적표에 들어간다.
import { useEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from 'react';
import { Chevron } from '../../components/ui';
import { getJSON, type StoreIndex } from '../../lib/data';
import { GROUPS, SAMPLE_STORE_ID, canPick, groupOf, saveStore, savedStore, setVerified } from '../../lib/store';

const STORE = 3, VERIFY = 4, DONE = 5;
const INTRO: { eyebrow: string; title: ReactNode; body: string; art: ReactNode }[] = [
  { eyebrow: '사장님 마케팅 에이전트', title: <>내 가게 맞춤 <span className="oe-mark">전략 공장</span>, 장사친구</>,
    body: '공공데이터 분석 결과로 우리 가게를 진단하고, 바로 쓸 수 있는 마케팅 전략을 만들어 드려요.',
    art: (
      <div className="ob-art__col">
        <div className="jc-stamp" aria-hidden="true"><small>장사친구</small><span>A</span></div>
        <div className="oe-summary__tags"><span className="oe-tag chip">우리 가게 분석</span><span className="oe-tag chip">AI 전략 수립</span><span className="oe-tag chip">바로 실행</span></div>
      </div>
    ) },
  { eyebrow: '가게 성적표', title: <>우리 가게, <span className="oe-mark">동네에서 몇 등</span>일까요</>,
    body: '매출, 손님 구성, 재방문, 동네 유동인구를 같은 업종 가게와 비교해 한 화면에 보여 드려요.',
    art: (
      <div className="ob-art__card" aria-hidden="true">
        <p className="label">같은 업종 가게와 비교</p>
        {[['매출', 0.82], ['재방문', 0.56], ['객단가', 0.68]].map(([name, v]) => (
          <div className="ob-bar meta" key={name}><span>{name}</span><span className="oe-bar__track"><span className="oe-bar__fill" style={{ '--v': v } as CSSProperties} /></span></div>
        ))}
      </div>
    ) },
  { eyebrow: 'AI 마케팅 상담', title: <>고민을 적으면 <span className="oe-mark">전략이 나와요</span></>,
    body: '종합 전략, 날씨와 행사에 맞춘 이번 주 대응, SNS 콘텐츠까지 AI 마케팅 팀이 만들어 드려요.',
    art: (
      <div className="ob-art__card" aria-hidden="true">
        <p className="meta ob-quote">"비 오는 날 매출을 높일 방법을 알려줘"</p>
        <p className="label">추천 전략 · 평일 점심 단골 만들기</p>
        <div className="oe-summary__tags"><span className="oe-tag chip">종합 전략</span><span className="oe-tag chip">상황 전술</span><span className="oe-tag chip">콘텐츠 가이드</span></div>
      </div>
    ) },
];

export default function Welcome() {
  const [step, setStep] = useState(0);
  const [stores, setStores] = useState<StoreIndex[]>([]);
  const [error, setError] = useState('');
  const [picked, setPicked] = useState<string | null>(null);
  const [file, setFile] = useState('');
  const store = useMemo(() => stores.find(s => s.id === picked) ?? null, [stores, picked]);

  useEffect(() => {
    if (new URLSearchParams(location.search).get('step') === 'store') setStep(STORE); // 상단 바 '가게 바꾸기': 소개는 건너뛴다
    getJSON<StoreIndex[]>('stores.json').then(list => {
      setStores(list);
      const saved = savedStore();
      if (saved && canPick(saved) && list.some(s => s.id === saved)) setPicked(saved);
    }).catch(() => setError('가맹점 목록을 불러오지 못했어요. 새로고침해 주세요.'));
  }, []);

  const enter = (path = '/') => { saveStore(picked ?? SAMPLE_STORE_ID); location.href = path; };
  const canNext = step < STORE || (step === STORE && !!picked);
  const next = () => { if (canNext) setStep(s => s + 1); };
  const back = () => setStep(s => Math.max(0, s - 1));
  const verify = () => { setVerified(); if (picked) saveStore(picked); setStep(DONE); };

  // 소개 3장은 좌우 화살표 키로도 넘긴다
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (step >= STORE) return;
      if (e.key === 'ArrowRight') setStep(s => s + 1);
      if (e.key === 'ArrowLeft') setStep(s => Math.max(0, s - 1));
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [step]);

  const intro = INTRO[step];
  return (
    <div className="oe ob">
      <main className="ob-card">
        <p className="jc-brand card-title">장사친구</p>

        {intro && (
          <section className="ob-body" aria-live="polite">
            <div className="ob-art">{intro.art}</div>
            <p className="eyebrow ob-eyebrow">{intro.eyebrow}</p>
            <h1 className="insight-title ob-title">{intro.title}</h1>
            <p className="body ob-desc">{intro.body}</p>
          </section>
        )}

        {step === STORE && (
          <section className="ob-body">
            <p className="eyebrow ob-eyebrow">STEP 1 / 2</p>
            <h1 className="insight-title ob-title"><span className="oe-mark">내 가게</span>를 선택해 주세요</h1>
            <p className="body ob-desc">고른 가게의 성적표와 상담만 보여 드려요.</p>
            {error ? <p className="body-sm ag-err" role="alert">{error}</p> : <StorePicker stores={stores} picked={store} onPick={setPicked} />}
            <p className="meta ob-hint">지금은 체험용 가게 1곳만 고를 수 있어요.</p>
          </section>
        )}

        {step === VERIFY && (
          <section className="ob-body">
            <p className="eyebrow ob-eyebrow">STEP 2 / 2</p>
            <h1 className="insight-title ob-title"><span className="oe-mark">사업자 등록증</span>을 올려 주세요</h1>
            <p className="body ob-desc">사장님 본인 가게인지 확인해요. 올린 파일은 저장하지 않아요.</p>
            {/* shortcut: 체험용이라 파일 없이도 인증 완료로 처리하고 파일은 브라우저 밖으로 보내지 않는다, 검증 서버가 생기면 파일 필수로 되돌리고 여기서 올린다 */}
            <label className="ob-drop body-sm">
              <input type="file" accept="image/*,application/pdf" onChange={e => setFile(e.target.files?.[0]?.name ?? '')} />
              <span className="oe-btn oe-btn--outline oe-btn--sm label">파일 선택</span>
              <span>{file || '이미지 또는 PDF 파일을 올려 주세요'}</span>
            </label>
            <button className="oe-btn oe-btn--primary label ob-wide" type="button" onClick={verify}>인증하기</button>
            <p className="meta ob-hint">체험용이라 파일 없이도 인증할 수 있어요.</p>
          </section>
        )}

        {step === DONE && (
          <section className="ob-body" aria-live="polite">
            <p className="eyebrow ob-eyebrow">인증 완료</p>
            <h1 className="insight-title ob-title"><span className="oe-mark">{store?.name ?? '우리 가게'}</span> 사장님, 준비됐어요</h1>
            <p className="body ob-desc">우리 가게 성적표부터 확인해 보세요.</p>
            <button className="oe-btn oe-btn--primary label ob-wide" type="button" onClick={() => enter('/')}>내 가게 성적표 보기</button>
            <button className="oe-btn oe-btn--outline label ob-wide" type="button" onClick={() => enter('/agent/')}>AI 마케팅 상담 받기</button>
          </section>
        )}

        {step < DONE && (
          <footer className="ob-foot">
            <p className="ob-dots" role="img" aria-label={`${DONE}단계 중 ${step + 1}단계`}>{Array.from({ length: DONE }, (_, i) => <i key={i} className={i === step ? 'on' : ''} />)}</p>
            <div className="ob-actions">
              {step > 0 && <button className="ob-text label" type="button" onClick={back}>이전</button>}
              <button className="ob-text label" type="button" onClick={() => enter('/')}>Skip</button>
              {step !== VERIFY && (
                <button className="ob-next label" type="button" onClick={next} disabled={!canNext} aria-label={step === 2 ? '시작하기' : '다음'}>
                  {step === 2 && <span>시작하기</span>}<Chevron />
                </button>
              )}
            </div>
          </footer>
        )}
      </main>
    </div>
  );
}

// 가맹점 드롭다운: 초성 묶음 칩으로 나눠 전부 보여 주고, 고를 수 있는 가게(canPick)만 눌린다.
function StorePicker({ stores, picked, onPick }: { stores: StoreIndex[]; picked: StoreIndex | null; onPick: (id: string) => void }) {
  const [open, setOpen] = useState(false);
  const [group, setGroup] = useState(0);
  const box = useRef<HTMLDivElement>(null);
  const byGroup = useMemo(() => {
    const out: StoreIndex[][] = GROUPS.map(() => []);
    stores.forEach(s => out[groupOf(s.name)].push(s));
    // 고를 수 있는 가게를 맨 위로, 나머지는 이름순
    out.forEach(g => g.sort((a, b) => Number(canPick(b.id)) - Number(canPick(a.id)) || a.name.localeCompare(b.name, 'ko')));
    return out;
  }, [stores]);
  // 처음에는 고를 수 있는 가게가 있는 묶음을 연다
  useEffect(() => { const g = byGroup.findIndex(list => list.some(s => canPick(s.id))); if (g >= 0) setGroup(g); }, [byGroup]);

  return (
    <div className="ob-pick" ref={box} onBlur={e => !e.currentTarget.contains(e.relatedTarget) && setOpen(false)} onKeyDown={e => e.key === 'Escape' && setOpen(false)}>
      <button className="ob-pick__button body" type="button" aria-haspopup="listbox" aria-expanded={open} onClick={() => setOpen(o => !o)} disabled={!stores.length}>
        <span>{picked ? <><b>{picked.name}</b> · {picked.industry} · {picked.area ?? '상권 정보 없음'}</> : stores.length ? '가맹점을 선택해 주세요' : '가맹점 목록을 불러오고 있어요'}</span><Chevron />
      </button>
      {open && (
        <div className="ob-pick__panel">
          <div className="oe-chips" role="group" aria-label="가맹점명 초성">
            {GROUPS.map((name, i) => <button key={name} type="button" className="oe-chip chip" aria-pressed={group === i} onClick={() => setGroup(i)}>{name}</button>)}
          </div>
          <p className="meta ob-hint">{byGroup[group].length.toLocaleString()}곳</p>
          <ul className="ob-pick__list" role="listbox" aria-label={`${GROUPS[group]} 가맹점`}>
            {byGroup[group].map(s => {
              const ok = canPick(s.id);
              return (
                <li key={s.id} role="option" aria-selected={picked?.id === s.id} aria-disabled={!ok}>
                  <button type="button" className="body" disabled={!ok} onClick={() => { onPick(s.id); setOpen(false); }}>
                    <span>{s.name}{ok && <span className="oe-flag oe-flag--key flag">Agent 실행 가능</span>}</span>
                    <small>{s.industry} · {s.area ?? '상권 정보 없음'}{!ok && ' · 준비 중'}</small>
                  </button>
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </div>
  );
}
