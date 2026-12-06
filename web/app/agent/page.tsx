'use client';
// AI 마케팅 상담. mockup/agent.html(v3) 구성: 왼쪽 상담 요청, 오른쪽이 시작 전 → 진행 → 결과 탭으로 바뀐다.
// 에이전트는 Python(api/main.py) 이 돌리고 이 화면은 잡을 시작한 뒤 몇 초마다 상태만 조회한다.
import { useEffect, useMemo, useRef, useState } from 'react';
import Chart from '../../components/Chart';
import { Card, Empty, Key, Md, Note, SectionHead, TopBar, plain } from '../../components/ui';
import { AGENT_API, classify, getImage, getJob, startRun, type Result, type RunInput, type StrategyCard, type TaskKey } from '../../lib/agent';
import { MOCK } from '../../lib/agentMock';
import type { Fig } from '../../lib/charts';
import { getJSON, type StoreIndex } from '../../lib/data';
import { goWelcome, myStore } from '../../lib/store';

type Kind = 'auto' | TaskKey;
// 보기: 결과 버전(저장해 둔 실제 결과 예시, 직접 실행도 여기서) / 목업 버전(가짜 값). 결과가 어디서 왔는지는 Source 로 꼬리표를 단다.
type View = 'result' | 'mockup';
type Source = 'sample' | 'mock' | 'live';
const VIEWS: [View, string, string][] = [
  ['result', '결과 버전', '실제 상담 결과를 실제로 출력한 예시를 보여줘요.\n전체 AI 상담 실제 결과물 출력은 10분 정도 소요돼요.'],
  ['mockup', '목업 버전', '미리 실제 분석 결과를 화면에 보여주는 버전이에요. \n 실제 Agent 실행 시 이렇게 결과가 나와요.'],
];
const SOURCE: Record<Source, string> = { sample: '예시', mock: '목업', live: '방금 실행' };
const TASK_KEYS: TaskKey[] = ['strategy', 'tactic', 'content'];
const TYPES: Record<TaskKey, { name: string; en: string; desc: string; eta: string; etaSec: number; when: string; gives: string[]; tabs: [string, Panel][]; steps: [string, string][] }> = {
  strategy: { name: '종합 전략', en: 'STRATEGY', desc: '시장 분석부터 전략 3가지와 보고서까지', eta: '1분 ~ 1분 30초', etaSec: 90, when: '가게 방향을 처음부터 잡고 싶을 때',
    gives: ['데이터 근거가 붙은 전략 카드 3장과 추천 1개', '비슷한 가게들 속 우리 가게 위치', '실행 계획이 담긴 보고서'],
    tabs: [['전략 카드', 'cards'], ['시장 위치', 'map'], ['최종 보고서', 'report']],
    steps: [['시장 분석', '비슷한 가게 무리와 우리 가게 위치를 찾아요'], ['가게 데이터 연결', '매출, 손님 구성을 전략 항목에 맞춰요'], ['전략 3가지 작성', '데이터 근거로 전략 카드를 만들어요'], ['보고서 작성', '추천 전략과 실행 계획을 정리해요']] },
  tactic: { name: '상황 전술', en: 'TACTIC', desc: '날씨나 행사에 맞춘 이번 주 대응', eta: '2분 ~ 2분 30초', etaSec: 150, when: '비, 폭염, 동네 행사에 바로 대응할 때',
    gives: ['날씨, 행사 요약과 이번 주 할 일', '바탕이 된 전략 카드 3장', '우리 가게 위치'],
    tabs: [['상황 전술', 'tactic'], ['전략 카드', 'cards'], ['시장 위치', 'map']],
    steps: [['시장 분석', '비슷한 가게 무리와 우리 가게 위치를 찾아요'], ['전략 3가지 작성', '데이터 근거로 전략 카드를 만들어요'], ['상황 정보 수집', '날씨 예보와 동네 행사를 찾아요'], ['전술 작성', '이번 주 할 일을 정리해요']] },
  content: { name: '콘텐츠 가이드', en: 'CONTENT', desc: '인스타그램 등 채널별 글과 사진 방향', eta: '1분 ~ 1분 30초', etaSec: 90, when: 'SNS 에 무엇을 올릴지 막막할 때',
    gives: ['브랜드 말투, 대상 손님, 분위기 사진', '채널별 문구와 해시태그(바로 복사)', '올리는 시간, 횟수, 피해야 할 것'],
    tabs: [['콘텐츠 방향', 'content'], ['채널별 가이드', 'channels'], ['보고서', 'report']],
    steps: [['시장 분석', '비슷한 가게 무리와 우리 가게 위치를 찾아요'], ['전략 작성', '콘텐츠의 바탕이 될 전략을 만들어요'], ['콘텐츠 가이드 작성', '분위기 사진과 채널별 가이드를 만들어요']] },
};
type Panel = 'cards' | 'map' | 'report' | 'tactic' | 'content' | 'channels';
const EXAMPLES: [string, TaskKey][] = [['비 오는 날 매출을 높일 방법을 알려줘', 'tactic'], ['인스타그램 콘텐츠 아이디어가 필요해', 'content'], ['우리 가게 마케팅 전략을 처음부터 짜 줘', 'strategy']];
const PRIORITY: Record<string, [string, string]> = { high: ['먼저 할 일', 'oe-tag--good'], medium: ['다음 할 일', ''], low: ['여유 있을 때', ''] };
const P4: [string, string][] = [['product', '상품'], ['price', '가격'], ['place', '장소'], ['promotion', '알리기']];
const today = () => new Date().toLocaleDateString('sv-SE'); // YYYY-MM-DD (현지 날짜)
const addDays = (s: string, n: number) => { const d = new Date(`${s}T00:00:00`); d.setDate(d.getDate() + n); return d.toLocaleDateString('sv-SE'); };
const clock = (sec: number) => `${Math.floor(sec / 60)}:${String(Math.floor(sec % 60)).padStart(2, '0')}`;
const pr = (p = '') => PRIORITY[p.toLowerCase()] ?? [p || '우선순위 없음', ''];

