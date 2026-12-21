// AI 마케팅 상담 API(api/main.py) 호출과 결과 모양.
// 주소는 빌드할 때 정한다: NEXT_PUBLIC_AGENT_API=https://... npm run build. 비어 있으면 화면이 '준비 중'을 보여 준다.
export const AGENT_API = (process.env.NEXT_PUBLIC_AGENT_API ?? '').replace(/\/$/, '');

export type TaskKey = 'strategy' | 'tactic' | 'content';
export type StrategyCard = { title: string; positioning_concept: string; strategy_4p: Record<string, string>; expected_outcome: string; priority: string; data_evidence: string[] };
export type Cluster = { cluster_name: string; characteristics: string; store_count: number; pc1_mean: number; pc2_mean: number };
export type Stp = {
  cluster_profiles: Cluster[];
  pc_axis_interpretation: Record<string, { interpretation: string; top_features?: { 설명?: string; 속성: string }[] }>;
  store_current_position: { cluster_name: string; pc1_score: number; pc2_score: number } | null;
};
export type Channel = { channel_name: string; post_format: string; visual_direction: string[]; copy_examples: string[]; hashtags: string[]; posting_frequency: string; best_time: string; content_tips: string[] };
export type ContentGuide = { target_audience?: string; brand_tone?: string | string[]; mood_board?: string[]; mood_board_en?: string[]; channels?: Channel[]; overall_strategy?: string; do_not_list?: string[] };
// 상황 전술이 수집한 이번 기간 상황(agent/agents/marketing_system.py 의 state['situation']). 미리 실행한 결과(agentMock)에는 없다
export type Situation = {
  summary: string; period: [string | null, string | null]; signals: { title: string; url?: string | null }[];
  weather: { temp_mean: number; tmin: number; tmax: number; pop_mean: number | null; rain_mm: number } | null;
};
export type Result = {
  stp_output: Stp | null; strategy_cards: StrategyCard[]; selected_strategy: StrategyCard | null;
  final_report: string; tactical_card: string | null; content_guide: ContentGuide | null;
  situation?: Situation | null; models?: string[];
};
// 진행 단계 키. 지금 도는 단계를 API 가 job.stage 로 알려 준다(agent/agents/marketing_system.py 의 STAGES). 첫 단계 전에는 null
export type Stage = 'market' | 'strategy' | 'output';
// 사장님 화면용 진행 안내(agent 의 note_callback). t 는 상담 시작부터 지난 초. 시스템 로그(messages)와 따로 온다
export type ProgressNote = { t: number; text: string };
export type Job = { status: 'running' | 'done' | 'error'; task: TaskKey; stage: Stage | null; elapsed: number; result: Result | null; error: string | null; notes?: ProgressNote[] };
export type RunInput = { store_id: string; task: TaskKey; query?: string; mode?: 'weather' | 'event'; region?: string; period_start?: string; period_end?: string; situation?: string };

async function call<T>(path: string, body?: object): Promise<T> {
  const res = await fetch(`${AGENT_API}${path}`, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : undefined)
    .catch(() => { throw new Error('AI 상담 서버에 연결하지 못했어요. 잠시 뒤 다시 시도해 주세요.'); });
  const data = await res.json().catch(() => null);
  // FastAPI 오류: { detail: '문구' } 또는 입력 검증 실패 목록
  if (!res.ok) throw new Error(typeof data?.detail === 'string' ? data.detail : '요청을 처리하지 못했어요. 입력을 확인해 주세요.');
  return data as T;
}

export const classify = (text: string) => call<{ task: TaskKey }>('/intent', { text });
export const startRun = (input: RunInput) => call<{ job_id: string }>('/marketing/run', input);
export const getJob = (id: string) => call<Job>(`/marketing/jobs/${id}`);
export const getImage = (keyword: string) => call<{ img?: string; alt?: string; photographer?: string; photographer_url?: string }>(`/images?keyword=${encodeURIComponent(keyword)}`);
