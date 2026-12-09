'use client';
// AI 마케팅 상담. mockup/agent.html(v3) 구성: 왼쪽 상담 요청, 오른쪽이 시작 전 → 진행 → 결과 탭으로 바뀐다.
// 에이전트는 Python(api/main.py) 이 돌리고 이 화면은 잡을 시작한 뒤 몇 초마다 상태만 조회한다.
import { useEffect, useMemo, useRef, useState } from 'react';
import Chart from '../../components/Chart';
import { Card, Empty, Key, Md, Note, SectionHead, TopBar, plain } from '../../components/ui';
import { AGENT_API, classify, getImage, getJob, startRun, type ProgressNote, type Result, type RunInput, type Situation, type Stage, type StrategyCard, type TaskKey } from '../../lib/agent';
import { MOCKS } from '../../lib/agentMock';
import type { Fig } from '../../lib/charts';
import { getJSON, type StoreIndex } from '../../lib/data';
import { goWelcome, myStore } from '../../lib/store';

type Kind = 'auto' | TaskKey;
// 보기: 결과 버전(지금 에이전트를 직접 실행) / 목업 버전(체험용 가게로 미리 실행해 둔 실제 결과, lib/agentMock). 결과가 어디서 왔는지는 Source 로 꼬리표를 단다.
type View = 'result' | 'mockup';
type Source = 'mock' | 'live';
const VIEWS: [View, string, string][] = [
  ['result', '결과 버전', '실제 상담 결과를 실제로 출력한 예시를 보여줘요.\n전체 AI 상담 실제 결과물 출력은 10분 정도 소요돼요.'],
  ['mockup', '목업 버전', '미리 실제 분석 결과를 화면에 보여주는 버전이에요. \n 실제 Agent 실행 시 이렇게 결과가 나와요.'],
];
const SOURCE: Record<Source, string> = { mock: '미리 실행한 결과', live: '방금 실행' };
// 진행 단계. 에이전트 그래프가 실제로 도는 순서이고 TYPES 의 steps 도 이 순서로 3개다: 시장 분석팀 → 전략 수립팀 → 상담 종류별 출력.
// 키와 순서는 agent/agents/marketing_system.py 의 STAGES 와 맞춘다
const STAGES: Stage[] = ['market', 'strategy', 'output'];
const TEAM_STEPS: [string, string][] = [['시장 분석팀', '비슷한 가게 무리와 우리 가게 위치를 찾아요'], ['전략 수립팀', '매출, 손님 구성을 전략 항목에 맞추고 전략 카드 3장을 만들어요']];
const TYPES: Record<TaskKey, { name: string; en: string; desc: string; eta: string; etaSec: number; when: string; gives: string[]; tabs: [string, Panel][]; steps: [string, string][] }> = {
  strategy: { name: '종합 전략', en: 'STRATEGY', desc: '시장 분석부터 전략 3가지와 보고서까지', eta: '1분 ~ 1분 30초', etaSec: 90, when: '가게 방향을 처음부터 잡고 싶을 때',
    gives: ['데이터 근거가 붙은 전략 카드 3장과 추천 1개', '비슷한 가게들 속 우리 가게 위치', '실행 계획이 담긴 보고서'],
    tabs: [['전략 카드', 'cards'], ['시장 위치', 'map'], ['최종 보고서', 'report']],
    steps: [...TEAM_STEPS, ['보고서 작성', '추천 전략과 실행 계획을 정리해요']] },
  tactic: { name: '상황 전술', en: 'TACTIC', desc: '날씨나 행사에 맞춘 이번 주 대응', eta: '2분 ~ 2분 30초', etaSec: 150, when: '비, 폭염, 동네 행사에 바로 대응할 때',
    gives: ['날씨, 행사 요약과 이번 주 할 일', '종합 전략 분석의 전략 카드 3장', '종합 전략 분석의 우리 가게 위치'],
    tabs: [['전략 카드 (종합 전략)', 'cards'], ['상황 전술', 'tactic'], ['시장 위치 (종합 전략)', 'map']],
    steps: [...TEAM_STEPS, ['상황 전술 작성', '날씨 예보나 동네 행사를 찾아 이번 주 할 일을 정리해요']] },
  content: { name: '콘텐츠 가이드', en: 'CONTENT', desc: '인스타그램 등 채널별 글과 사진 방향', eta: '1분 ~ 1분 30초', etaSec: 90, when: 'SNS 에 무엇을 올릴지 막막할 때',
    gives: ['브랜드 말투, 대상 손님, 분위기 사진', '채널별 문구와 해시태그(바로 복사)', '올리는 시간, 횟수, 피해야 할 것'],
    tabs: [['콘텐츠 방향', 'content'], ['채널별 가이드', 'channels'], ['보고서', 'report']],
    steps: [...TEAM_STEPS, ['콘텐츠 가이드 작성', '분위기 사진과 채널별 가이드를 만들어요']] },
};
type Panel = 'cards' | 'map' | 'report' | 'tactic' | 'content' | 'channels';
const EXAMPLES: [string, TaskKey][] = [['비 오는 날 매출을 높일 방법을 알려줘', 'tactic'], ['인스타그램 콘텐츠 아이디어가 필요해', 'content'], ['우리 가게 마케팅 전략을 처음부터 짜 줘', 'strategy']];
const PRIORITY: Record<string, [string, string]> = { high: ['먼저 할 일', 'oe-tag--good'], medium: ['다음 할 일', ''], low: ['여유 있을 때', ''] };
const P4: [string, string][] = [['product', '상품'], ['price', '가격'], ['place', '장소'], ['promotion', '알리기']];
const today = () => new Date().toLocaleDateString('sv-SE'); // YYYY-MM-DD (현지 날짜)
const addDays = (s: string, n: number) => { const d = new Date(`${s}T00:00:00`); d.setDate(d.getDate() + n); return d.toLocaleDateString('sv-SE'); };
const FORECAST_DAYS = 15; // 날씨 예보 범위(오늘+15일). 서버 규칙은 agent/marketing_helpers.py 의 FORECAST_DAYS, 바꾸면 같이 고친다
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
  // 알아서 모드: 서버 분류 결과를 먼저 보여 주고(confirmed) 한 번 더 눌러야 실행한다. 글을 고치면 다시 분류한다
  const [confirmed, setConfirmed] = useState(false);
  const [pending, setPending] = useState<'' | 'classify' | 'start'>('');
  const busy = useRef(false); // 두 번 눌러도 분류와 실행이 한 번만 나가게(pending 은 다음 렌더에야 바뀐다)
  const type = (text: string, t: TaskKey) => { setQ(text); setGuess(t); setConfirmed(false); };
  const forecastEnd = addDays(today(), FORECAST_DAYS);
  const maxEnd = mode === 'weather' && forecastEnd < addDays(start, 31) ? forecastEnd : addDays(start, 31);
  function pickMode(m: 'weather' | 'event') {
    setMode(m);
    if (m === 'weather') { if (start > forecastEnd) setStart(forecastEnd); if (end > forecastEnd) setEnd(forecastEnd); }
  }

  // 오른쪽: 상태
  const [state, setState] = useState<'idle' | 'running' | 'result'>('idle');
  const [runTask, setRunTask] = useState<TaskKey>('strategy');
  const [runQ, setRunQ] = useState('');
  const [elapsed, setElapsed] = useState(0);
  const [stage, setStage] = useState<Stage | null>(null);
  const [notes, setNotes] = useState<ProgressNote[]>([]);
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState('');
  const [tab, setTab] = useState(0);
  const jobRef = useRef<string | null>(null);

  // 보기 전환. 처음에는 기다림 없는 목업 버전을 연다
  const [view, setView] = useState<View>('mockup');
  const [source, setSource] = useState<Source>('mock');
  useEffect(() => { if (new URLSearchParams(location.search).get('view') === 'result') setView('result'); }, []);
  function pickView(v: View) {
    if (v === view) return;
    setView(v); setError('');
    if (state === 'result') setState('idle'); // 진행 중인 실제 상담은 그대로 둔다
  }
  // 목업: 고른 상담 종류의 미리 실행한 결과. 요청 문구는 실제로 보낸 것을 보여 준다(입력한 글과 무관)
  function showMock() {
    const m = MOCKS[task];
    setError(''); setSource('mock'); setRunTask(task); setRunQ(`${m.query} · ${m.store.name} · ${m.ran} 실행`); setResult(m.result); setTab(0); setState('result');
  }
  const qRef = useRef<HTMLTextAreaElement>(null);
  // 왼쪽 상담 요청 패널 접기. 오류 문구는 패널 안에 나오므로 오류가 나면 다시 편다
  const [open, setOpen] = useState(true);
  useEffect(() => { if (error) setOpen(true); }, [error]);

  useEffect(() => {
    getJSON<StoreIndex[]>('stores.json').then(list => {
      setStores(list);
      const mine = myStore(list); // 온보딩에서 고른 가게만 상담한다. 없으면 온보딩으로
      if (mine) setId(mine); else goWelcome();
    }).catch(() => setError('가맹점 목록을 불러오지 못했어요. 새로고침해 주세요.'));
  }, []);
  useEffect(() => { setRegion(''); }, [id]);
  useEffect(() => { if (id) history.replaceState(null, '', `?view=${view}`); }, [id, view]);

  // 자유 입력일 때 의도를 짐작한다: 글자 규칙 짐작은 목업 버전과 분류 실패 때만 쓰고, 직접 상담은 API 분류로 확정한다
  const guessLocal = (t: string): TaskKey => (/비|날씨|눈|폭염|축제|행사|이벤트/.test(t) ? 'tactic' : /인스타|콘텐츠|블로그|sns|SNS|해시태그|사진|포스팅/.test(t) ? 'content' : 'strategy');
  const typed = q.trim();
  const needConfirm = view === 'result' && kind === 'auto' && !!typed && !confirmed;
  // 상황 칸은 상담 종류가 정해진 뒤에만: 직접 고름, 서버 분류 확인됨, 목업 버전(글자 규칙 짐작)
  const showSituation = task === 'tactic' && (kind === 'tactic' || (!!typed && (confirmed || view === 'mockup')));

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
        setElapsed(j.elapsed); setStage(j.stage ?? null); setNotes(j.notes ?? []);
        if (j.status === 'done' && j.result) { setSource('live'); setResult(j.result); setTab(0); setState('result'); }
        if (j.status === 'error') { setError(j.error ?? '분석 중 오류가 났어요.'); setState('idle'); }
      } catch (e) { setError((e as Error).message); setState('idle'); }
    }, 3000);
    return () => { clearInterval(tick); clearInterval(poll); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state]);

  async function begin() {
    if (!id || !AGENT_API || busy.current) return;
    busy.current = true; setError('');
    try {
      if (needConfirm) { // 첫 번째 누름: 분류만 한다(실패하면 글자 규칙 짐작)
        setPending('classify');
        const t = await classify(typed).then(r => r.task).catch(() => guess);
        if (qRef.current?.value.trim() === typed) { setGuess(t); setConfirmed(true); } // 기다리는 동안 글이 바뀌었으면 버린다
        return;
      }
      setPending('start');
      const input: RunInput = { store_id: id, task, query: typed || undefined };
      if (task === 'tactic') Object.assign(input, { mode, region: region.trim() || undefined, period_start: start, period_end: end, situation: situation.trim() || undefined });
      const { job_id } = await startRun(input);
      jobRef.current = job_id;
      setRunTask(task); setRunQ(typed || (task === 'tactic' ? `${mode === 'weather' ? '날씨' : '행사'} 기준 상황 대응` : TYPES[task].name));
      setElapsed(0); setStage(null); setNotes([]); setResult(null); setState('running');
    } catch (e) { setError((e as Error).message || 'AI 상담 서버에 연결하지 못했어요. 잠시 뒤 다시 시도해 주세요.'); }
    finally { busy.current = false; setPending(''); }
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

      <div className={`oe-row ag-row${open ? '' : ' ag-row--closed'}`}>
        <section className="oe-card ag-ask" aria-label="상담 요청">
          <header className="oe-card__head">
            {open && <div className="oe-card__heading"><h2 className="oe-card__title card-title">상담 요청</h2><p className="oe-card__sub meta">고민을 적거나 종류를 골라요</p></div>}
            <div className="oe-card__aside"><button type="button" className="oe-btn oe-btn--outline oe-btn--sm label" aria-expanded={open} aria-controls="ag-ask-body" onClick={() => setOpen(!open)}>{open ? '접기' : '상담 요청 펼치기'}</button></div>
          </header>
          <div className="oe-card__body" id="ag-ask-body" style={open ? undefined : { display: 'none' }}>
            <textarea ref={qRef} aria-label="고민 내용" placeholder="예: 비 오는 날 매출을 높일 방법을 알려줘" value={q} maxLength={1000}
              onChange={e => type(e.target.value, guessLocal(e.target.value))} />
            <div className="oe-chips" aria-label="예시 질문">
              {EXAMPLES.map(([text, t]) => <button key={text} type="button" className="oe-chip chip" onClick={() => type(text, t)}>{text}</button>)}
            </div>
            {kind === 'auto' && typed && view === 'mockup' && <p className="oe-note body-sm"><span>이 요청은 <Key>{TYPES[guess].name}</Key>(으)로 진행할게요. 바꾸려면 아래에서 골라 주세요.</span></p>}
            {kind === 'auto' && typed && view === 'result' && confirmed && (
              <div className="oe-note body-sm" role="status"><div>
                <p>이 고민은 <Key>{TYPES[guess].name}</Key> 상담이 맞아 보여요.{guess === 'tactic' ? ' 아래 상황 정보를 확인하고 시작해 주세요.' : ''}</p>
                <span className="oe-chips" role="group" aria-label="다른 상담으로 바꾸기" style={{ marginTop: 'var(--space-8)' }}>
                  {(Object.keys(TYPES) as TaskKey[]).filter(k => k !== guess).map(k => <button key={k} type="button" className="oe-chip chip" onClick={() => setKind(k)}>{TYPES[k].name}(으)로 바꾸기</button>)}
                </span>
              </div></div>
            )}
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
                    <button type="button" className="oe-chip chip" aria-pressed={mode === 'weather'} onClick={() => pickMode('weather')}>날씨 기준</button>
                    <button type="button" className="oe-chip chip" aria-pressed={mode === 'event'} onClick={() => pickMode('event')}>행사 기준</button>
                  </span>
                  <label>지역<input value={region} maxLength={50} placeholder={store?.area ?? '예: 성수동'} onChange={e => setRegion(e.target.value)} /></label>
                  <div className="ag-dates">
                    <label>시작<input type="date" value={start} max={mode === 'weather' ? forecastEnd : undefined} onChange={e => { setStart(e.target.value); if (e.target.value > end) setEnd(e.target.value); }} /></label>
                    <label>끝<input type="date" value={end} min={start} max={maxEnd} onChange={e => setEnd(e.target.value)} /></label>
                  </div>
                  {mode === 'weather' && <span>날씨 예보는 {forecastEnd.slice(5).replace('-', '월 ')}일까지 볼 수 있어요</span>}
                  <label>상황 설명 (선택)<textarea rows={2} maxLength={500} placeholder={mode === 'weather' ? '예: 주말에 강한 비 예보' : '예: 근처에서 큰 축제가 열려요'} value={situation} onChange={e => setSituation(e.target.value)} /></label>
                </div>
              </fieldset>
            )}
            {view === 'mockup' ? (
              <button className="oe-btn oe-btn--primary label ag-start" type="button" onClick={showMock} disabled={state === 'running'}>미리 실행한 결과 보기</button>
            ) : (
              <button className="oe-btn oe-btn--primary label ag-start" type="button" onClick={begin} disabled={!AGENT_API || !id || state === 'running' || !!pending}>
                {pending === 'classify' ? '고민을 읽고 있어요…' : state === 'running' || pending ? '상담하고 있어요' : !AGENT_API ? '직접 상담 시작 (서버 준비 중)' : needConfirm ? '상담 종류 확인' : '직접 상담 시작'}
              </button>
            )}
            <p className="meta ag-eta" role="status">{error ? <span className="ag-err">{error}</span> : view === 'mockup' ? `${TYPES[task].name} · ${MOCKS[task].store.name} 가게로 미리 실행한 실제 결과예요` : pending === 'classify' ? '고민을 읽고 어떤 상담이 맞는지 고르고 있어요' : needConfirm ? '먼저 어떤 상담이 맞는지 확인해요 · 아직 상담을 시작하지 않아요' : `${TYPES[task].name} 기준 · 직접 상담은 시간이 걸려요`}</p>
          </div>
        </section>

        <div>
          {state === 'idle' && <Intro onPick={k => { setKind(k); setOpen(true); setTimeout(() => qRef.current?.focus()); }} />}
          {state === 'running' && <Running task={runTask} elapsed={elapsed} stage={stage} notes={notes} />}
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