export default function AgentPage() {
  const [stores, setStores] = useState<StoreIndex[]>([]);
  const [id, setId] = useState<string | null>(null);
  const store = useMemo(() => stores.find(s => s.id === id) ?? null, [stores, id]);

  // 왼쪽: 요청
  const [q, setQ] = useState('');
  const [kind, setKind] = useState<Kind>('auto');
  const [guess, setGuess] = useState<TaskKey>('strategy');
  const [mode, setMode] = useState<'weather' | 'event'>('weather');
  const [region, setRegion] = useState('');
  const [start, setStart] = useState(today());
  const [end, setEnd] = useState(addDays(today(), 7));
  const [situation, setSituation] = useState('');
  const task: TaskKey = kind === 'auto' ? guess : kind;

  // 오른쪽: 상태
  const [state, setState] = useState<'idle' | 'running' | 'result'>('idle');
  const [runTask, setRunTask] = useState<TaskKey>('strategy');
  const [runQ, setRunQ] = useState('');
  const [elapsed, setElapsed] = useState(0);
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState('');
  const [tab, setTab] = useState(0);
  const jobRef = useRef<string | null>(null);

  // 보기 전환. shortcut: 예시 결과가 아직 없어 목업을 먼저 연다, public/agent-sample/ 에 JSON 을 넣으면 기본값을 'result' 로 바꾼다
  const [view, setView] = useState<View>('mockup');
  const [source, setSource] = useState<Source>('mock');
  const [samples, setSamples] = useState<Partial<Record<TaskKey, Result>>>({});
  useEffect(() => {
    if (new URLSearchParams(location.search).get('view') === 'result') setView('result');
    // 저장해 둔 실제 결과: public/agent-sample/{strategy,tactic,content}.json. 없는 종류는 버튼이 꺼진다
    TASK_KEYS.forEach(k => fetch(`/agent-sample/${k}.json`).then(r => (r.ok ? r.json() : null)).then(j => j && setSamples(s => ({ ...s, [k]: j }))).catch(() => {}));
  }, []);
  function pickView(v: View) {
    if (v === view) return;
    setView(v); setError('');
    if (state === 'result') setState('idle'); // 진행 중인 실제 상담은 그대로 둔다
  }
  function showSaved(src: 'sample' | 'mock') {
    const r = src === 'mock' ? MOCK : samples[task];
    if (!r) return;
    setError(''); setSource(src); setRunTask(task); setRunQ(typed || TYPES[task].name); setResult(r); setTab(0); setState('result');
  }
  const qRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    getJSON<StoreIndex[]>('stores.json').then(list => {
      setStores(list);
      const mine = myStore(list); // 온보딩에서 고른 가게만 상담한다. 없으면 온보딩으로
      if (mine) setId(mine); else goWelcome();
    }).catch(() => setError('가맹점 목록을 불러오지 못했어요. 새로고침해 주세요.'));
  }, []);
  useEffect(() => { setRegion(''); }, [id]);
  useEffect(() => { if (id) history.replaceState(null, '', `?view=${view}`); }, [id, view]);

  // 자유 입력일 때 의도를 짐작한다: 입력 중에는 글자 규칙으로 바로, 시작할 때 API 로 한 번 더 확인
  const guessLocal = (t: string): TaskKey => (/비|날씨|눈|폭염|축제|행사|이벤트/.test(t) ? 'tactic' : /인스타|콘텐츠|블로그|sns|SNS|해시태그|사진|포스팅/.test(t) ? 'content' : 'strategy');
  const typed = q.trim();
  const showSituation = task === 'tactic' && (kind === 'tactic' || !!typed);

  // 진행 중: 경과 시간과 잡 상태 조회
  useEffect(() => {
    if (state !== 'running') return;
    const t0 = Date.now() - elapsed * 1000;
    const tick = setInterval(() => setElapsed((Date.now() - t0) / 1000), 1000);
    const poll = setInterval(async () => {
      const jid = jobRef.current;
      if (!jid) return;
      try {
        const j = await getJob(jid);
        setElapsed(j.elapsed);
        if (j.status === 'done' && j.result) { setSource('live'); setResult(j.result); setTab(0); setState('result'); }
        if (j.status === 'error') { setError(j.error ?? '분석 중 오류가 났어요.'); setState('idle'); }
      } catch (e) { setError((e as Error).message); setState('idle'); }
    }, 3000);
    return () => { clearInterval(tick); clearInterval(poll); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state]);

  async function begin() {
    if (!id || !AGENT_API) return;
    setError('');
    let t = task;
    // 자유 입력은 시작 전에 API 의 의도 분류로 확정한다(실패하면 글자 규칙 짐작 그대로)
    if (kind === 'auto' && typed) t = await classify(typed).then(r => r.task).catch(() => guess);
    const input: RunInput = { store_id: id, task: t, query: typed || undefined };
    if (t === 'tactic') Object.assign(input, { mode, region: region.trim() || undefined, period_start: start, period_end: end, situation: situation.trim() || undefined });
    try {
      const { job_id } = await startRun(input);
      jobRef.current = job_id;
      setRunTask(t); setGuess(t); setRunQ(typed || (t === 'tactic' ? `${mode === 'weather' ? '날씨' : '행사'} 기준 상황 대응` : TYPES[t].name));
      setElapsed(0); setResult(null); setState('running');
    } catch (e) { setError((e as Error).message || 'AI 상담 서버에 연결하지 못했어요. 잠시 뒤 다시 시도해 주세요.'); }
  }

  return (
    <div className="oe"><div className="oe-page">
      <TopBar stores={stores} active="agent" storeId={id} />

      <header className="oe-pagehead">
        <div className="oe-pagehead__text">
          <p className="oe-pagehead__eyebrow eyebrow">AI CONSULTING</p>
          <h1 className="oe-pagehead__title page-title">AI 마케팅 상담</h1>
          <p className="oe-pagehead__desc body">
            {store ? `${store.name} · ${store.industry} · ${store.area ? `${store.area} 상권` : '상권 정보 없음'} 데이터를 AI 마케팅 팀이 함께 보고 전략, 상황 대응, 콘텐츠를 만들어 드려요.` : '가게 데이터로 전략, 상황 대응, 콘텐츠를 만들어 드려요.'}
          </p>
        </div>
        <div className="oe-pagehead__aside">
          <div className="ag-view" role="group" aria-label="보기 버전">
            {VIEWS.map(([v, name, tip]) => (
              <span className="ag-view__item" key={v}>
                <button type="button" className="label" aria-pressed={view === v} aria-describedby={`tip-${v}`} onClick={() => pickView(v)}>{name}</button>
                <span className="ag-tip body-sm" role="tooltip" id={`tip-${v}`}><b aria-hidden="true">ⓘ</b> {tip}</span>
              </span>
            ))}
          </div>
        </div>
      </header>

      <div className="oe-row ag-row">
        <section className="oe-card ag-ask" aria-label="상담 요청">
          <header className="oe-card__head"><div className="oe-card__heading"><h2 className="oe-card__title card-title">상담 요청</h2><p className="oe-card__sub meta">고민을 적거나 종류를 골라요</p></div></header>
          <div className="oe-card__body">
            <textarea ref={qRef} aria-label="고민 내용" placeholder="예: 비 오는 날 매출을 높일 방법을 알려줘" value={q} maxLength={1000}
              onChange={e => { setQ(e.target.value); setGuess(guessLocal(e.target.value)); }} />
            <div className="oe-chips" aria-label="예시 질문">
              {EXAMPLES.map(([text, t]) => <button key={text} type="button" className="oe-chip chip" onClick={() => { setQ(text); setGuess(t); }}>{text}</button>)}
            </div>
            {kind === 'auto' && typed && <p className="oe-note body-sm"><span>이 요청은 <Key>{TYPES[guess].name}</Key>(으)로 진행할게요. 바꾸려면 아래에서 골라 주세요.</span></p>}
            <fieldset><legend className="label">상담 종류</legend>
              <div className="ag-types body">
                {([['auto', '알아서 골라 주세요', '적어 주신 내용을 보고 AI가 골라요', ''], ...(Object.entries(TYPES) as [TaskKey, typeof TYPES[TaskKey]][]).map(([k, t]) => [k, t.name, t.desc, t.eta])] as [Kind, string, string, string][]).map(([k, name, desc, eta]) => (
                  <label key={k}><input type="radio" name="kind" value={k} checked={kind === k} onChange={() => setKind(k)} /><b>{name}</b><span className="meta">{eta}</span><small>{desc}</small></label>
                ))}
              </div>
            </fieldset>
            {showSituation && (
              <fieldset><legend className="label">상황 정보</legend>
                <div className="ag-fields meta">
                  <span className="oe-chips" role="group" aria-label="상황 기준">
                    <button type="button" className="oe-chip chip" aria-pressed={mode === 'weather'} onClick={() => setMode('weather')}>날씨 기준</button>
                    <button type="button" className="oe-chip chip" aria-pressed={mode === 'event'} onClick={() => setMode('event')}>행사 기준</button>
                  </span>
                  <label>지역<input value={region} maxLength={50} placeholder={store?.area ?? '예: 성수동'} onChange={e => setRegion(e.target.value)} /></label>
                  <div className="ag-dates">
                    <label>시작<input type="date" value={start} onChange={e => { setStart(e.target.value); if (e.target.value > end) setEnd(e.target.value); }} /></label>
                    <label>끝<input type="date" value={end} min={start} max={addDays(start, 31)} onChange={e => setEnd(e.target.value)} /></label>
                  </div>
                  <label>상황 설명 (선택)<textarea rows={2} maxLength={500} placeholder={mode === 'weather' ? '예: 주말에 강한 비 예보' : '예: 근처에서 큰 축제가 열려요'} value={situation} onChange={e => setSituation(e.target.value)} /></label>
                </div>
              </fieldset>
            )}
            {view === 'mockup' ? (
              <button className="oe-btn oe-btn--primary label ag-start" type="button" onClick={() => showSaved('mock')} disabled={state === 'running'}>목업 결과 보기</button>
            ) : (
              <>
                <button className="oe-btn oe-btn--primary label ag-start" type="button" onClick={() => showSaved('sample')} disabled={!samples[task] || state === 'running'}>
                  {samples[task] ? '예시 결과 보기' : '예시 결과를 준비하고 있어요'}
                </button>
                <button className="oe-btn oe-btn--outline label ag-start" type="button" onClick={begin} disabled={!AGENT_API || !id || state === 'running'}>
                  {state === 'running' ? '상담하고 있어요' : AGENT_API ? '직접 상담 시작' : '직접 상담 시작 (서버 준비 중)'}
                </button>
              </>
            )}
            <p className="meta ag-eta" role="status">{error ? <span className="ag-err">{error}</span> : view === 'mockup' ? '가짜 값으로 바로 보여 드려요' : `${TYPES[task].name} 기준 · 직접 상담은 시간이 걸려요`}</p>
          </div>
        </section>

        <div>
          {state === 'idle' && <Intro onPick={k => { setKind(k); qRef.current?.focus(); }} />}
          {state === 'running' && <Running task={runTask} elapsed={elapsed} />}
          {state === 'result' && result && <ResultView task={runTask} q={runQ} r={result} tab={tab} setTab={setTab} source={source} />}
        </div>
      </div>

      <footer className="jc-foot meta">
        <p>AI 가 만든 제안이라 사실과 다를 수 있어요. 실행하기 전에 가게 상황과 맞는지 확인해 주세요.</p>
        {view === 'result' && <p>한동안 쓰지 않았다면 첫 직접 상담은 서버가 깨어나느라 1분쯤 더 걸릴 수 있어요.</p>}
      </footer>
    </div></div>
  );
}

