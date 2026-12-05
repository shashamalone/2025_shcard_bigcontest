// Plotly 그림 정의. 차트 규칙은 doc/design/README.md 의 "차트" 절을 따른다:
// 내 가게 = 블루 실선과 채운 점, 비교 = 그레이 점선과 빈 점, 주목 = 포인트 점 하나. 면 채우기와 세로 격자는 쓰지 않는다.
import type { FlowData, StoreData, Trace } from './data';

// public/design/tokens.css 와 같은 값 (Plotly 는 CSS 변수를 읽지 못한다)
const C = { mine: '#3182f6', second: '#5f6b78', compare: '#8b95a1', point: '#ff5252', ink: '#191f28', muted: '#5f6b78', grid: '#f2f4f6', rule: '#e5e8eb', canvas: '#ffffff' };
const FONT = '"Toss Product Sans", "Pretendard Variable", Pretendard, -apple-system, BlinkMacSystemFont, system-ui, "Apple SD Gothic Neo", "Noto Sans KR", sans-serif';

export type Fig = { data: object[]; layout: object };
export const ageLabel = (s = '') => s.replace('↓', ' 이하').replace('↑', ' 이상');

const base = (height: number, extra: object = {}) => ({
  height, margin: { l: 44, r: 16, t: 8, b: 28 }, font: { family: FONT, size: 12, color: C.muted }, showlegend: false,
  paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)', hoverlabel: { font: { family: FONT } },
  xaxis: { showgrid: false, linecolor: C.rule, zeroline: false }, yaxis: { gridcolor: C.grid, zeroline: false, nticks: 4 }, ...extra,
});

// 레이더: traces[0] 평균(점선, 빈 점), traces[1] 우리 가게(실선, 채운 점)
function radar(traces: Trace[] | null | undefined, height: number): Fig | null {
  if (!traces || traces.length < 2) return null;
  const [avg, me] = traces;
  return {
    data: [
      { type: 'scatterpolar', mode: 'lines+markers', r: avg.r, theta: avg.theta, name: avg.name, line: { color: C.compare, width: 1.5, dash: 'dash' },
        marker: { size: 6, color: C.canvas, line: { color: C.compare, width: 1.5 } }, hovertemplate: `%{theta}: %{r:.1f}<extra>${avg.name}</extra>` },
      { type: 'scatterpolar', mode: 'lines+markers', r: me.r, theta: me.theta, name: '내 가게', line: { color: C.mine, width: 2 }, marker: { size: 6, color: C.mine }, hovertemplate: '%{theta}: %{r:.1f}<extra>내 가게</extra>' },
    ],
    layout: base(height, { margin: { l: 56, r: 56, t: 24, b: 24 }, polar: { bgcolor: 'rgba(0,0,0,0)',
      radialaxis: { gridcolor: C.rule, linecolor: C.rule, tickfont: { size: 11 }, rangemode: 'tozero', nticks: 4 }, angularaxis: { gridcolor: C.rule, linecolor: C.rule, tickfont: { size: 12, color: C.ink } } } }),
  };
}

// 다시 온 손님(내 가게 색) 과 처음 온 손님(두 번째 시리즈). 선 끝에 값과 이름을 직접 단다.
function retention(traces: Trace[] | null, height: number, mobile: boolean): Fig | null {
  if (!traces || traces.length < 2 || !traces[0].x?.length) return null;
  const [re, nw] = traces;
  const last = (t: Trace) => { const i = (t.y ?? []).findLastIndex(v => v != null); return { x: t.x?.[i], y: t.y?.[i] }; };
  const ends = [last(re), last(nw)], names = ['다시 온 손님', '처음 온 손님'];
  const line = (t: Trace, name: string, color: string, width: number) => ({ type: 'scatter', mode: 'lines', x: t.x, y: t.y, name, line: { color, width }, hovertemplate: `%{y:.1f}%<extra>${name}</extra>` });
  return {
    data: [
      line(nw, names[1], C.second, 1.5), line(re, names[0], C.mine, 2),
      { type: 'scatter', mode: 'markers+text', x: ends.map(e => e.x), y: ends.map(e => e.y), text: ends.map((e, i) => (e.y == null ? '' : `<b>${e.y.toFixed(0)}%</b> ${mobile ? '' : names[i]}`)), textposition: 'middle right',
        textfont: { color: C.ink, size: 12 }, cliponaxis: false, marker: { size: [12, 7], color: [C.point, C.second], line: { color: C.canvas, width: [3, 0] } }, hoverinfo: 'skip' },
    ],
    layout: base(height, { margin: { l: 44, r: mobile ? 48 : 112, t: 8, b: 28 }, hovermode: 'x unified', xaxis: { showgrid: false, linecolor: C.rule, nticks: 6, type: 'category' }, yaxis: { gridcolor: C.grid, ticksuffix: '%', rangemode: 'tozero', nticks: 4 } }),
  };
}

// 동네 유동인구: 내 가게가 아니라서 회색 막대, 가장 붐비는 시간 하나만 포인트
function flowTime(flow: FlowData | null, mobile: boolean): Fig | null {
  const t = flow?.charts.time?.[0];
  if (!t?.y) return null;
  const ys = t.y.map(v => v ?? 0), max = Math.max(...ys);
  return {
    data: [{ type: 'bar', x: t.x, y: ys, marker: { color: ys.map(v => (v === max ? C.point : C.compare)) }, hovertemplate: '%{x}시: %{y:,.0f}명<extra></extra>' }],
    layout: base(220, { bargap: 0.35, xaxis: { showgrid: false, linecolor: C.rule, ticksuffix: '시', dtick: mobile ? 6 : 3 }, yaxis: { gridcolor: C.grid, tickformat: ',', nticks: 4 } }),
  };
}

export function buildCharts(d: StoreData, flow: FlowData | null, mobile: boolean) {
  return {
    strength: radar(d.charts.strength, mobile ? 280 : 300),
    detail: d.charts.detail.map(t => radar(t.traces, mobile ? 280 : 300)),
    retention: retention(d.charts.retention, 220, mobile),
    flowTime: flowTime(flow, mobile),
  };
}
