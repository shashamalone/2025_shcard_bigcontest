"""
대시보드 사전 계산: 가맹점별 차트 수치를 정적 JSON 으로 저장한다 (Next.js `web/` 가 읽음).

실행(저장소 루트): python scripts/build_dashboard_json.py [가맹점 수 제한]
산출: web/public/dashboard/stores.json, store/<id>.json, flow/<상권>.json

계산 로직은 복제하지 않는다. `streamlit/pages/1_📊사장님 대시보드.py` 의 create_* 를 그대로 불러
plotly figure 의 trace 에서 숫자만 꺼낸다. 기간은 전체 기간 고정.
"""
import importlib.util
import json
import math
import random
import re
import sys
import time
import traceback
import warnings
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "web" / "public" / "dashboard"
AREA_FIX = ROOT / "data_analysis" / "outputs" / "02_store_area_mapping.csv"  # 상권 결측 보정(좌표 KNN)
TRACE_KEYS = ("name", "x", "y", "r", "theta", "values", "labels")
KPI_COLS = {"sales": "매출금액 구간", "count": "매출건수 구간", "customers": "유니크 고객 수 구간", "ticket": "객단가 구간"}

G = {}  # 워커마다 한 번 채우는 전역 (df, 모듈, 상권을 보정한 가맹점)


def _init():
    warnings.filterwarnings("ignore")
    import logging
    logging.disable(logging.CRITICAL)
    sys.path.insert(0, str(ROOT / "agent"))
    import pandas as pd
    import data_store

    df = data_store.load("통합_제공데이터")
    df["기준년월"] = pd.to_datetime(df["기준년월"], format="ISO8601")  # load_data 와 같은 변환
    df["가맹점구분번호"] = df["가맹점구분번호"].astype(str)
    spec = importlib.util.spec_from_file_location("dash", next((ROOT / "streamlit" / "pages").glob("1_*대시보드.py")))
    dash = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(dash)
    area_fix = {}
    if AREA_FIX.exists():
        fix = pd.read_csv(AREA_FIX, dtype=str)
        area_fix = dict(zip(fix["가맹점구분번호"], fix["상권"]))
    no_area, rank = df["상권"].isna(), "동일 상권 내 매출 순위 비율"
    # 상권이 없는 곳의 순위 0 은 순위가 아니라 빈 값이다 (그대로 두면 '상위 0%' 로 읽힌다).
    # shortcut: 웹 산출물에만 적용, Streamlit 에도 쓰려면 load_data 로 옮기고 경쟁 포지션 문구의 결측 처리를 더한다
    df.loc[no_area & (df[rank] == 0), rank] = float("nan")
    df["상권"] = df["상권"].fillna(df["가맹점구분번호"].map(area_fix).where(lambda a: a != "미상"))
    estimated = set(df.loc[no_area & df["상권"].notna(), "가맹점구분번호"])
    G.update(pd=pd, df=df, dash=dash, estimated=estimated, data_store=data_store)


def _clean(v):
    """numpy·NaN·날짜를 JSON 값으로."""
    if hasattr(v, "tolist"):
        v = v.tolist()
    if isinstance(v, dict):
        return {str(k): _clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_clean(x) for x in v]
    if hasattr(v, "isoformat"):
        return v.isoformat()[:7]  # 기준년월은 YYYY-MM 이면 충분
    if isinstance(v, float):
        return None if math.isnan(v) or math.isinf(v) else round(v, 2)
    return v


def _traces(fig):
    if fig is None:
        return None
    return [{k: _clean(getattr(t, k)) for k in TRACE_KEYS if getattr(t, k, None) is not None} for t in fig.data]


def _num(row, col):
    v = G["pd"].to_numeric(row.get(col), errors="coerce")
    return None if G["pd"].isna(v) else round(float(v), 2)


def _text(s):
    """해석 문구에서 값이 없는 줄(nan, <NA>)을 뺀다."""
    kept = "\n".join(l for l in (s or "").splitlines() if not re.search(r"\bnan|<NA>|\bNone\b", l)).strip()
    return kept or None


def _insights(recent):
    """main() 의 '주요 인사이트' 규칙.
    shortcut: main() 안의 st.success/warning/info 조건을 옮겨 적음, 규칙을 바꾸면 양쪽을 함께 고친다(함수로 뽑으면 해소)."""
    ret, new, rank, deliv = (_num(recent, c) for c in
                             ("재방문 고객 비중", "신규 고객 비중", "동일 업종 내 매출 순위 비율", "배달매출금액 비율"))
    lt = lambda v, x: v is not None and v < x
    gt = lambda v, x: v is not None and v > x
    strengths, warns, sugg = [], [], []
    if gt(ret, 60): strengths.append(f"높은 재방문율: {ret:.1f}%")
    if gt(deliv, 30): strengths.append(f"안정적 배달 매출: {deliv:.1f}%")
    if rank is not None and rank <= 30: strengths.append(f"업종 내 상위권: {rank:.1f}%")
    if lt(ret, 40): warns.append(f"재방문율 낮음: {ret:.1f}%")
    if lt(new, 25): warns.append(f"신규 고객 유입 부족: {new:.1f}%")
    if gt(rank, 70): warns.append(f"업종 내 하위권: {rank:.1f}%")
    if lt(ret, 50):
        sugg.append({"title": "재방문 촉진 전략 필요", "reason": f"현재 재방문율 {ret:.1f}%로 업계 평균 대비 낮은 수준",
                     "action": "멤버십/쿠폰 프로그램 도입으로 고객 충성도 제고"})
    if lt(new, 30):
        sugg.append({"title": "신규 고객 유입 강화 필요", "reason": f"신규 고객 비율 {new:.1f}%로 성장 동력 부족",
                     "action": "SNS 광고 및 지역 제휴 마케팅 통해 신규 고객층 확대"})
    return {"strengths": strengths, "warnings": warns, "suggestions": sugg}


