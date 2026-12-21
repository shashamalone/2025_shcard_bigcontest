"""
대시보드 사전 계산: 가맹점별 차트 수치를 정적 JSON 으로 저장한다 (Next.js `web/` 가 읽음).

실행(저장소 루트): python scripts/build_dashboard_json.py [가맹점 수 제한]
산출: web/public/dashboard/stores.json, store/<id>.json, flow/<상권>.json

계산은 모두 `agent/store_metrics.py` 가 한다(Streamlit, Plotly 와 무관). 여기서는 그 결과를 JSON 으로 옮기기만 한다.
기간은 전체 기간 고정.
"""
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
    import store_metrics as sm

    df = data_store.load("통합_제공데이터")
    df["기준년월"] = pd.to_datetime(df["기준년월"], format="ISO8601")  # load_data 와 같은 변환
    df["가맹점구분번호"] = df["가맹점구분번호"].astype(str)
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
    # 전체 평균, 등급 경계, 순위는 전체 가맹점 분포에서 한 번만 구한다 (화면은 이 값을 그대로 쓴다)
    ref = sm.reference(df)
    G.update(pd=pd, df=df, sm=sm, estimated=estimated, data_store=data_store, ref=ref,
             cuts=[round(c, 1) for c in ref["cuts"]], totals=sm.overall_scores(df).to_numpy())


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


def _traces(series):
    """계산 모듈의 시리즈 목록에서 화면이 쓰는 키만 JSON 값으로."""
    if series is None:
        return None
    return [{k: _clean(s[k]) for k in TRACE_KEYS if s.get(k) is not None} for s in series]


def _text(s):
    """해석 문구에서 값이 없는 줄(nan, <NA>)을 뺀다."""
    kept = "\n".join(l for l in (s or "").splitlines() if not re.search(r"\bnan|<NA>|\bNone\b", l)).strip()
    return kept or None


def build_store(sid):
    try:
        pd, df, sm = G["pd"], G["df"], G["sm"]
        rows = df[df["가맹점구분번호"] == sid].sort_values("기준년월")
        recent = rows.iloc[-1]
        text = lambda col, default: default if pd.isna(recent.get(col)) else str(recent.get(col))

        radar, detail, ctype = sm.strength(df, sid, G["ref"]), sm.detail(df, sid), sm.customer_type(df, sid)
        strength = _traces(radar["series"])
        score = lambda i: round(sum(strength[i]["r"][:-1]) / (len(strength[i]["r"]) - 1), 1)  # 끝 값은 도형을 닫는 중복

        area = None if pd.isna(recent.get("상권")) else str(recent.get("상권"))
        opened = pd.to_datetime(str(sm.num(recent, "개설일") or "")[:8], format="%Y%m%d", errors="coerce")  # 20220225.0 꼴
        out = {
            "id": sid, "name": text("가맹점명", "알 수 없음"), "industry": text("업종", "일반"),
            "area": area, "areaEstimated": sid in G["estimated"],
            "opened": None if pd.isna(opened) else opened.strftime("%Y-%m-%d"),
            "period": [rows["기준년월"].min().strftime("%Y-%m"), rows["기준년월"].max().strftime("%Y-%m")],
            "kpi": {k: sm.num(recent, c) for k, c in KPI_COLS.items()},
            "summary": {"score": score(1), "avg": score(0), "cuts": G["cuts"],  # cuts: [우수 하한, 양호 하한]
                        "topPct": max(1, math.ceil(float((G["totals"] > score(1)).mean()) * 100)),  # 나보다 점수가 높은 가게의 비율
                        "comment": radar["comment"]},
            "charts": {
                "strength": strength,
                "detail": [{"title": title, "traces": _traces(series)} for title, _, series in detail["charts"]],
                "compete": _traces(sm.compete(df, sid)["series"]),
                "age": _traces(sm.customer_age(df, sid)),
                "gender": _traces(sm.customer_gender(df, sid)),
                "type": _traces(ctype["series"]),
                "retention": _traces(sm.retention(df, sid)),
            },
            "texts": {"comparison": detail["comparison_label"], "strength": radar["explanations"],
                      "detail": _text(detail["interpretation"]), "type": _text(ctype["insight_text"])},
            "insights": sm.insights(recent),
        }
        (OUT / "store" / f"{sid}.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        return {"id": sid, "name": out["name"], "industry": out["industry"], "area": area}
    except Exception as e:  # 한 곳이 실패해도 나머지는 만든다. 실패 수는 끝에 보고
        tb = traceback.extract_tb(e.__traceback__)[-1]
        return {"error": f"{type(e).__name__}: {e} ({Path(tb.filename).name}:{tb.lineno})"[:200]}


def build_flow():
    """유동인구는 상권 단위로 한 번만 계산해 공유한다."""
    sm, flow = G["sm"], G["data_store"].load("유동인구")
    areas = sorted(flow["상권"].dropna().unique())
    for area in areas:
        codes = sm.district_codes({"상권": area}, flow)
        f = sm.flow(flow, codes) or {}
        out = {"area": area, "dongs": sorted(flow.loc[flow["행정동코드"].isin(codes), "행정동"].unique().tolist()),
               "charts": {k: _traces(f.get(k)) for k in ("time", "age", "gender")},
               "insights": _clean(sm.flow_insights(flow, codes))}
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
        assert max(d["charts"]["strength"][1]["r"]) <= 100, "강점 점수가 100점을 넘음"
        hi, lo = d["summary"]["cuts"]
        assert hi > lo and 1 <= d["summary"]["topPct"] <= 100
        assert d["area"] is None or d["area"] in areas, "유동인구 파일이 없는 상권"
    size = sum(p.stat().st_size for p in OUT.rglob("*.json"))
    no_area = sum(1 for s in stores if not s["area"])
    print(f"완료: 가맹점 {len(stores)}곳, 실패 {len(errors)}곳, 상권 없음 {no_area}곳, {size/1e6:.1f}MB, {time.time()-t0:.0f}s")
    for kind in sorted({e["error"] for e in errors})[:5]:
        print("  실패 유형:", kind)