function Intro({ onPick }: { onPick: (k: TaskKey) => void }) {
  return (
    <div className="oe-group">
      <section className="oe-card oe-summary" aria-label="서비스 소개">
        <div className="oe-card__body">
          <p className="oe-summary__label label">처음이신가요</p>
          <h2 className="oe-summary__title insight-title">가게 데이터로 <span className="oe-mark">세 가지 상담</span>을 해 드려요</h2>
          <p className="oe-summary__dek body">매출, 손님 구성, 동네 유동인구, 날씨와 행사를 AI 마케팅 팀이 함께 봐요. 왼쪽에 고민을 적으면 <Key>1분 ~ 2분 30초</Key> 뒤 이 자리에서 탭으로 결과를 볼 수 있어요.</p>
          <div className="oe-summary__foot"><div className="oe-summary__tags"><span className="oe-tag chip">1 왼쪽에 고민 적기</span><span className="oe-tag chip">2 AI 가 분석</span><span className="oe-tag chip">3 탭으로 결과 보기</span></div></div>
        </div>
      </section>
      <div className="oe-row ag-3 stretch">
        {(Object.entries(TYPES) as [TaskKey, typeof TYPES[TaskKey]][]).map(([k, t]) => (
          <section className="oe-card" key={k}>
            <header className="oe-card__head"><div className="oe-card__heading"><p className="eyebrow oe-muted">{t.en}</p><h3 className="oe-card__title section-title">{t.name}</h3></div></header>
            <div className="oe-card__body">
              <p className="label">{t.when}</p>
              <ul className="jc-list body-sm">{t.gives.map(x => <li key={x}>{x}</li>)}</ul>
              <p className="meta ag-push">결과 탭: {t.tabs.map(x => x[0]).join(' / ')} · {t.eta}</p>
              <button className="oe-btn oe-btn--outline label" type="button" onClick={() => onPick(k)}>이 상담 고르기</button>
            </div>
          </section>
        ))}
      </div>
    </div>
  );
}

