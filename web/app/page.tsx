'use client';
import { useEffect, useMemo, useState, type CSSProperties, type ReactNode } from 'react';
import Chart from '../components/Chart';
import { ageLabel, buildCharts } from '../lib/charts';
import { getJSON, type FlowData, type StoreData, type StoreIndex, type Trace } from '../lib/data';

// 화면 구성과 말투는 doc/design/README.md(Owner's Edit) 를 따른다: 상단 바 → 페이지 머리 → 요약 : 추천 액션 → 지표 4개 → 상세 분석.
// AI 에이전트는 Python(Streamlit) 그대로 두고 메뉴에서 그 공개 주소로 보낸다.
// 기존 주소(2025bigcon-bizfriends.streamlit.app)가 2026-12-04 기준 404 라 비워 둔다. 주소가 열리면 여기에 채운다(비어 있으면 '준비 중' 표시).
const AGENT_URL: string = '';
const BIN: Record<number, [string, string]> = { 1: ['상위', '10'], 2: ['상위', '10~25'], 3: ['상위', '25~50'], 4: ['상위', '50~75'], 5: ['상위', '75~90'], 6: ['하위', '10'] };
const KPIS = [['sales', '매출 금액'], ['count', '매출 건수'], ['customers', '손님 수'], ['ticket', '객단가']] as const;
const grade = (s: number) => (s >= 70 ? '우수' : s >= 50 ? '양호' : '개선 필요');
const ym = (s: string) => { const [y, m] = s.split('-'); return `${y}년 ${Number(m)}월`; };

