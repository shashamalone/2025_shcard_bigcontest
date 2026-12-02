#!/usr/bin/env python3
"""장사친구 에이전트 구조 — 편집가능 PPTX (banker arch-diagram 템플릿 기반).
실행: python3 output/architecture/build_agent_architecture.py  (python-pptx 필요)
"""
import os

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn

FONT = "맑은 고딕"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "agent_architecture.pptx")
TITLE = "장사친구 마케팅 에이전트 구조 (LangGraph)"

SHAPES = {"rrect": MSO_SHAPE.ROUNDED_RECTANGLE, "db": MSO_SHAPE.CAN, "cloud": MSO_SHAPE.CLOUD}

FE, AG, TEAM, DB, EXT = "E1F5FF", "F3E5F5", "EDE7F6", "E8F5E9", "FFE0B2"
OUTN = "FFF3E0"
# key: (label, sub, x, y, w, h, fill, shape) — inch, 16:9 = 13.333 x 7.5
NODES = {
    "APP": ("Streamlit app.py", "서비스 소개", 0.3, 3.3, 1.7, 0.8, FE, "rrect"),
    "DASH": ("1_사장님 대시보드", "plotly 시각화", 2.4, 1.2, 1.9, 0.8, FE, "rrect"),
    "MKT": ("2_마케팅 AI Agent", "classify_user_intent", 2.4, 3.3, 1.9, 0.8, FE, "rrect"),
    "SUP": ("top_supervisor", "Super Graph", 4.7, 3.3, 1.7, 0.8, AG, "rrect"),
    "MAT": ("Market Analysis Team", "segment→target→position", 6.8, 2.1, 2.1, 0.8, TEAM, "rrect"),
    "SPT": ("Strategy Planning Team", "stp_validation→strategy_4p", 6.8, 3.3, 2.1, 0.8, TEAM, "rrect"),
    "R1": ("종합 보고서", "comprehensive_report", 6.8, 4.5, 2.1, 0.6, OUTN, "rrect"),
    "R2": ("전술 카드", "tactical_card", 6.8, 5.25, 2.1, 0.6, OUTN, "rrect"),
    "R3": ("콘텐츠 가이드", "content_guide", 6.8, 6.0, 2.1, 0.6, OUTN, "rrect"),
    "DCSV": ("대시보드 CSV", "유동인구·임대료·통합", 4.7, 1.1, 1.8, 1.0, DB, "db"),
    "CSV": ("분석 CSV", "STP·PCA·KMeans·4P", 9.4, 2.4, 1.7, 1.0, DB, "db"),
    "SIT": ("situation_agent", "collect_situation_info", 9.4, 5.15, 1.8, 0.8, OUTN, "rrect"),
    "CON": ("content_agent", "content_agent_node", 9.4, 6.15, 1.8, 0.8, OUTN, "rrect"),
    "LLM": ("Gemini 2.5 Flash", "", 11.5, 3.6, 1.6, 0.9, EXT, "cloud"),
    "TAV": ("Tavily", "행사 검색", 11.5, 4.9, 1.6, 0.8, EXT, "cloud"),
    "OM": ("Open-Meteo", "날씨", 11.5, 5.8, 1.6, 0.8, EXT, "cloud"),
    "PEX": ("Pexels", "무드보드", 4.7, 5.6, 1.6, 0.8, EXT, "cloud"),
}
EDGES = [
    ("APP", "DASH"), ("APP", "MKT"), ("DASH", "DCSV"), ("MKT", "SUP"), ("MKT", "PEX"),
    ("SUP", "MAT"), ("SUP", "SPT"), ("SUP", "R1"), ("SUP", "R2"), ("SUP", "R3"),
    ("MAT", "CSV"), ("SPT", "CSV"), ("SPT", "LLM"), ("R1", "LLM"),
    ("R2", "SIT"), ("R3", "CON"), ("SIT", "TAV"), ("SIT", "OM"), ("CON", "LLM"),
]


def set_run(r, text, size, bold=False, color="222222"):
    r.text = text
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = RGBColor.from_string(color)
    r.font.name = FONT
    rPr = r._r.get_or_add_rPr()
    for tag in ("a:latin", "a:ea", "a:cs"):  # ea 누락 시 한글 tofu
        el = rPr.find(qn(tag))
        if el is None:
            el = rPr.makeelement(qn(tag), {})
            rPr.append(el)
        el.set("typeface", FONT)


prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
slide = prs.slides.add_slide(prs.slide_layouts[6])

tb = slide.shapes.add_textbox(Inches(0.4), Inches(0.25), Inches(12.5), Inches(0.6))
p = tb.text_frame.paragraphs[0]
p.alignment = PP_ALIGN.CENTER
set_run(p.add_run(), TITLE, 24, True, "1A1A1A")

rects = {}
for key, (label, sub, x, y, w, h, fill, shp) in NODES.items():
    sp = slide.shapes.add_shape(SHAPES[shp], Inches(x), Inches(y), Inches(w), Inches(h))
    sp.fill.solid()
    sp.fill.fore_color.rgb = RGBColor.from_string(fill)
    sp.line.color.rgb = RGBColor.from_string("9E9E9E")
    sp.line.width = Pt(1)
    tf = sp.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    pp = tf.paragraphs[0]
    pp.alignment = PP_ALIGN.CENTER
    set_run(pp.add_run(), label, 11, True, "1A1A1A")
    if sub:
        p2 = tf.add_paragraph()
        p2.alignment = PP_ALIGN.CENTER
        set_run(p2.add_run(), sub, 8, False, "555555")
    rects[key] = (x, y, w, h)

for a, b in EDGES:  # parent.right-center -> child.left-center
    ax, ay, aw, ah = rects[a]
    bx, by, bw, bh = rects[b]
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(ax + aw), Inches(ay + ah / 2), Inches(bx), Inches(by + bh / 2))
    c.line.color.rgb = RGBColor.from_string("5A5A5A")
    c.line.width = Pt(1.25)
    ln = c._element.spPr.get_or_add_ln()
    ln.append(ln.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"}))

note = slide.shapes.add_textbox(Inches(0.3), Inches(6.85), Inches(6.2), Inches(0.5))
set_run(note.text_frame.paragraphs[0].add_run(),
        "Supervisor 루프: Market Team → Strategy Team → task_type별 보고서 1개 (모든 팀은 supervisor로 복귀)", 9, False, "555555")

prs.save(OUT)
print("saved", OUT)