// 에이전트가 단계별 진행을 알려 주지 않아서 경과 시간과 예상 순서만 보여 준다
function Running({ task, elapsed }: { task: TaskKey; elapsed: number }) {
  const t = TYPES[task];
  const v = Math.min(0.95, elapsed / t.etaSec);
  return (
    <section className="oe-card" aria-live="polite">
      <header className="oe-card__head">
        <div className="oe-card__heading"><h2 className="oe-card__title card-title">{t.name}{task === 'content' ? '를' : '을'} 만들고 있어요</h2></div>
        <div className="oe-card__aside"><p className="ag-clock"><span className="numeral-md">{clock(elapsed)}</span><span className="meta">예상 {t.eta}</span></p></div>
      </header>
      <div className="oe-card__body">
        <div className="oe-progress wide" role="progressbar" aria-label="예상 시간 대비 경과" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(v * 100)}>
          <span className="oe-progress__track"><span className="oe-progress__fill" style={{ '--v': v } as React.CSSProperties} /></span>
        </div>
        <div className="oe-card__subhead"><p className="label">이런 순서로 진행돼요</p></div>
        <ol className="oe-ranklist">
          {t.steps.map(([name, what], i) => (
            <li className="oe-ranklist__item" key={name}><span className="oe-ranklist__no card-title">{i + 1}</span>
              <div className="oe-ranklist__body"><p className="oe-ranklist__name label">{name}</p><p className="meta oe-muted">{what}</p></div><span /></li>
          ))}
        </ol>
        <Note>{elapsed > t.etaSec * 1.5 ? '평소보다 오래 걸리고 있어요. 조금만 더 기다려 주세요.' : '다른 탭을 보고 와도 괜찮아요. 이 탭만 닫지 말아 주세요.'}</Note>
      </div>
    </section>
  );
}

