'use client';
import { useEffect, useRef } from 'react';
import type { Fig } from '../lib/charts';

// Plotly 얇은 래퍼. 번들이 커서(약 3.5MB) 화면이 뜬 뒤에 불러온다.
const plotly = () => import('plotly.js-dist-min').then(m => m.default ?? m);

export default function Chart({ fig, label }: { fig: Fig | null; label: string }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el || !fig) return;
    let alive = true;
    plotly().then(P => alive && P.react(el, fig.data, fig.layout, { responsive: true, displayModeBar: false }));
    return () => { alive = false; };
  }, [fig]);
  useEffect(() => {
    const el = ref.current;
    return () => { if (el) plotly().then(P => P.purge(el)); };
  }, []);
  if (!fig) return <p className="body-sm oe-muted">보여 줄 자료가 없어요.</p>;
  return <div ref={ref} className="jc-chart" role="img" aria-label={label} />;
}