// 원본 문구의 이모지는 화면에서 뺀다 (디자인 시스템: 이모지를 쓰지 않는다)
const plain = (s = '') => s.replace(/[\p{Extended_Pictographic}️]/gu, '').replace(/ {2,}/g, ' ').trim();
const esc = (s: string) => s.replace(/[&<>]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' })[c] as string);
// 원본 해석 문구(마크다운 일부)를 HTML 로. 먼저 escape 하고 굵게·목록만 바꾼다. 가맹점명 가림표(*)는 굵게 표시로 보지 않는다.
const md = (s = '') => esc(plain(s)).replace(/&lt;(\/?)b&gt;/g, '<$1b>').replace(/\*\*([^*\n]+?)\*\*/g, '<b>$1</b>').replace(/^\s*#+\s*(.+)$/gm, '<b>$1</b>').replace(/^\s*&gt;\s?/gm, '').replace(/^\s*---\s*$/gm, '')
  .replace(/^\s*[-•]\s+/gm, '· ').trim().replace(/\n\s*\n+/g, '<br><br>').replace(/\n/g, '<br>');
const Md = ({ text }: { text?: string | null }) => (text ? <div className="jc-md" dangerouslySetInnerHTML={{ __html: md(text) }} /> : null);

const Chevron = () => <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3.5 6 8 10.5 12.5 6" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" /></svg>;
const Note = ({ children, attention }: { children: ReactNode; attention?: boolean }) => <p className={`oe-note body${attention ? ' oe-note--attention' : ''}`}><span>{children}</span></p>;
const Key = ({ children }: { children: ReactNode }) => <strong className="oe-key">{children}</strong>;
const Legend = ({ compare }: { compare: string }) => <p className="oe-legend meta"><span><span className="oe-dot" />내 가게</span><span><i className="oe-legend__dash" />{compare}</span></p>;

function Card({ title, sub, aside, children }: { title: string; sub?: string; aside?: ReactNode; children: ReactNode }) {
  return (
    <section className="oe-card">
      <header className="oe-card__head">
        <div className="oe-card__heading"><h3 className="oe-card__title card-title">{title}</h3>{sub && <p className="oe-card__sub meta">{sub}</p>}</div>
        {aside && <div className="oe-card__aside">{aside}</div>}
      </header>
      <div className="oe-card__body">{children}</div>
    </section>
  );
}
const SectionHead = ({ eyebrow, title, note }: { eyebrow: string; title: string; note?: string }) => (
  <header className="oe-section-head">
    <div className="oe-section-head__text"><p className="oe-section-head__eyebrow eyebrow">{eyebrow}</p><h2 className="oe-section-head__title section-title">{title}</h2></div>
    {note && <p className="oe-section-head__note meta">{note}</p>}
  </header>
);
const Empty = ({ title, body }: { title: string; body: string }) => (
  <div className="oe-empty"><p className="oe-empty__eyebrow eyebrow">NOT ENOUGH DATA</p><p className="oe-empty__title card-title">{title}</p><p className="oe-empty__body body-sm">{body}</p></div>
);

function StoreSearch({ stores, onPick }: { stores: StoreIndex[]; onPick: (id: string) => void }) {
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

// 범주별 비중. 시리즈 색은 시스템의 세 단계(내 가게, 두 번째, 비교)만 쓴다.
const SHARE_COLORS = ['var(--chart-mine)', 'var(--chart-2)', 'var(--chart-compare)'];
type Share = { label: string; v: number };
const shares = (t?: Trace | null): Share[] => (t?.labels ?? []).map((label, i) => ({ label, v: t?.values?.[i] ?? 0 })).filter(x => x.v > 0);
const top = (xs: Share[]) => xs.reduce<Share | null>((a, b) => (!a || b.v > a.v ? b : a), null);
// 시간대별 시리즈를 하루 합계 비중(%)으로
function dayShares(series?: Trace[] | null): Share[] {
  const sums = (series ?? []).map(s => ({ label: ageLabel(s.name), v: (s.y ?? []).reduce<number>((a, b) => a + (b ?? 0), 0) }));
  const total = sums.reduce((a, b) => a + b.v, 0);
  return total ? sums.map(s => ({ label: s.label, v: (s.v / total) * 100 })) : [];
}

function Split({ items }: { items: Share[] }) {
  if (!items.length) return <p className="body-sm oe-muted">보여 줄 자료가 없어요.</p>;
  return (
    <div>
      <div className="jc-split" role="img" aria-label={items.map(x => `${x.label} ${x.v.toFixed(1)}%`).join(', ')}>
        {items.map((x, i) => <i key={x.label} style={{ flex: x.v, background: SHARE_COLORS[i % 3] }} />)}
      </div>
      <p className="jc-split-legend meta">{items.map((x, i) => <span key={x.label}><i style={{ background: SHARE_COLORS[i % 3] }} />{x.label} <b>{x.v.toFixed(1)}%</b></span>)}</p>
    </div>
  );
}
// 회색 막대 목록, 가장 큰 하나만 포인트 색
function Bars({ items, label }: { items: Share[]; label: string }) {
  const max = Math.max(1, ...items.map(x => x.v)), focus = top(items)?.label;
  if (!items.some(x => x.v)) return <p className="body-sm oe-muted">보여 줄 자료가 없어요.</p>;
  return (
    <ul className="oe-bars" aria-label={label}>
      {items.map(x => (
        <li key={x.label} className={`oe-bar oe-bar--plain${x.label === focus ? ' is-focus' : ''}`}>
          <span className="oe-bar__label body-sm">{x.label}</span>
          <span className="oe-bar__track" aria-hidden="true"><span className="oe-bar__fill" style={{ '--v': x.v / max } as CSSProperties} /></span>
          <span className="oe-bar__value delta">{x.v.toFixed(1)}%</span>
        </li>
      ))}
    </ul>
  );
}

export default function Page() {
  const [stores, setStores] = useState<StoreIndex[]>([]);
  const [id, setId] = useState<string | null>(null);
  const [d, setD] = useState<StoreData | null>(null);
  const [flow, setFlow] = useState<FlowData | null>(null);
  const [error, setError] = useState('');
  const [mobile, setMobile] = useState(false);
  const [tab, setTab] = useState(0);
  const [detailOpen, setDetailOpen] = useState(false);

  useEffect(() => {
    setMobile(window.innerWidth < 600);
    getJSON<StoreIndex[]>('stores.json').then(list => {
      setStores(list);
      const want = new URLSearchParams(location.search).get('store');
      setId(list.some(s => s.id === want) ? want : list[0]?.id ?? null);
    }).catch(() => setError('가맹점 목록을 불러오지 못했어요. 새로고침해 주세요.'));
  }, []);

  useEffect(() => {
    if (!id) return;
    let alive = true;
    setError('');
    getJSON<StoreData>(`store/${id}.json`).then(async s => {
      const f = s.area ? await getJSON<FlowData>(`flow/${encodeURIComponent(s.area)}.json`).catch(() => null) : null;
      if (!alive) return;
      setD(s); setFlow(f); setTab(0);
      history.replaceState(null, '', `?store=${id}`);
    }).catch(() => alive && setError('이 가맹점 자료를 불러오지 못했어요. 다른 가맹점을 골라 주세요.'));
    return () => { alive = false; };
  }, [id]);

  const figs = useMemo(() => (d ? buildCharts(d, flow, mobile) : null), [d, flow, mobile]);

  return (
    <div className="oe"><div className="oe-page">
      <div className="oe-topbar">
        <div className="oe-topbar__store"><span className="jc-brand card-title">장사친구</span></div>
        <StoreSearch stores={stores} onPick={setId} />
        <nav className="oe-tabs" aria-label="화면">
          <a className="oe-tab tab" href="/" aria-current="page" aria-selected="true">가게 성적표</a>
          {AGENT_URL
            ? <a className="oe-tab tab" href={AGENT_URL} target="_blank" rel="noopener" aria-selected="false">AI 마케팅 상담</a>
            : <span className="oe-tab tab" aria-disabled="true">AI 마케팅 상담 <span className="oe-flag flag">준비 중</span></span>}
        </nav>
        <p className="oe-topbar__status meta">신한카드 가맹점 데이터 기준</p>
      </div>

      <header className="oe-pagehead">
        <div className="oe-pagehead__text">
          <p className="oe-pagehead__eyebrow eyebrow">STORE REPORT</p>
          <h1 className="oe-pagehead__title page-title">{d ? `${d.name} 가게 성적표` : '가게 성적표'}</h1>
          <p className="oe-pagehead__desc body">
            {d ? `${d.industry} · ${d.area ? `${d.area} 상권${d.areaEstimated ? '(추정)' : ''}` : '상권 정보 없음'} · ${d.opened ? `${d.opened} 개설` : '개설일 정보 없음'}` : '가게 성과와 손님, 동네 흐름을 한 화면에 모았어요.'}
          </p>
        </div>
        {d && <div className="oe-pagehead__aside"><div className="oe-period" role="group" aria-label="분석 기간"><span className="oe-period__label label">{ym(d.period[0])} – {ym(d.period[1])}</span></div></div>}
      </header>

      {error && <section className="oe-card" role="alert"><Empty title={error} body="잠시 뒤에 다시 시도해 주세요." /></section>}
      {!error && (!d || !figs) && (
        <section className="oe-card" aria-busy="true" aria-label="불러오는 중">
          <div className="oe-card__body oe-skeleton"><span className="oe-skel oe-skel--line" style={{ width: '32%' }} /><span className="oe-skel oe-skel--title" /><span className="oe-skel oe-skel--chart" /></div>
        </section>
      )}
      {!error && d && figs && <Report d={d} flow={flow} figs={figs} tab={tab} setTab={setTab} detailOpen={detailOpen} setDetailOpen={setDetailOpen} />}

      <footer className="jc-foot meta">
        <p>신한카드 가맹점 데이터(2023년 1월 ~ 2024년 12월 전체 기간)와 서울 생활인구(2025년 8월)로 계산했어요. 가맹점 이름은 일부 가려져 있어요.</p>
        {AGENT_URL && <p>AI 마케팅 상담은 별도 화면에서 열려요. 한동안 쓰지 않았다면 처음 열 때 1분쯤 걸릴 수 있어요.</p>}
      </footer>
    </div></div>
  );
}

type ReportProps = { d: StoreData; flow: FlowData | null; figs: NonNullable<ReturnType<typeof buildCharts>>; tab: number; setTab: (n: number) => void; detailOpen: boolean; setDetailOpen: (b: boolean) => void };

function Report({ d, flow, figs, tab, setTab, detailOpen, setDetailOpen }: ReportProps) {
  const g = grade(d.summary.score);
  const diff = d.summary.score - d.summary.avg;
  const [me, av] = d.charts.compete ?? [];
  const compareName = d.texts.comparison ?? '전체 평균';

  // 제안: 가맹점 지표 기반 + 동네 유동인구 기반. 첫 번째가 추천 액션, 나머지는 목록.
  const todo = d.insights.suggestions.map(s => ({ ...s }));
  for (const i of flow?.insights ?? []) {
    if (i.type === 'peak' && i.time != null) todo.push({ title: '붐비는 시간에 집중하기', reason: `우리 동네는 ${i.time}시에 유동인구가 가장 많아요`, action: `${i.time}시 전후 타임특가나 해피아워 운영` });
    if (i.type === 'age' && i.age_group) todo.push({ title: '동네 주 연령층 공략', reason: `유동인구 중 ${i.age_group} 비중이 가장 높아요`, action: `${i.age_group} 선호 메뉴와 SNS 채널 집중` });
  }
  const [action, ...rest] = todo;

  // 인사이트 문장에 쓰는 값. 모두 화면의 데이터에서 계산한다.
  const [avgT, meT] = d.charts.strength ?? [];
  const axes = [...new Set(meT?.theta ?? [])].map(name => { const i = meT.theta!.indexOf(name); return { name, gap: (meT.r?.[i] ?? 0) - (avgT?.r?.[i] ?? 0) }; });
  const ahead = axes.filter(a => a.gap > 0).length, best = axes.reduce<typeof axes[number] | null>((a, b) => (!a || b.gap > a.gap ? b : a), null);
  const ages = shares(d.charts.age?.[0]).map(x => ({ ...x, label: ageLabel(x.label) })), topAge = top(ages);
  const lastOf = (t?: Trace) => (t?.y ?? []).findLast(v => v != null);
  const [reLast, nwLast] = [lastOf(d.charts.retention?.[0]), lastOf(d.charts.retention?.[1])];
  const flowAges = dayShares(flow?.charts.age), flowGender = dayShares(flow?.charts.gender), flowTopAge = top(flowAges);
  const peak = flow?.insights.find(i => i.type === 'peak')?.time;

  return (
    <>
      <div className="oe-group">
        <div className="oe-row oe-row--top">
          <section className="oe-card oe-summary" aria-label="종합 평가">
            <div className="oe-card__body">
              <div className="jc-verdict">
                <div className={`jc-stamp${g.length > 2 ? ' long' : ''}`} aria-hidden="true"><small>종합</small><span>{g}</span><small>{d.summary.score.toFixed(1)}점</small></div>
                <div>
                  <p className="oe-summary__label label">종합 평가</p>
                  <h2 className="oe-summary__title insight-title">종합 점수 <span className="oe-mark">{d.summary.score.toFixed(1)}점</span>, 전체 평균보다 <span className="oe-mark">{Math.abs(diff).toFixed(1)}점</span> {diff >= 0 ? '높아요' : '낮아요'}</h2>
                  <p className="oe-summary__dek body">{plain(d.summary.comment)}</p>
                </div>
              </div>
              <div className="oe-summary__foot">
                <div className="oe-summary__tags"><span className={`oe-tag chip ${g === '개선 필요' ? 'oe-tag--watch' : 'oe-tag--good'}`}>{g}</span></div>
                <p className="oe-summary__note meta">전체 가맹점 평균 {d.summary.avg.toFixed(1)}점 · 전체 기간 기준</p>
              </div>
            </div>
          </section>
          <section className="oe-action" aria-labelledby="act-title">
            <p className="oe-action__eyebrow eyebrow">NEXT ACTION · 추천 액션</p>
            {action ? (
              <>
                <h2 id="act-title" className="oe-action__title section-title">{plain(action.title)}</h2>
                <p className="oe-action__why body-sm">{plain(action.reason)}. {plain(action.action)}.</p>
              </>
            ) : (
              <>
                <h2 id="act-title" className="oe-action__title section-title">지금은 따로 권할 일이 없어요</h2>
                <p className="oe-action__why body-sm">기준을 벗어난 지표가 없어요. 아래 상세 분석에서 흐름을 살펴보세요.</p>
              </>
            )}
            {AGENT_URL && (
              <div className="oe-action__foot"><span /><div className="oe-action__actions"><a className="oe-btn oe-btn--primary label" href={AGENT_URL} target="_blank" rel="noopener">AI 마케팅 상담 받기</a></div></div>
            )}
          </section>
        </div>
        <div className="oe-kpis">
          {KPIS.map(([k, name]) => {
            const v = d.kpi[k], bin = v != null ? BIN[v] : undefined;
            return (
              <section className="oe-kpi" key={k} aria-label={name}>
                <p className="oe-kpi__label label">{name}</p>
                {bin ? <p className="oe-kpi__value metric"><span className="oe-unit jc-pre">{bin[0]}</span>{bin[1]}<span className="oe-unit">%</span></p> : <p className="oe-kpi__value section-title oe-muted">정보 없음</p>}
                <div className="jc-strip" role="img" aria-label={bin ? `6구간 중 ${v}번째` : '구간 정보 없음'}>{[1, 2, 3, 4, 5, 6].map(i => <i key={i} className={i === v ? 'on' : ''} />)}</div>
                <p className="oe-kpi__compare meta">{bin ? `전체 가맹점 6구간 중 ${v}번째 · 최근 달` : '최근 달 자료가 없어요'}</p>
              </section>
            );
          })}
        </div>
      </div>

      <section className="oe-group" aria-label="지금 챙길 것">
        <SectionHead eyebrow="INSIGHT" title="지금 챙길 것" note="가게 지표와 동네 유동인구에서 찾았어요" />
        <div className="oe-row oe-row--half">
          <Card title="강점과 살펴볼 점">
            <div className="oe-card__subhead"><p className="label">잘하고 있어요</p></div>
            {d.insights.strengths.length ? <ul className="jc-list body">{d.insights.strengths.map(s => <li key={s}>{plain(s)}</li>)}</ul> : <p className="body-sm oe-muted">기준을 넘는 강점 지표가 아직 없어요.</p>}
            <hr className="oe-card__divider" />
            <div className="oe-card__subhead"><p className="label">살펴볼 점</p></div>
            {d.insights.warnings.length ? <ul className="jc-list body">{d.insights.warnings.map(s => <li key={s}>{plain(s)}</li>)}</ul> : <p className="body-sm oe-muted">지금은 눈에 띄는 위험 신호가 없어요.</p>}
          </Card>
          <Card title="이렇게도 해보세요" sub="추천 액션 다음으로 볼 것">
            {rest.length ? <ul className="jc-list body">{rest.map(s => <li key={s.title}><b>{plain(s.title)}</b>{plain(s.action)}<small>{plain(s.reason)}</small></li>)}</ul> : <p className="body-sm oe-muted">추천 액션 말고 더 권할 것은 없어요.</p>}
          </Card>
        </div>
      </section>

      <section className="oe-group" aria-label="경쟁력 분석">
        <SectionHead eyebrow="STRENGTH" title="경쟁력 분석" note={`${compareName} 대비 · 전체 기간`} />
        <div className="oe-row oe-row--detail">
          <Card title="6가지 체력" sub="바깥일수록 좋아요" aside={<Legend compare="전체 평균" />}>
            <Chart fig={figs.strength} label="비즈니스 강점 6축 레이더: 내 가게와 전체 평균" />
            {best && <Note>6가지 중 <Key>{ahead}가지</Key>가 전체 평균보다 높아요. 가장 앞선 것은 <Key>{best.name}</Key>{best.gap > 0 ? '예요' : '인데, 이것도 평균에는 못 미쳐요'}.</Note>}
            <details className="jc-more" onToggle={e => setDetailOpen(e.currentTarget.open)}>
              <summary className="oe-btn oe-btn--more label">자세한 지표와 계산 방법 <Chevron /></summary>
              <div>
                {d.charts.detail.length > 0 && (
                  <>
                    <div className="oe-chips" role="tablist" aria-label="자세한 지표">
                      {d.charts.detail.map((t, i) => <button key={t.title} type="button" className="oe-chip chip" role="tab" aria-selected={i === tab} onClick={() => setTab(i)}>{plain(t.title)}</button>)}
                    </div>
                    {/* 접힌 상태에서는 폭이 0 이라 펼친 뒤에 그린다 */}
                    {detailOpen && <Chart fig={figs.detail[tab]} label={`${plain(d.charts.detail[tab]?.title)} 레이더`} />}
                    <Md text={d.texts.detail} />
                    <hr className="oe-card__divider" />
                  </>
                )}
                <div className="jc-cols">{Object.entries(d.texts.strength ?? {}).map(([k, v]) => <div key={k}><p className="label">{k}</p><Md text={v} /></div>)}</div>
              </div>
            </details>
          </Card>
          <Card title="매출 순위" sub="왼쪽일수록 매출이 높아요">
            {(me?.x ?? []).map((label, i) => {
              const mine = me.y?.[i], avg = av?.y?.[i];
              if (mine == null) return null;
              return (
                <figure className="oe-rank" key={label} aria-label={`${label}: 내 가게 상위 ${mine.toFixed(0)}%${avg != null ? `, 전체 평균 상위 ${avg.toFixed(0)}%` : ''}`}>
                  <figcaption className="oe-rank__head">
                    <span className="oe-rank__label label">{String(label).replace(' 매출 순위', '')}</span>
                    <span className="oe-rank__value numeral-md"><span className="oe-unit jc-pre">상위</span>{mine.toFixed(0)}<span className="oe-unit">%</span></span>
                    {avg != null && <span className="oe-rank__of meta">전체 평균 상위 {avg.toFixed(0)}%</span>}
                  </figcaption>
                  <div aria-hidden="true">
                    <div className="jc-track">{avg != null && <i className="av" style={{ left: `${avg}%` }} />}<i className="me" style={{ left: `${mine}%` }} /></div>
                    <div className="jc-scale meta"><span>1등</span><span>최하위</span></div>
                  </div>
                </figure>
              );
            })}
            <p className="oe-rank__keys meta" aria-hidden="true"><span><i className="oe-rank__key oe-rank__key--mine" />내 가게</span><span><i className="oe-rank__key oe-rank__key--prev" />전체 평균</span></p>
            {me?.y?.[0] != null && (
              <Note attention={av?.y?.[0] != null && me.y[0] > av.y[0]!}>
                업종 안에서 <Key>상위 {me.y[0].toFixed(0)}%</Key>예요.{av?.y?.[0] != null && (me.y[0] <= av.y[0]! ? ' 전체 평균보다 앞서 있어요.' : ' 전체 평균보다 뒤에 있어요.')}
                {me.y?.[1] == null && ' 상권 내 순위는 자료가 없어요.'}
              </Note>
            )}
          </Card>
        </div>
      </section>

      <section className="oe-group" aria-label="고객 분석">
        <SectionHead eyebrow="CUSTOMER" title="고객 분석" note="결제 데이터 기준 · 전체 기간" />
        <div className="oe-row oe-row--wide-left">
          <Card title="다시 온 손님과 처음 온 손님" sub="월별 비중" aside={<p className="oe-legend meta"><span><span className="oe-dot" />다시 온 손님</span><span><span className="oe-dot" style={{ background: 'var(--chart-2)' }} />처음 온 손님</span></p>}>
            <Chart fig={figs.retention} label="월별 다시 온 손님 비중과 처음 온 손님 비중" />
            {reLast != null && <Note>최근 달 다시 온 손님은 <Key>{reLast.toFixed(0)}%</Key>{nwLast != null && <>, 처음 온 손님은 <Key>{nwLast.toFixed(0)}%</Key></>}예요.</Note>}
          </Card>
          <Card title="손님 구성" sub="나이대 · 성별 · 어디서 오는지">
            <Bars items={ages} label="손님 나이대별 비중" />
            <hr className="oe-card__divider" />
            <div className="oe-card__subhead"><p className="label">성별</p></div>
            <Split items={shares(d.charts.gender?.[0])} />
            <div className="oe-card__subhead"><p className="label">어디서 오는 손님인가</p></div>
            <Split items={shares(d.charts.type?.[0])} />
            {topAge && <Note>손님 중 <Key>{topAge.label}</Key>가 {topAge.v.toFixed(1)}%로 가장 많아요.</Note>}
            {d.texts.type && <details className="jc-more"><summary className="oe-btn oe-btn--more label">손님 유형 해석 <Chevron /></summary><div><Md text={d.texts.type} /></div></details>}
          </Card>
        </div>
      </section>

      <section className="oe-group" aria-label="상권 분석">
        <SectionHead eyebrow="MARKET" title="상권 분석" note={flow ? `${flow.area} 상권(${flow.dongs.join(', ')})${d.areaEstimated ? ' · 가게 위치로 추정' : ''} · 서울 생활인구 2025년 8월` : undefined} />
        {flow && figs.flowTime ? (
          <div className="oe-row oe-row--detail">
            <Card title="시간대별 유동인구" sub="동네 전체 평균" aside={<p className="oe-legend meta"><span><span className="oe-dot oe-dot--point" />가장 붐비는 시간</span></p>}>
              <Chart fig={figs.flowTime} label="시간대별 평균 유동인구" />
              {peak != null && <Note>우리 동네는 <Key>{peak}시</Key>에 가장 붐벼요. 가게가 아니라 동네 전체의 사람 흐름이에요.</Note>}
            </Card>
            <Card title="동네 사람 구성" sub="하루 합계 기준">
              <Bars items={flowAges} label="유동인구 나이대별 비중" />
              <hr className="oe-card__divider" />
              <div className="oe-card__subhead"><p className="label">성별</p></div>
              <Split items={flowGender} />
              {flowTopAge && <Note>동네를 오가는 사람은 <Key>{flowTopAge.label}</Key>가 {flowTopAge.v.toFixed(1)}%로 가장 많아요.</Note>}
            </Card>
          </div>
        ) : (
          <section className="oe-card"><Empty title="상권 정보가 없어 유동인구를 보여 드릴 수 없어요" body="이 가게는 데이터에 상권이 적혀 있지 않고 위치로도 추정하지 못했어요." /></section>
        )}
      </section>
    </>
  );
}