function ResultView({ task, q, r, tab, setTab, source }: { task: TaskKey; q: string; r: Result; tab: number; setTab: (n: number) => void; source: Source }) {
  const tabs = TYPES[task].tabs;
  const panel = tabs[tab][1];
  const go = (p: Panel) => { const n = tabs.findIndex(t => t[1] === p); if (n >= 0) setTab(n); };
  return (
    <div className="oe-group">
      <SectionHead eyebrow={`RESULT · ${SOURCE[source]}`} title={`${TYPES[task].name} 결과`} note={`요청: ${q}`} />
      <nav className="oe-tabs ag-restabs" role="tablist" aria-label="결과">
        {tabs.map(([name], i) => <button key={name} type="button" className="oe-tab tab" role="tab" aria-selected={i === tab} onClick={() => setTab(i)}>{name}</button>)}
      </nav>
      {panel === 'cards' && <Cards r={r} onReport={tabs.some(t => t[1] === 'report') ? () => go('report') : undefined} />}
      {panel === 'map' && <MapPanel r={r} />}
      {panel === 'report' && (
        <Card title="보고서" sub="추천 전략과 실행 계획" aside={r.final_report ? <button className="oe-btn oe-btn--outline oe-btn--sm label" type="button" onClick={() => download(r.final_report, `${TYPES[task].name} 보고서.md`)}>보고서 내려받기</button> : undefined}>
          {r.final_report ? <Md text={r.final_report} className="ag-report body" /> : <Empty title="보고서가 만들어지지 않았어요" body="다시 상담을 시작해 주세요." />}
        </Card>
      )}
      {panel === 'tactic' && (
        <Card title="이번 주 상황 전술" sub="날씨와 행사를 보고 만들었어요">
          {r.tactical_card ? <Md text={r.tactical_card} className="ag-report body" /> : <Empty title="상황 분석이 만들어지지 않았어요" body="지역이나 기간을 바꿔 다시 시작해 주세요." />}
        </Card>
      )}
      {panel === 'content' && <ContentPanel r={r} />}
      {panel === 'channels' && <Channels r={r} />}
    </div>
  );
}