def build_store(sid):
    try:
        pd, df, dash = G["pd"], G["df"], G["dash"]
        rows = df[df["가맹점구분번호"] == sid].sort_values("기준년월")
        recent = rows.iloc[-1]
        text = lambda col, default: default if pd.isna(recent.get(col)) else str(recent.get(col))

        radar, summary_html, explanations = dash.create_business_strength_radar(df, sid)
        charts, _, comparison, detail_text = dash.create_sales_trend_comparison(df, sid)
        compete, _ = dash.create_competitive_position(df, sid)
        ctype, ctype_text = dash.create_customer_type_pie(df, sid)
        strength = _traces(radar)
        score = lambda i: round(sum(strength[i]["r"][:-1]) / (len(strength[i]["r"]) - 1), 1)  # 끝 값은 도형을 닫는 중복

        area = None if pd.isna(recent.get("상권")) else str(recent.get("상권"))
        opened = pd.to_datetime(str(_num(recent, "개설일") or "")[:8], format="%Y%m%d", errors="coerce")  # 20220225.0 꼴
        out = {
            "id": sid, "name": text("가맹점명", "알 수 없음"), "industry": text("업종", "일반"),
            "area": area, "areaEstimated": sid in G["estimated"],
            "opened": None if pd.isna(opened) else opened.strftime("%Y-%m-%d"),
            "period": [rows["기준년월"].min().strftime("%Y-%m"), rows["기준년월"].max().strftime("%Y-%m")],
            "kpi": {k: _num(recent, c) for k, c in KPI_COLS.items()},
            "summary": {"score": score(1), "avg": score(0),
                        "comment": (re.search(r"💡 (.*)", summary_html) or [None, ""])[1].strip()},
            "charts": {
                "strength": strength,
                "detail": [{"title": c[0], "traces": _traces(c[1])} for c in (charts or [])],
                "compete": _traces(compete),
                "age": _traces(dash.create_customer_segment_pie(df, sid)),
                "gender": _traces(dash.create_gender_comparison(df, sid)),
                "type": _traces(ctype),
                "retention": _traces(dash.create_retention_chart(df, sid)),
            },
            "texts": {"comparison": comparison, "strength": explanations, "detail": _text(detail_text), "type": _text(ctype_text)},
            "insights": _insights(recent),
        }
        (OUT / "store" / f"{sid}.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        return {"id": sid, "name": out["name"], "industry": out["industry"], "area": area}
    except Exception as e:  # 한 곳이 실패해도 나머지는 만든다. 실패 수는 끝에 보고
        tb = traceback.extract_tb(e.__traceback__)[-1]
        return {"error": f"{type(e).__name__}: {e} ({Path(tb.filename).name}:{tb.lineno})"[:200]}


def build_flow():
    """유동인구는 상권 단위로 한 번만 계산해 공유한다."""
    dash, flow = G["dash"], G["data_store"].load("유동인구")
    areas = sorted(flow["상권"].dropna().unique())
    for area in areas:
        codes = dash.get_store_district_code({"상권": area}, flow)
        f1, f2, f3 = dash.create_flow_analysis_dashboard(flow, codes, None)
        out = {"area": area, "dongs": sorted(flow.loc[flow["행정동코드"].isin(codes), "행정동"].unique().tolist()),
               "charts": {"time": _traces(f1), "age": _traces(f2), "gender": _traces(f3)},
               "insights": _clean(dash.analyze_flow_insights(flow, codes, None))}
        (OUT / "flow" / f"{area}.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return areas


if __name__ == "__main__":
    t0 = time.time()
    for d in ("store", "flow"):
        (OUT / d).mkdir(parents=True, exist_ok=True)
    _init()
    ids = G["df"]["가맹점구분번호"].drop_duplicates().tolist()
    assert all(re.fullmatch(r"[A-Za-z0-9]+", i) for i in ids), "파일 이름으로 못 쓰는 가맹점 번호가 있음"
    if len(sys.argv) > 1:
        ids = ids[:: max(1, len(ids) // int(sys.argv[1]))][: int(sys.argv[1])]
    areas = build_flow()
    print(f"flow {len(areas)}개 상권, {time.time()-t0:.0f}s", flush=True)

    stores, errors = [], []
    with Pool(6, initializer=_init) as pool:
        for n, r in enumerate(pool.imap_unordered(build_store, ids, chunksize=10), 1):
            (errors if "error" in r else stores).append(r)
            if n % 200 == 0:
                print(f"{n}/{len(ids)} {time.time()-t0:.0f}s", flush=True)
    stores.sort(key=lambda s: (s["name"], s["id"]))
    (OUT / "stores.json").write_text(json.dumps(stores, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # 자체 점검: 파일 수, 재파싱, 유동인구 연결
    assert len(stores) + len(errors) == len(ids)
    for s in random.sample(stores, min(3, len(stores))):
        d = json.loads((OUT / "store" / f"{s['id']}.json").read_text(encoding="utf-8"))
        assert d["charts"]["strength"] and len(d["charts"]["strength"][0]["r"]) == 7
        assert d["area"] is None or d["area"] in areas, "유동인구 파일이 없는 상권"
    size = sum(p.stat().st_size for p in OUT.rglob("*.json"))
    no_area = sum(1 for s in stores if not s["area"])
    print(f"완료: 가맹점 {len(stores)}곳, 실패 {len(errors)}곳, 상권 없음 {no_area}곳, {size/1e6:.1f}MB, {time.time()-t0:.0f}s")
    for kind in sorted({e["error"] for e in errors})[:5]:
        print("  실패 유형:", kind)
