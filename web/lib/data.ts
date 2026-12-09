// 사전 계산 JSON (scripts/build_dashboard_json.py 산출, public/dashboard/) 의 모양
export type Trace = { name?: string; x?: (string | number)[]; y?: (number | null)[]; r?: (number | null)[]; theta?: string[]; values?: (number | null)[]; labels?: string[] };
export type StoreIndex = { id: string; name: string; industry: string; area: string | null };
export type StoreData = {
  id: string; name: string; industry: string; area: string | null; areaEstimated: boolean; opened: string | null; period: [string, string];
  kpi: Record<'sales' | 'count' | 'customers' | 'ticket', number | null>;
  // cuts: [우수 하한, 양호 하한] 점수(전체 가맹점 상위 25%, 하위 25% 경계). topPct: 전체 가맹점 중 상위 몇 %
  summary: { score: number; avg: number; comment: string; cuts: [number, number]; topPct: number };
  charts: { strength: Trace[]; detail: { title: string; traces: Trace[] }[]; compete: Trace[] | null; age: Trace[] | null; gender: Trace[] | null; type: Trace[] | null; retention: Trace[] | null };
  texts: { comparison?: string; strength?: Record<string, string>; detail?: string | null; type?: string | null };
  insights: { strengths: string[]; warnings: string[]; suggestions: { title: string; reason: string; action: string }[] };
};
export type FlowData = {
  area: string; dongs: string[];
  charts: { time: Trace[] | null; age: Trace[] | null; gender: Trace[] | null };
  insights: { type: string; time?: number; age_group?: string }[];
};

export async function getJSON<T>(path: string): Promise<T> {
  const res = await fetch(`/dashboard/${path}`);
  if (!res.ok) throw new Error(`${res.status} ${path}`);
  return res.json();
}