function download(text: string, name: string) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text], { type: 'text/markdown;charset=utf-8' }));
  a.download = name; a.click(); URL.revokeObjectURL(a.href);
}

function Cards({ r, onReport }: { r: Result; onReport?: () => void }) {
  const pick = r.selected_strategy ?? r.strategy_cards[0];
  if (!pick) return <section className="oe-card"><Empty title="전략 카드가 만들어지지 않았어요" body="다시 상담을 시작해 주세요." /></section>;
  const [tag, cls] = pr(pick.priority);
  return (
    <div className="oe-group">
      <div className="oe-row oe-row--top">
        <section className="oe-card oe-summary" aria-label="추천 전략">
          <div className="oe-card__body">
            <div className="jc-verdict">
              <div className="jc-stamp" aria-hidden="true"><small>장사친구</small><span>추천</span></div>
              <div>
                <p className="oe-summary__label label">추천 전략</p>
                <h3 className="oe-summary__title insight-title">{plain(pick.title)}</h3>
                <p className="oe-summary__dek body">{plain(pick.positioning_concept)}</p>
              </div>
            </div>
            <div className="oe-summary__foot">
              <div className="oe-summary__tags"><span className={`oe-tag chip ${cls}`}>{tag}</span></div>
              <p className="oe-summary__note meta">전략 {r.strategy_cards.length}가지 중 추천</p>
            </div>
          </div>
        </section>
        <section className="oe-action" aria-labelledby="act-title">
          <p className="oe-action__eyebrow eyebrow">EXPECTED · 기대 효과</p>
          <h3 id="act-title" className="oe-action__title section-title">{plain(pick.expected_outcome)}</h3>
          {pick.data_evidence?.length > 0 && <p className="oe-action__why body-sm">근거: {pick.data_evidence.slice(0, 2).map(plain).join(' / ')}</p>}
          {onReport && <div className="oe-action__foot"><span /><div className="oe-action__actions"><button className="oe-btn oe-btn--primary label" type="button" onClick={onReport}>보고서 보기</button></div></div>}
        </section>
      </div>
      <div className="oe-row ag-3">{r.strategy_cards.map((c, i) => <StrategyCardView key={i} c={c} />)}</div>
    </div>
  );
}