// 지금 도는 단계는 API 가 알려 준다(job.stage). 진행 바는 예상 시간 대비 경과라 단계와 따로 움직인다
// 서버의 안내는 단계가 끝날 때 몇 줄씩 한꺼번에 온다. 읽을 수 있게 한 줄씩 차례로 보여 준다
const NOTE_GAP_MS = 2200;
const NOTE_KEEP = 6;  // 화면에 남기는 최근 안내 줄 수

function NoteFeed({ notes }: { notes: ProgressNote[] }) {
  const [shown, setShown] = useState(0);
  useEffect(() => {
    if (shown >= notes.length) return;
    const t = setTimeout(() => setShown(n => n + 1), shown === 0 ? 0 : NOTE_GAP_MS);
    return () => clearTimeout(t);
  }, [shown, notes.length]);
  const visible = notes.slice(0, shown);
  if (!visible.length) return null;
  const from = Math.max(0, visible.length - NOTE_KEEP);
  return (
    <>
      <div className="oe-card__subhead"><p className="label">지금 하고 있는 일</p><p className="meta">{visible.length}가지 확인</p></div>
      <ol className="ag-notes body-sm" aria-live="polite">
        {visible.slice(from).map((n, i, arr) => (
          <li key={from + i} className={i === arr.length - 1 ? 'is-now' : undefined}>
            <span className="meta">{clock(n.t)}</span><span>{plain(n.text)}{i === arr.length - 1 && <span className="ag-dots" aria-hidden="true" />}</span>
          </li>
        ))}
      </ol>
    </>
  );
}

