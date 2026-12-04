'use client';
import { useEffect, useMemo, useState } from 'react';
import Chart from '../components/Chart';
import { ageLabel, buildCharts } from '../lib/charts';
import { getJSON, type FlowData, type StoreData, type StoreIndex, type Trace } from '../lib/data';

// AI 에이전트는 Python(Streamlit) 그대로 두고 메뉴에서 그 공개 주소로 보낸다.
// 기존 주소(2025bigcon-bizfriends.streamlit.app)가 2026-12-04 기준 404 라 비워 둔다. 주소가 열리면 여기에 채운다(비어 있으면 '준비 중' 표시).
const AGENT_URL: string = '';
const BIN: Record<number, string> = { 1: '상위 10%', 2: '상위 10~25%', 3: '상위 25~50%', 4: '상위 50~75%', 5: '상위 75~90%', 6: '하위 10%' };
const KPIS = [['sales', '매출 금액'], ['count', '매출 건수'], ['customers', '손님 수'], ['ticket', '객단가']] as const;
const grade = (s: number) => (s >= 70 ? '우수' : s >= 50 ? '양호' : '개선 필요');

const esc = (s: string) => s.replace(/[&<>]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' })[c] as string);
// 원본 해석 문구(마크다운 일부)를 HTML 로. 먼저 escape 하고 굵게·목록만 바꾼다. 가맹점명 가림표(*)는 굵게 표시로 보지 않는다.
const md = (s = '') => esc(s).replace(/&lt;(\/?)b&gt;/g, '<$1b>').replace(/\*\*([^*\n]+?)\*\*/g, '<b>$1</b>').replace(/^\s*#+\s*(.+)$/gm, '<b>$1</b>').replace(/^\s*&gt;\s?/gm, '').replace(/^\s*---\s*$/gm, '')
  .replace(/^\s*[-•]\s+/gm, '· ').trim().replace(/\n\s*\n+/g, '<br><br>').replace(/\n/g, '<br>');
const Md = ({ text }: { text?: string | null }) => (text ? <div className="md" dangerouslySetInnerHTML={{ __html: md(text) }} /> : null);

function StoreSearch({ stores, onPick }: { stores: StoreIndex[]; onPick: (id: string) => void }) {
  const [q, setQ] = useState('');
  const [open, setOpen] = useState(false);
  const matches = useMemo(() => {
    const t = q.trim();
    return t ? stores.filter(s => `${s.name} ${s.industry} ${s.area ?? ''} ${s.id}`.includes(t)).slice(0, 30) : [];
  }, [q, stores]);
  const pick = (id: string) => { onPick(id); setQ(''); setOpen(false); };
  return (
    <div className="search" onBlur={e => !e.currentTarget.contains(e.relatedTarget) && setOpen(false)}>
      <input type="search" aria-label="가맹점 검색" placeholder={`가맹점 이름, 업종, 상권으로 찾기 (${stores.length.toLocaleString()}곳)`} value={q}
        onChange={e => { setQ(e.target.value); setOpen(true); }} onFocus={() => setOpen(true)}
        onKeyDown={e => { if (e.key === 'Enter' && matches[0]) pick(matches[0].id); if (e.key === 'Escape') setOpen(false); }} />
      {open && q.trim() && (
        // mousedown 을 막아야 입력창이 포커스를 잃지 않고 클릭이 닿는다 (Safari)
        <ul className="results" onMouseDown={e => e.preventDefault()}>
          {matches.map(s => (
            <li key={s.id}><button type="button" onClick={() => pick(s.id)}>{s.name}<small>{s.industry} / {s.area ?? '상권 정보 없음'}</small></button></li>
          ))}
          {!matches.length && <li className="none">찾는 가맹점이 없어요. 이름 앞 글자나 업종, 상권으로 다시 찾아보세요.</li>}
        </ul>
      )}
    </div>
  );
}

// 구성 비율 막대 (2~3개 범주). 좁은 칸은 글자를 빼고 아래 범례로 읽는다.
function Split({ trace, colors }: { trace?: Trace; colors: string[] }) {
  const items = (trace?.labels ?? []).map((label, i) => ({ label, v: trace?.values?.[i] ?? 0, color: colors[i % colors.length] })).filter(x => x.v > 0);
  if (!items.length) return <p className="empty">보여 줄 자료가 없어요.</p>;
  return (
    <>
      <div className="split" role="img" aria-label={items.map(x => `${x.label} ${x.v.toFixed(1)}%`).join(', ')}>
        {items.map(x => <div key={x.label} style={{ flex: x.v, background: x.color }}>{x.v >= 18 ? `${x.v.toFixed(0)}%` : ''}</div>)}
      </div>
      <div className="split-legend">{items.map(x => <span key={x.label}><i style={{ background: x.color }} />{x.label} {x.v.toFixed(1)}%</span>)}</div>
    </>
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
    <>
      <header className="top"><div className="wrap">
        <span className="wordmark">장사친구</span>
        <nav aria-label="주 메뉴">
          <a href="/" aria-current="page">가게 성적표</a>
          {AGENT_URL ? <a href={AGENT_URL} target="_blank" rel="noopener">AI 마케팅 상담 ↗</a> : <span>AI 마케팅 상담 (준비 중)</span>}
        </nav>
      </div></header>

      <div className="storebar"><div className="wrap">
        <StoreSearch stores={stores} onPick={setId} />
        {d && (
          <div className="chips">
            <span className="chip"><b>{d.name}</b></span>
            <span className="chip">업종 <b>{d.industry}</b></span>
            <span className="chip">상권 <b>{d.area ? `${d.area}${d.areaEstimated ? ' (추정)' : ''}` : '정보 없음'}</b></span>
            <span className="chip">개설 <b>{d.opened ?? '정보 없음'}</b></span>
            <span className="chip">분석 기간 <b>{d.period.join(' ~ ')}</b></span>
          </div>
        )}
      </div></div>

      <main className="wrap">
        {error && <p className="state" role="alert">{error}</p>}
        {!error && (!d || !figs) && <p className="state">가게 성적표를 불러오는 중이에요.</p>}
        {!error && d && figs && <Report d={d} flow={flow} figs={figs} tab={tab} setTab={setTab} detailOpen={detailOpen} setDetailOpen={setDetailOpen} />}
      </main>

      <footer><div className="wrap">
        <p>신한카드 가맹점 데이터(2023년 1월 ~ 2024년 12월 전체 기간)와 서울 생활인구(2025년 8월)로 계산했습니다. 가맹점 이름은 일부 가려져 있습니다.</p>
        {AGENT_URL && <p>AI 마케팅 상담은 별도 화면에서 열리며, 한동안 쓰지 않았다면 처음 열 때 1분쯤 걸릴 수 있습니다.</p>}
      </div></footer>
    </>
  );
}

type ReportProps = { d: StoreData; flow: FlowData | null; figs: NonNullable<ReturnType<typeof buildCharts>>; tab: number; setTab: (n: number) => void; detailOpen: boolean; setDetailOpen: (b: boolean) => void };

function Report({ d, flow, figs, tab, setTab, detailOpen, setDetailOpen }: ReportProps) {
  const g = grade(d.summary.score);
  const diff = d.summary.score - d.summary.avg;
  const [me, av] = d.charts.compete ?? [];
  const age = d.charts.age?.[0];
  const ageMax = Math.max(1, ...(age?.values ?? []).map(v => v ?? 0));

  // 제안: 가맹점 지표 기반 + 동네 유동인구 기반
  const todo = d.insights.suggestions.map(s => ({ ...s }));
  for (const i of flow?.insights ?? []) {
    if (i.type === 'peak' && i.time != null) todo.push({ title: '붐비는 시간에 집중하기', reason: `우리 동네는 ${i.time}시에 유동인구가 가장 많아요`, action: `${i.time}시 전후 타임특가나 해피아워 운영` });
    if (i.type === 'age' && i.age_group) todo.push({ title: '동네 주 연령층 공략', reason: `유동인구 중 ${i.age_group} 비중이 가장 높아요`, action: `${i.age_group} 선호 메뉴와 SNS 채널 집중` });
  }

  return (
    <>
      <section className="panel">
        <div className="grid g-report">
          <div className="report-head">
            <div className={`stamp${g.length > 2 ? ' long' : ''}`} aria-hidden="true"><small>종합</small><span>{g}</span><small>{d.summary.score.toFixed(1)}점</small></div>
            <div>
              <h1>{d.name}의 종합 점수는 {d.summary.score.toFixed(1)}점, 전체 평균보다{' '}
                <span className={diff >= 0 ? 'delta-up' : 'delta-down'}>{Math.abs(diff).toFixed(1)}점 {diff >= 0 ? '높아요' : '낮아요'}</span>
              </h1>
              <p>종합 등급은 {g}입니다. {d.summary.comment}</p>
            </div>
          </div>
          <div>
            <div className="kpis">
              {KPIS.map(([k, name]) => {
                const v = d.kpi[k];
                const text = (v != null && BIN[v]) || '정보 없음';
                return (
                  <div className="kpi" key={k}>
                    <span className="name">{name}</span>
                    <span className="strip" role="img" aria-label={`${name} ${text}`}>{[1, 2, 3, 4, 5, 6].map(i => <i key={i} className={i === v ? 'on' : ''} />)}</span>
                    <span className="val">{text}</span>
                  </div>
                );
              })}
            </div>
            <div className="strip-legend"><span>상위</span><span>하위</span></div>
            <p className="sub" style={{ margin: 'var(--s-3) 0 0' }}>가맹점들 가운데 어느 구간에 있는지 보여 줍니다. 왼쪽 칸일수록 높습니다. 최근 달 기준.</p>
          </div>
        </div>
      </section>

      <section>
        <h2>지금 챙길 것</h2>
        <div className="grid g-3">
          <div className="panel"><h3>잘하고 있어요</h3><div className="note good">
            {d.insights.strengths.length ? <ul>{d.insights.strengths.map(s => <li key={s}>{s}</li>)}</ul> : <span className="empty">기준을 넘는 강점 지표가 아직 없어요.</span>}
          </div></div>
          <div className="panel"><h3>살펴볼 점</h3><div className="note warn">
            {d.insights.warnings.length ? <ul>{d.insights.warnings.map(s => <li key={s}>{s}</li>)}</ul> : <span className="empty">지금은 눈에 띄는 위험 신호가 없어요.</span>}
          </div></div>
          <div className="panel"><h3>이렇게 해보세요</h3><div className="note todo">
            {todo.length ? <ul>{todo.map(s => <li key={s.title}><b>{s.title}</b><small>{s.reason}</small>{s.action}</li>)}</ul> : <span className="empty">지금은 따로 제안할 것이 없어요.</span>}
          </div></div>
        </div>
      </section>

      <section>
        <h2>경쟁력</h2>
        <div className="grid g-compete">
          <div className="panel">
            <h3>6가지 체력</h3><p className="sub">파란 면이 회색 선보다 바깥이면 전체 평균보다 좋습니다.</p>
            <Chart fig={figs.strength} label="비즈니스 강점 6축 레이더: 우리 가게와 전체 평균" />
            <details><summary>점수는 이렇게 계산했어요</summary>
              {Object.entries(d.texts.strength ?? {}).map(([k, v]) => <div className="md" key={k}><b>{k}</b><Md text={v} /></div>)}
            </details>
          </div>
          <div className="panel">
            <h3>매출 순위</h3><p className="sub">왼쪽에 있을수록 매출이 높은 가게입니다.</p>
            {(me?.x ?? []).map((label, i) => {
              const mine = me.y?.[i], avg = av?.y?.[i];
              if (mine == null) return null;
              return (
                <div className="rank" key={label}>
                  <div className="row"><span>{String(label).replace(' 매출 순위', '')}</span><b>상위 {mine.toFixed(0)}%</b></div>
                  <div className="track" role="img" aria-label={`${label}: 우리 가게 상위 ${mine.toFixed(0)}%${avg != null ? `, 전체 평균 상위 ${avg.toFixed(0)}%` : ''}`}>
                    {avg != null && <i className="av" style={{ left: `${avg}%` }} />}<i className="me" style={{ left: `${mine}%` }} />
                  </div>
                  <div className="scale"><span>1등</span>{avg != null && <span>전체 평균 상위 {avg.toFixed(0)}%</span>}<span>최하위</span></div>
                </div>
              );
            })}
            {me?.y?.[1] == null && <p className="sub" style={{ marginTop: 'var(--s-4)' }}>상권 내 순위는 자료가 없어 보여 드리지 않아요.</p>}
            <div className="legend"><span><i style={{ background: 'var(--brand-deep)' }} />우리 가게</span><span><i style={{ background: 'var(--avg)' }} />전체 평균</span></div>
            {d.charts.detail.length > 0 && (
              <details onToggle={e => setDetailOpen(e.currentTarget.open)}><summary>자세한 지표 비교{d.texts.comparison ? ` (${d.texts.comparison} 대비)` : ''}</summary>
                <div className="tabs" role="tablist">
                  {d.charts.detail.map((t, i) => <button key={t.title} type="button" role="tab" aria-selected={i === tab} onClick={() => setTab(i)}>{t.title.replace(/^[^\w가-힣]+/, '')}</button>)}
                </div>
                {/* 접힌 상태에서는 폭이 0 이라 펼친 뒤에 그린다 */}
                {detailOpen && <Chart fig={figs.detail[tab]} label={`${d.charts.detail[tab]?.title} 레이더`} />}
                <Md text={d.texts.detail} />
              </details>
            )}
          </div>
        </div>
      </section>

      <section>
        <h2>우리 가게 손님</h2>
        <div className="grid g-2">
          <div className="panel">
            <h3>나이대</h3>
            {age?.labels?.length && age.values?.some(v => v) ? age.labels.map((l, i) => {
              const v = age.values?.[i] ?? 0;
              return <div className="hbar" key={l}><span>{ageLabel(l)}</span><span><div className="bar" style={{ width: `${(v / ageMax) * 100}%` }} /></span><span className="v">{v.toFixed(1)}%</span></div>;
            }) : <p className="empty">보여 줄 자료가 없어요.</p>}
            <h3 className="gap">성별</h3>
            <Split trace={d.charts.gender?.[0]} colors={['#257de0', '#f47230']} />
            <h3 className="gap">어디서 오는 손님인가</h3>
            <Split trace={d.charts.type?.[0]} colors={['#1757ac', '#338ced', '#84b9f3']} />
            <Md text={d.texts.type} />
          </div>
          <div className="panel">
            <h3>다시 오는 손님과 처음 오는 손님</h3><p className="sub">월별 비중(%)</p>
            <Chart fig={figs.retention} label="월별 재방문 고객 비중과 신규 고객 비중" />
          </div>
        </div>
      </section>

      <section>
        <h2>우리 동네 유동인구</h2>
        {flow && figs.flow ? (
          <>
            <p className="sub">{flow.area} 상권({flow.dongs.join(', ')}) 기준. 가게가 아니라 동네 전체의 사람 흐름입니다.{d.areaEstimated ? ' 상권은 가게 위치로 추정했습니다.' : ''}</p>
            <div className="grid g-2">
              <div className="panel full"><h3>시간대별 평균 유동인구</h3><p className="sub">진한 막대가 붐비는 시간대입니다.</p><Chart fig={figs.flow.time} label="시간대별 평균 유동인구" /></div>
              <div className="panel"><h3>시간대별 나이대</h3><Chart fig={figs.flow.age} label="시간대별 유동인구 나이대 구성" /></div>
              <div className="panel"><h3>시간대별 성별</h3><Chart fig={figs.flow.gender} label="시간대별 유동인구 성별 구성" /></div>
            </div>
          </>
        ) : (
          <p className="sub">이 가게는 상권 정보가 없어 유동인구를 보여 드릴 수 없어요.</p>
        )}
      </section>
    </>
  );
}