function StrategyCardView({ c }: { c: StrategyCard }) {
  const [tag, cls] = pr(c.priority);
  return (
    <Card title={plain(c.title)} aside={<span className={`oe-tag chip ${cls}`}>{tag}</span>}>
      <p className="body ag-sec">{plain(c.positioning_concept)}</p>
      <dl className="ag-4p body-sm">{P4.map(([k, name]) => c.strategy_4p?.[k] ? [<dt key={k} className="label">{name}</dt>, <dd key={`${k}v`}>{plain(c.strategy_4p[k])}</dd>] : null)}</dl>
      {c.data_evidence?.length > 0 && (
        <>
          <hr className="oe-card__divider" />
          <div className="oe-card__subhead"><p className="label">데이터 근거</p><p className="meta">{c.data_evidence.length}가지</p></div>
          <ul className="jc-list body-sm">{c.data_evidence.map((e, i) => <li key={i}>{plain(e)}</li>)}</ul>
        </>
      )}
      <Note>{plain(c.expected_outcome)}</Note>
    </Card>
  );
}

// 시장 위치: 무리 = 회색 빈 원(클수록 많음), 내 가게 = 블루 점. 색 값은 public/design/tokens.css 와 같다.
function MapPanel({ r }: { r: Result }) {
  const s = r.stp_output;
  const me = s?.store_current_position;
  const fig = useMemo<Fig | null>(() => {
    if (!s?.cluster_profiles?.length) return null;
    const axis = (k: string) => ({ title: { text: s.pc_axis_interpretation?.[k]?.interpretation ?? k, font: { size: 12 } }, gridcolor: '#f2f4f6', zerolinecolor: '#e5e8eb', showticklabels: false });
    const cs = s.cluster_profiles;
    return {
      data: [
        { type: 'scatter', mode: 'markers+text', x: cs.map(c => c.pc1_mean), y: cs.map(c => c.pc2_mean), text: cs.map(c => c.cluster_name), textposition: 'bottom center', textfont: { color: '#4e5968', size: 12 },
          marker: { size: cs.map(c => Math.max(12, Math.sqrt(c.store_count) * 7)), color: 'rgba(2,32,71,0.04)', line: { color: '#8b95a1', width: 1.5 } },
          customdata: cs.map(c => [c.characteristics, c.store_count]), hovertemplate: '<b>%{text}</b><br>%{customdata[0]}<br>%{customdata[1]}곳<extra></extra>' },
        ...(me ? [{ type: 'scatter', mode: 'markers+text', x: [me.pc1_score], y: [me.pc2_score], text: ['<b>내 가게</b>'], textposition: 'middle right', textfont: { color: '#191f28', size: 13 },
          marker: { size: 12, color: '#3182f6', line: { color: '#fff', width: 3 } }, hovertemplate: `<b>내 가게</b><br>${me.cluster_name}에 가까워요<extra></extra>` }] : []),
      ],
      layout: { height: 340, margin: { l: 36, r: 12, t: 8, b: 40 }, showlegend: false, paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)',
        font: { family: '"Pretendard Variable", Pretendard, system-ui, sans-serif', size: 12, color: '#5f6b78' }, xaxis: axis('PC1'), yaxis: axis('PC2') },
    };
  }, [s, me]);
  if (!s || !fig) return <section className="oe-card"><Empty title="시장 위치를 계산하지 못했어요" body="이 가게는 비슷한 가게 무리를 찾을 자료가 부족해요." /></section>;
  const total = s.cluster_profiles.reduce((a, c) => a + c.store_count, 0);
  return (
    <div className="oe-row oe-row--detail">
      <Card title="시장 위치" sub="비슷한 가게 무리와 내 가게" aside={<p className="oe-legend meta"><span><span className="oe-dot" />내 가게</span><span><span className="oe-dot oe-dot--compare" />가게 무리 (클수록 많음)</span></p>}>
        <Chart fig={fig} label="비슷한 가게 무리와 내 가게의 위치" />
        {me && <Note>내 가게는 <Key>{me.cluster_name}</Key>에 가장 가까워요.</Note>}
      </Card>
      <Card title="가게 무리" sub={`같은 업종 ${total.toLocaleString()}곳`}>
        <ol className="oe-ranklist">
          {s.cluster_profiles.map((c, i) => (
            <li className="oe-ranklist__item" key={c.cluster_name}><span className="oe-ranklist__no card-title">{i + 1}</span>
              <div className="oe-ranklist__body"><p className="oe-ranklist__name label">{c.cluster_name} {me?.cluster_name === c.cluster_name && <span className="oe-flag oe-flag--key flag">내 가게</span>}</p><p className="meta oe-muted">{plain(c.characteristics)}</p></div>
              <p className="oe-ranklist__figures delta"><span className="oe-ranklist__value">{c.store_count}곳</span></p></li>
          ))}
        </ol>
      </Card>
    </div>
  );
}

