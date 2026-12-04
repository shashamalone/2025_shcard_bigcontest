// Plotly 그림 정의. mockup/dashboard.html (v2) 의 그리기 코드를 옮김
import type { FlowData, StoreData, Trace } from './data';

// globals.css 토큰과 같은 값 (Plotly 는 CSS 변수를 읽지 못한다)
const C = { brand: '#257de0', deep: '#1757ac', light: '#84b9f3', avg: '#9aa3b0', s2: '#f47230', ink: '#1b2333', ink2: '#5b6474', grid: '#e7eaef', axis: '#c2c8d2',
            ramp: ['#b6d5f8', '#84b9f3', '#6aabf1', '#338ced', '#2370cd', '#1757ac', '#0e3d7e'] };
const FONT = '"Pretendard Variable", Pretendard, "Apple SD Gothic Neo", "Noto Sans KR", "Malgun Gothic", system-ui, sans-serif';

export type Fig = { data: object[]; layout: object };
export const ageLabel = (s = '') => s.replace('↓', ' 이하').replace('↑', ' 이상');

const base = (height: number, extra: object = {}) => ({
  height, margin: { l: 44, r: 16, t: 8, b: 36 }, font: { family: FONT, size: 12, color: C.ink2 },
  paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)', legend: { orientation: 'h', y: -0.22, x: 0 }, hoverlabel: { font: { family: FONT } },
  xaxis: { gridcolor: C.grid, linecolor: C.axis, zeroline: false }, yaxis: { gridcolor: C.grid, linecolor: C.axis, zeroline: false }, ...extra,
});

// 레이더: traces[0] 평균(점선), traces[1] 우리 가게(면)
function radar(traces: Trace[] | null | undefined, height: number): Fig | null {
  if (!traces || traces.length < 2) return null;
  const [avg, me] = traces;
  return {
    data: [
      { type: 'scatterpolar', r: avg.r, theta: avg.theta, name: avg.name, line: { color: C.avg, width: 2, dash: 'dot' }, hovertemplate: `%{theta}: %{r:.1f}<extra>${avg.name}</extra>` },
      { type: 'scatterpolar', r: me.r, theta: me.theta, name: '우리 가게', fill: 'toself', fillcolor: 'rgba(37,125,224,.14)', line: { color: C.brand, width: 2 }, marker: { size: 6 }, hovertemplate: '%{theta}: %{r:.1f}<extra>우리 가게</extra>' },
    ],
    layout: base(height, { margin: { l: 56, r: 56, t: 24, b: 44 }, polar: { bgcolor: 'rgba(0,0,0,0)',
      radialaxis: { gridcolor: C.grid, linecolor: C.grid, tickfont: { size: 10 }, rangemode: 'tozero' }, angularaxis: { gridcolor: C.grid, linecolor: C.axis, tickfont: { size: 12, color: C.ink } } } }),
  };
}

function retention(traces: Trace[] | null, height: number): Fig | null {
  if (!traces || traces.length < 2 || !traces[0].x?.length) return null;
  const [re, nw] = traces;
  const last = (t: Trace) => { const i = (t.y ?? []).findLastIndex(v => v != null); return { x: t.x?.[i], y: t.y?.[i] }; };
  const ends = [last(re), last(nw)];
  const line = (t: Trace, name: string, color: string) => ({ type: 'scatter', mode: 'lines', x: t.x, y: t.y, name, line: { color, width: 2 }, hovertemplate: `%{y:.1f}%<extra>${name}</extra>` });
  return {
    data: [
      line(re, '다시 오는 손님', C.brand), line(nw, '처음 오는 손님', C.s2),
      { type: 'scatter', mode: 'markers+text', x: ends.map(e => e.x), y: ends.map(e => e.y), text: ends.map(e => (e.y == null ? '' : `${e.y.toFixed(0)}%`)), textposition: 'top left', textfont: { color: C.ink, size: 12 },
        marker: { size: 9, color: [C.brand, C.s2], line: { color: '#fff', width: 2 } }, showlegend: false, hoverinfo: 'skip' },
    ],
    layout: base(height, { hovermode: 'x unified', xaxis: { gridcolor: 'rgba(0,0,0,0)', linecolor: C.axis, nticks: 6, type: 'category' }, yaxis: { gridcolor: C.grid, ticksuffix: '%', rangemode: 'tozero' } }),
  };
}

function flowFigs(flow: FlowData | null, mobile: boolean) {
  const t = flow?.charts.time?.[0];
  if (!flow || !t?.y) return null;
  const ys = t.y.map(v => v ?? 0);
  const cut = [...ys].sort((a, b) => b - a)[Math.floor(ys.length * 0.3)]; // 상위 30% 시간대를 진하게
  const hx = { gridcolor: 'rgba(0,0,0,0)', linecolor: C.axis, ticksuffix: '시', dtick: mobile ? 6 : 3 };
  const yaxis = { gridcolor: C.grid, tickformat: ',' };
  const time: Fig = {
    data: [{ type: 'bar', x: t.x, y: ys, marker: { color: ys.map(v => (v > cut ? C.deep : C.light)) }, hovertemplate: '%{x}시: %{y:,.0f}명<extra></extra>' }],
    layout: base(mobile ? 240 : 300, { bargap: 0.25, xaxis: hx, yaxis, showlegend: false }),
  };
  const age: Fig = {
    data: (flow.charts.age ?? []).map((s, i) => ({ type: 'scatter', mode: 'lines', stackgroup: 'one', x: s.x, y: s.y, name: ageLabel(s.name), line: { width: 0.5, color: '#fff' }, fillcolor: C.ramp[i % C.ramp.length], hovertemplate: `%{y:,.0f}명<extra>${ageLabel(s.name)}</extra>` })),
    layout: base(mobile ? 300 : 320, { hovermode: 'x unified', xaxis: hx, yaxis, legend: { orientation: 'h', y: -0.25, x: 0, traceorder: 'normal' } }),
  };
  const gender: Fig = {
    data: (flow.charts.gender ?? []).map((s, i) => ({ type: 'bar', x: s.x, y: s.y, name: s.name, marker: { color: [C.brand, C.s2][i % 2], line: { color: '#fff', width: 1 } }, hovertemplate: `%{y:,.0f}명<extra>${s.name}</extra>` })),
    layout: base(mobile ? 280 : 320, { barmode: 'stack', bargap: 0.25, hovermode: 'x unified', xaxis: hx, yaxis }),
  };
  return { time, age, gender };
}

export function buildCharts(d: StoreData, flow: FlowData | null, mobile: boolean) {
  return {
    strength: radar(d.charts.strength, mobile ? 300 : 360),
    detail: d.charts.detail.map(t => radar(t.traces, mobile ? 280 : 320)),
    retention: retention(d.charts.retention, mobile ? 280 : 360),
    flow: flowFigs(flow, mobile),
  };
}