function Running({ task, elapsed, stage, notes }: { task: TaskKey; elapsed: number; stage: Stage | null; notes: ProgressNote[] }) {
  const t = TYPES[task];
  const v = Math.min(0.95, elapsed / t.etaSec);
  const now = stage ? STAGES.indexOf(stage) : -1; // -1: 첫 단계 전(서버 준비, 앞 상담 대기)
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
        <div className="oe-card__subhead"><p className="label">AI 마케팅 팀 진행 상황</p></div>
        <ol className="oe-ranklist">
          {t.steps.map(([name, what], i) => (
            <li className="oe-ranklist__item" key={name} aria-current={i === now ? 'step' : undefined}><span className="oe-ranklist__no card-title">{i + 1}</span>
              <div className="oe-ranklist__body"><p className="oe-ranklist__name label">{name}</p><p className="meta oe-muted">{what}</p></div>
              {i < now ? <span className="oe-tag chip">완료</span> : i === now ? <span className="oe-tag oe-tag--good chip">진행 중</span> : <span className="meta oe-muted">대기</span>}</li>
          ))}
        </ol>
        <NoteFeed notes={notes} />
        <Note>{elapsed > t.etaSec * 1.5 ? '평소보다 오래 걸리고 있어요. 조금만 더 기다려 주세요.' : now < 0 ? '상담을 준비하고 있어요. 곧 첫 단계가 시작돼요.' : '다른 탭을 보고 와도 괜찮아요. 이 탭만 닫지 말아 주세요.'}</Note>
      </div>
    </section>
  );
}