const asList = (x?: string | string[]) => (Array.isArray(x) ? x : (x ?? '').split(',')).map(s => plain(s)).filter(Boolean);

function ContentPanel({ r }: { r: Result }) {
  const g = r.content_guide;
  if (!g) return <section className="oe-card"><Empty title="콘텐츠 가이드가 만들어지지 않았어요" body="다시 상담을 시작해 주세요." /></section>;
  const mood = g.mood_board ?? [];
  return (
    <div className="oe-group">
      <div className="oe-row oe-row--top">
        <section className="oe-card oe-summary" aria-label="콘텐츠 방향">
          <div className="oe-card__body">
            <p className="oe-summary__label label">콘텐츠 방향</p>
            <p className="oe-summary__dek body">{plain(g.overall_strategy)}</p>
          </div>
        </section>
        <Card title="말투와 대상">
          <div className="oe-summary__tags">{asList(g.brand_tone).map(t => <span key={t} className="oe-tag chip">{t}</span>)}</div>
          <p className="body ag-sec">{plain(g.target_audience)}</p>
        </Card>
      </div>
      <div className="oe-row oe-row--wide-left">
        {mood.length > 0 && (
          <Card title="분위기 참고 사진" sub="키워드로 찾은 사진이에요">
            <div className="ag-mood">{mood.map((k, i) => <Mood key={k} label={k} search={g.mood_board_en?.[i] || k} />)}</div>
            <p className="meta oe-muted">사진 제공: Pexels</p>
          </Card>
        )}
        {!!g.do_not_list?.length && <Card title="피해야 할 것"><ul className="jc-list body">{g.do_not_list.map(x => <li key={x}>{plain(x)}</li>)}</ul></Card>}
      </div>
    </div>
  );
}

function Mood({ label, search }: { label: string; search: string }) {
  const [img, setImg] = useState<{ img?: string; alt?: string } | null>(null);
  useEffect(() => { let alive = true; getImage(search).then(x => alive && setImg(x)).catch(() => {}); return () => { alive = false; }; }, [search]);
  return <figure className="meta">{img?.img && <img src={img.img} alt={img.alt ?? label} loading="lazy" />}<figcaption>{plain(label)}</figcaption></figure>;
}

function Channels({ r }: { r: Result }) {
  const chs = r.content_guide?.channels ?? [];
  if (!chs.length) return <section className="oe-card"><Empty title="채널별 가이드가 만들어지지 않았어요" body="다시 상담을 시작해 주세요." /></section>;
  return (
    <div className="oe-row oe-row--half">
      {chs.map(c => {
        const tags = (c.hashtags ?? []).map(h => (h.startsWith('#') ? h : `#${h}`)).join(' ');
        return (
          <Card key={c.channel_name} title={plain(c.channel_name)} sub={c.visual_direction?.length ? `사진 방향: ${c.visual_direction.map(plain).join(', ')}` : undefined}>
            <div className="ag-facts">
              <p><span className="meta">형식</span><span className="label">{plain(c.post_format)}</span></p>
              <p><span className="meta">올리는 횟수</span><span className="label">{plain(c.posting_frequency)}</span></p>
              <p><span className="meta">올리기 좋은 시간</span><span className="label">{plain(c.best_time)}</span></p>
            </div>
            <hr className="oe-card__divider" />
            <div className="oe-card__subhead"><p className="label">바로 쓸 수 있는 문구</p></div>
            <ul className="jc-list ag-copy body">
              {[...(c.copy_examples ?? []).map(plain), ...(tags ? [tags] : [])].map(x => <li key={x}><span>{x}</span><CopyButton text={x} /></li>)}
            </ul>
            {!!c.content_tips?.length && (
              <>
                <hr className="oe-card__divider" />
                <div className="oe-card__subhead"><p className="label">만들 때 요령</p></div>
                <ul className="jc-list body-sm">{c.content_tips.map(t => <li key={t}>{plain(t)}</li>)}</ul>
              </>
            )}
          </Card>
        );
      })}
    </div>
  );
}

function CopyButton({ text }: { text: string }) {
  const [done, setDone] = useState(false);
  return <button className="oe-btn oe-btn--outline oe-btn--sm label" type="button" onClick={() => navigator.clipboard?.writeText(text).then(() => { setDone(true); setTimeout(() => setDone(false), 1500); })}>{done ? '복사됨' : '복사'}</button>;
}