function ResultView({ task, q, r, tab, setTab, source }: { task: TaskKey; q: string; r: Result; tab: number; setTab: (n: number) => void; source: Source }) {
  const tabs = TYPES[task].tabs;
  const panel = tabs[tab][1];
  const go = (p: Panel) => { const n = tabs.findIndex(t => t[1] === p); if (n >= 0) setTab(n); };
  const lite = r.models?.find(m => m.includes('lite'));  // 429·503 으로 대체 모델이 답한 실행 (agent/llm.py)
  return (
    <div className="oe-group">
      <SectionHead eyebrow={`RESULT · ${SOURCE[source]}`} title={`${TYPES[task].name} 결과`} note={`요청: ${q}`} />
      <nav className="oe-tabs ag-restabs" role="tablist" aria-label="결과">
        {tabs.map(([name], i) => <button key={name} type="button" className="oe-tab tab" role="tab" aria-selected={i === tab} onClick={() => setTab(i)}>{name}</button>)}
      </nav>
      {lite && <Note attention>기본 모델이 붐벼서 간이 모델({lite})로 만든 결과예요. 내용이 평소보다 단순할 수 있어요.</Note>}
      {task === 'tactic' && (panel === 'cards' || panel === 'map') && (
        <Note>상황 전술은 <Key>종합 전략 분석</Key>(시장 위치, 전략 카드)을 기본으로 포함해요. 아래는 이번 실행에서 함께 만든 결과이고, 상황 전술은 이 가운데 추천 전략을 바탕으로 썼어요.</Note>
      )}
      {panel === 'cards' && <Cards r={r} onReport={tabs.some(t => t[1] === 'report') ? () => go('report') : undefined} />}
      {panel === 'map' && <MapPanel r={r} />}
      {panel === 'report' && (
        <Card title="보고서" sub="진단, 전략, 실행 계획" aside={r.final_report ? <DownloadButton onClick={() => download(r.final_report, `${TYPES[task].name} 보고서.md`)} /> : undefined}>
          {r.final_report ? <Md text={r.final_report} className="ag-report body" /> : <Empty title="보고서가 만들어지지 않았어요" body="다시 상담을 시작해 주세요." />}
        </Card>
      )}
      {panel === 'tactic' && (
        <div className="oe-group">
          {r.situation && <SituationCard x={r.situation} base={r.selected_strategy?.title} />}
          <Card title="이번 기간 상황 전술" sub="날씨와 행사를 보고 만들었어요" aside={r.tactical_card ? <DownloadButton onClick={() => download(r.tactical_card!, '상황 전술.md')} /> : undefined}>
            {r.tactical_card ? <Md text={r.tactical_card} className="ag-report body" /> : <Empty title="상황 전술이 만들어지지 않았어요" body="지역이나 기간을 바꿔 다시 시작해 주세요." />}
          </Card>
        </div>
      )}
      {panel === 'content' && <ContentPanel r={r} />}
      {panel === 'channels' && <Channels r={r} />}
    </div>
  );
}

const DownloadButton = ({ onClick }: { onClick: () => void }) => <button className="oe-btn oe-btn--outline oe-btn--sm label" type="button" onClick={onClick}>글로 내려받기</button>;

// 상황 전술이 실제로 수집한 예보 수치와 행사. 전술 본문(모델이 쓴 글)과 따로 보여 줘서 무엇을 보고 썼는지 알 수 있게 한다
function SituationCard({ x, base }: { x: Situation; base?: string }) {
  const wx = x.weather;
  return (
    <Card title="이번 기간 상황" sub={x.period.filter(Boolean).join(' ~ ') || '기간 미정'}>
      <div className="ag-stack">
        {wx && (
          <div className="ag-wx body-sm">
            <p><span className="meta">평균 기온</span><span className="label">{wx.temp_mean}°C</span></p>
            <p><span className="meta">최저 ~ 최고</span><span className="label">{wx.tmin} ~ {wx.tmax}°C</span></p>
            <p><span className="meta">강수확률 평균</span><span className="label">{wx.pop_mean == null ? '자료 없음' : `${Math.round(wx.pop_mean)}%`}</span></p>
            <p><span className="meta">예상 강수량</span><span className="label">{wx.rain_mm}mm</span></p>
          </div>
        )}
        {x.signals.length > 0 && <ul className="jc-list body-sm">{x.signals.map((g, i) => <li key={i}>{plain(g.title)}</li>)}</ul>}
        {!wx && !x.signals.length && <p className="body-sm ag-sec">{plain(x.summary)}</p>}
        {base && <Note>바탕 전략(종합 전략 분석): <Key>{plain(base)}</Key></Note>}
      </div>
    </Card>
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
    const label = (k: string) => { const f = (s.pc_axis_interpretation?.[k]?.top_features ?? []).map(x => x.설명 || x.속성).slice(0, 2); return f.length ? f.join(' · ') : s.pc_axis_interpretation?.[k]?.interpretation ?? k; };
    const axis = (k: string) => ({ title: { text: label(k), font: { size: 12 } }, gridcolor: '#f2f4f6', zerolinecolor: '#e5e8eb', showticklabels: false });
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
