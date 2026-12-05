"""Stage 1~2 전처리: 원천 3종(+유동인구·임대료) → 정제된 가맹점/월별 패널/상권 외부지표.

실행:  python data_analysis/preprocess.py
산출물: data_analysis/outputs/ (README.md의 '산출물 목록' 참고)
"""
import re
import sys
from datetime import datetime

from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402

REPORT: list[str] = []


def log(msg: str = "") -> None:
    print(msg)
    REPORT.append(msg)


def md_table(df: pd.DataFrame) -> str:
    """tabulate 없이 DataFrame → 마크다운 표."""
    df = df.reset_index()
    rows = [list(map(str, df.columns)), ["---"] * df.shape[1]] + df.astype(str).values.tolist()
    return "\n".join("| " + " | ".join(r) + " |" for r in rows)


def save(df: pd.DataFrame, name: str) -> None:
    path = C.OUT_DIR / name
    df.to_csv(path, index=False, encoding="utf-8-sig")
    log(f"- 저장: `{name}`  ({len(df):,}행 × {df.shape[1]}열)")


def to_date(s: pd.Series) -> pd.Series:
    """20220225.0 형태(float) → datetime."""
    return pd.to_datetime(s.astype("Int64").astype("string"), format="%Y%m%d", errors="coerce")


# =============================================================== Stage 1-1. 로드·기본 정제
def load_merged() -> pd.DataFrame:
    df = pd.read_csv(C.SRC_MERGED, dtype={"가맹점구분번호": str}, low_memory=False)
    log(f"원천 병합본: {df.shape[0]:,}행 × {df.shape[1]}열, 가맹점 {df['가맹점구분번호'].nunique():,}개")

    df = df.drop(columns=[c for c in C.DROP_COLS if c in df.columns])
    n_sv = int((df.select_dtypes("number") == C.SV).sum().sum())
    df = df.replace(C.SV, np.nan)
    log(f"특수값(-999999.9) → NaN 변환: {n_sv:,}건 (병합본에서는 이미 NaN 처리되어 있음)")

    df["기준년월"] = pd.to_datetime(df["기준년월"])
    df["개설일"], df["폐업일"] = to_date(df["개설일"]), to_date(df["폐업일"])
    for c in C.BIN_COLS:
        df[c] = df[c].astype("Int64")

    dup = df.duplicated(C.KEY).sum()
    assert dup == 0, f"(가맹점, 기준년월) 중복 {dup}건"
    assert df["기준년월"].between(C.OBS_START, C.OBS_END).all()
    return df


# =============================================================== Stage 1-2. 가맹점 마스터
ROAD_RE = re.compile(r"성동구\s+(\S+)")


def road_name(addr: str) -> str | float:
    """'서울특별시 성동구 왕십리로4가길 9' → '왕십리로', '서울 성동구 마장동' → '마장동'."""
    if not isinstance(addr, str) or not (m := ROAD_RE.search(addr)):
        return np.nan
    return re.sub(r"\d+[가-힣]?길$", "", m.group(1)) or np.nan


def build_store_master(df: pd.DataFrame) -> pd.DataFrame:
    g = df.sort_values(C.KEY).groupby("가맹점구분번호")

    # 가맹점 속성은 월별로 동일해야 함 → 불일치 점검
    conflicts = (g[["가맹점명", "업종", "상권", "개설일", "폐업일"]].nunique() > 1).sum()
    log(f"월별 가맹점 속성 불일치 점포 수: {conflicts.to_dict()}")

    m = g[C.STORE_META_COLS].first()
    m = m.join(g["기준년월"].agg(첫관측월="min", 마지막관측월="max", 관측개월수="size"))
    m = m.rename(columns={"상권": "상권_원본"}).reset_index()

    m["업종_대분류"] = m["업종"].map(C.INDUSTRY_TO_GROUP)
    unmapped = m.loc[m["업종"].notna() & m["업종_대분류"].isna(), "업종"].unique()
    assert len(unmapped) == 0, f"대분류 미매핑 업종: {unmapped}"

    m["브랜드여부"] = m["브랜드구분코드"].notna().astype(int)
    m["주소_도로명"] = m["가맹점주소"].map(road_name)

    end = pd.Timestamp(C.OBS_END) + pd.offsets.MonthEnd(0)
    m["폐업여부"] = m["폐업일"].notna().astype(int)
    m["폐업구분"] = np.select(
        [m["폐업일"].isna(), m["폐업일"] <= end], ["영업중", "관측기간내폐업"], "관측기간후폐업")
    m["관측기간내개업"] = (m["개설일"] >= C.OBS_START).astype(int)

    # DS1 정보가 통째로 빠진 점포: ID가 '0080644746', '5078575E67'처럼 숫자/지수표기로 읽히는 형태
    # → 원천 DS1을 문자열이 아닌 숫자로 읽어 병합 키가 깨진 것으로 추정 (원천 재병합 필요)
    m["마스터결측"] = m["업종"].isna().astype(int)
    lost = m.loc[m["마스터결측"] == 1, "가맹점구분번호"]
    numeric_like = lost.str.fullmatch(r"\d+(E\d+)?").mean() if len(lost) else 0
    log(f"마스터(DS1) 정보 결측 점포: {len(lost)}개 — ID가 숫자/지수표기 형태인 비율 {numeric_like:.0%} "
        "(DS1을 dtype=str로 다시 읽어 재병합하면 복구 가능)")
    return m


# =============================================================== Stage 2-1. 상권 결측 보정
def knn_haversine(query: np.ndarray, ref: np.ndarray, k: int):
    """위경도(도) 기준 최근접 k개 → (거리 m, 인덱스). 점포 수천 개 규모라 전수 계산."""
    q, r = np.radians(query), np.radians(ref)
    dlat = q[:, None, 0] - r[None, :, 0]
    dlon = q[:, None, 1] - r[None, :, 1]
    a = np.sin(dlat / 2) ** 2 + np.cos(q[:, None, 0]) * np.cos(r[None, :, 0]) * np.sin(dlon / 2) ** 2
    dist = 2 * C.EARTH_RADIUS_M * np.arcsin(np.sqrt(np.clip(a, 0, 1)))
    idx = np.argsort(dist, axis=1)[:, :k]
    return np.take_along_axis(dist, idx, axis=1), idx


def knn_vote(dist: np.ndarray, idx: np.ndarray, labels: np.ndarray):
    """거리(m) 역가중 다수결 → (상권, 득표율)."""
    w = 1.0 / (dist + 10.0)          # 10m 평활: 동일 건물(거리 0) 과대가중 방지
    out_label, out_share = [], []
    for wi, ii in zip(w, idx):
        score = pd.Series(wi).groupby(labels[ii]).sum()
        out_label.append(score.idxmax())
        out_share.append(score.max() / score.sum())
    return np.array(out_label, dtype=object), np.array(out_share)


def assign_area(m: pd.DataFrame) -> pd.DataFrame:
    has_xy = m[["위도", "경도"]].notna().all(axis=1)
    ref = m[has_xy & m["상권_원본"].notna()].reset_index(drop=True)
    ref_xy = ref[["위도", "경도"]].values
    ref_labels = ref["상권_원본"].values

    # --- 방법 검증: 원본 상권이 있는 점포를 leave-one-out으로 예측해 정확도 측정
    d, i = knn_haversine(ref_xy, ref_xy, k=C.KNN_K + 1)
    d = np.where(i == np.arange(len(ref))[:, None], np.inf, d)   # 자기 자신 제외 (동일 좌표 점포 존재)
    order = np.argsort(d, axis=1)[:, :C.KNN_K]
    d_loo = np.take_along_axis(d, order, axis=1)
    i_loo = np.take_along_axis(i, order, axis=1)
    pred, _ = knn_vote(d_loo, i_loo, ref_labels)
    loo_acc = (pred == ref_labels).mean()
    log(f"상권 KNN 보정 검증(LOO, k={C.KNN_K}): 원본 상권 보유 {len(ref):,}개 중 정확도 {loo_acc:.1%}")

    m = m.copy()
    m["상권"] = m["상권_원본"]
    m["상권_보정방법"] = np.where(m["상권_원본"].notna(), "원본", None)
    m["상권_최근접거리m"] = np.nan
    m["상권_득표율"] = np.nan

    # --- (1) 좌표 KNN
    tgt = m["상권"].isna() & has_xy
    d, i = knn_haversine(m.loc[tgt, ["위도", "경도"]].values, ref_xy, k=C.KNN_K)
    lab, share = knn_vote(d, i, ref_labels)
    m.loc[tgt, "상권"] = lab
    m.loc[tgt, "상권_보정방법"] = "좌표KNN"
    m.loc[tgt, "상권_최근접거리m"] = d[:, 0]
    m.loc[tgt, "상권_득표율"] = share

    # --- (2) 좌표가 없으면 도로명 기준 최빈 상권 (원본 상권 점포 3개 이상인 도로만)
    road_ref = m[m["상권_원본"].notna() & m["주소_도로명"].notna()]
    road_cnt = road_ref.groupby("주소_도로명")["상권_원본"].agg(["size", lambda s: s.value_counts().idxmax()])
    road_map = road_cnt.loc[road_cnt["size"] >= 3].iloc[:, 1]
    tgt = m["상권"].isna() & m["주소_도로명"].map(road_map).notna()
    m.loc[tgt, "상권"] = m.loc[tgt, "주소_도로명"].map(road_map)
    m.loc[tgt, "상권_보정방법"] = "도로명최빈"

    m["상권_보정방법"] = m["상권_보정방법"].fillna("미상")
    m["상권"] = m["상권"].fillna("미상")

    log("상권 보정 결과:")
    log(md_table(m["상권_보정방법"].value_counts().to_frame("점포수")))
    knn = m.loc[m["상권_보정방법"] == "좌표KNN"]
    log(f"좌표KNN 보정 점포의 최근접 기준점포 거리(m): 중앙값 {knn['상권_최근접거리m'].median():.0f}, "
        f"90% {knn['상권_최근접거리m'].quantile(.9):.0f}, 최대 {knn['상권_최근접거리m'].max():.0f} / "
        f"득표율<0.6(경계 점포) {(knn['상권_득표율'] < 0.6).sum()}개")
    log("보정 후 상권별 점포 수:")
    pv = m.pivot_table(index="상권", columns="상권_보정방법", values="가맹점구분번호",
                       aggfunc="count", fill_value=0, margins=True, margins_name="합계")
    order = pv.drop(index="합계")["합계"].sort_values(ascending=False).index.tolist() + ["합계"]
    log(md_table(pv.loc[order]))
    return m


# =============================================================== Stage 1-3. 월별 패널 정제
def clean_panel(df: pd.DataFrame, master: pd.DataFrame) -> pd.DataFrame:
    p = df.drop(columns=[c for c in C.STORE_META_COLS if c in df.columns] + ["가맹점지역"], errors="ignore")
    p = p.merge(master[["가맹점구분번호", "상권", "업종", "업종_대분류", "개설일", "폐업일"]],
                on="가맹점구분번호", how="left", validate="many_to_one")

    # 운영개월: 구간(상대 순위) 대신 개설일 기준 실제 개월 수
    p["운영개월"] = ((p["기준년월"].dt.year - p["개설일"].dt.year) * 12
                     + (p["기준년월"].dt.month - p["개설일"].dt.month))
    neg = (p["운영개월"] < 0).sum()
    log(f"운영개월 음수(개설일 이전 관측) 행: {neg}")

    # 배달: SV(배달매출 미존재) → 0 + 배달여부 플래그
    p["배달여부"] = (p["배달매출금액 비율"].fillna(0) > 0).astype(int)
    p["배달매출금액 비율"] = p["배달매출금액 비율"].fillna(0.0)

    # 음수 매출 비율(취소가 매출을 초과한 달로 추정, 3건) → 0으로 절단
    neg_sales = (p[C.SALES_RATIO_COLS] < 0).any(axis=1)
    log(f"음수 매출 비율 → 0 절단: {neg_sales.sum()}행 (모두 매출금액 구간 6 = 하위 10%)")
    p[C.SALES_RATIO_COLS] = p[C.SALES_RATIO_COLS].clip(lower=0)

    # 무매출월: 업종 평균 대비 매출금액 비율 0 → 해당 월 카드매출 없음 (휴업/폐업 전조 신호)
    p["무매출월"] = (p["동일 업종 매출금액 비율"] == 0).astype(int)

    # 고객정보 결측 플래그 (값은 NaN 유지 — 모델 단계에서 대체 방식 결정)
    p["고객정보결측"] = p[C.GENDER_AGE_COLS].isna().all(axis=1).astype(int)
    p["이용유형결측"] = p[C.USE_TYPE_COLS].isna().all(axis=1).astype(int)

    # 동일 상권 내 해지 가맹점 비중: SV(상권 미존재) → 보정 상권·월 평균으로 대체
    col = "동일 상권 내 해지 가맹점 비중"
    p[f"{col}_대체"] = p[col].isna().astype(int)
    area_month = p[p[f"{col}_대체"] == 0].groupby(["상권", "기준년월"])[col].mean()
    fill = pd.Series(list(zip(p["상권"], p["기준년월"]))).map(area_month).values
    p[col] = p[col].fillna(pd.Series(fill, index=p.index))
    log(f"'{col}' 상권·월 평균 대체: {p[f'{col}_대체'].sum():,}행 / 대체 후 잔여 결측 {p[col].isna().sum():,}행")

    # 범위 점검
    checks = {
        "순위비율 0~100 밖": (~p[C.RANK_COLS].stack().between(0, 100)).sum(),
        "고객비중 0~100 밖": (~p[C.CUSTOMER_COLS].stack().between(0, 100)).sum(),
        "성·연령 비중 합 |합-100|>0.5": ((p[C.GENDER_AGE_COLS].sum(axis=1, min_count=1) - 100).abs() > .5).sum(),
        "거주+직장+유동 합 |합-100|>0.5": ((p[C.USE_TYPE_COLS].sum(axis=1, min_count=1) - 100).abs() > .5).sum(),
        "매출 비율 음수": (p[C.SALES_RATIO_COLS] < 0).sum().sum(),
        "폐업일 이후 관측": (p["기준년월"] > p["폐업일"]).sum(),
    }
    log("값 범위 점검(위반 건수): " + ", ".join(f"{k} {v}" for k, v in checks.items()))
    log(f"무매출월 {p['무매출월'].sum():,}행({p['무매출월'].mean():.1%}), 배달 매출 있는 월 {p['배달여부'].mean():.1%}, "
        f"고객정보 결측 {p['고객정보결측'].mean():.1%}, 이용유형 결측 {p['이용유형결측'].mean():.1%}, "
        f"취소율 구간 결측 {p['취소율 구간'].isna().mean():.1%}")

    p = p.drop(columns=["개설일", "폐업일"])
    front = C.KEY + ["상권", "업종", "업종_대분류", "운영개월"]
    p = p[front + [c for c in p.columns if c not in front]].sort_values(C.KEY)
    p["기준년월"] = p["기준년월"].dt.strftime("%Y-%m")
    return p


# =============================================================== Stage 2-2. 유동인구 (상권 정적 지표)
def build_floating_pop() -> tuple[pd.DataFrame, pd.DataFrame]:
    f = pd.read_csv(C.SRC_FLOW, low_memory=False)
    f = f[f["상권"].notna()].copy()
    days = f["기준일ID"].astype(int).astype(str)
    f["일자"] = pd.to_datetime(days, format="%Y%m%d")
    log(f"유동인구: 상권 매핑 행 {len(f):,} (기간 {f['일자'].min():%Y-%m-%d}~{f['일자'].max():%Y-%m-%d}, "
        f"행정동 {f['행정동'].nunique()}개 → 상권 {f['상권'].nunique()}개) — 카드 데이터(2023~2024)와 "
        "기간이 달라 시계열 결합하지 않고 상권의 구조적(정적) 특성으로만 사용")

    f["요일구분"] = np.where((f["일자"].dt.dayofweek >= 5) | days.isin(C.FLOW_HOLIDAYS), "주말·공휴일", "평일")

    # 성·연령 그룹 (15세 이상, 카드 고객 구간과 동일 체계)
    grp_cols = []
    for sex_src, sex in [("남자", "남성"), ("여자", "여성")]:
        for age, bands in C.FLOW_AGE_BINS.items():
            name = f"{sex} {age}"
            f[name] = f[[f"{sex_src}{b}생활인구수" for b in bands]].sum(axis=1)
            grp_cols.append(name)
    f["15세이상생활인구"] = f[grp_cols].sum(axis=1)

    # 상권 × 일자 × 시간: 행정동 합산 (상권 = 1~2개 행정동)
    h = f.groupby(["상권", "일자", "요일구분", "시간대구분"])[["총생활인구수", "15세이상생활인구"] + grp_cols].sum()
    h = h.reset_index()

    # (a) 시간대별 프로필 (long) — 대시보드/LLM 근거용
    hourly = (h.groupby(["상권", "요일구분", "시간대구분"])["총생활인구수"].mean()
              .round(1).rename("평균생활인구").reset_index())

    # (b) 상권 1행 요약 (wide)
    a = pd.DataFrame(index=sorted(h["상권"].unique()))
    a.index.name = "상권"
    a["유동_행정동수"] = f.groupby("상권")["행정동"].nunique()
    a["유동_행정동"] = f.groupby("상권")["행정동"].agg(lambda s: ",".join(sorted(s.unique())))
    a["유동_시간평균생활인구"] = h.groupby("상권")["총생활인구수"].mean()
    a["유동_동당시간평균생활인구"] = a["유동_시간평균생활인구"] / a["유동_행정동수"]
    wk = h.groupby(["상권", "요일구분"])["총생활인구수"].mean().unstack()
    a["유동_주말평일비"] = wk["주말·공휴일"] / wk["평일"]

    band_of_hour = {hr: b for b, rng in C.FLOW_TIME_BANDS.items() for hr in rng}
    h["시간대"] = h["시간대구분"].map(band_of_hour)
    band = h.groupby(["상권", "시간대"])["총생활인구수"].mean().unstack()[list(C.FLOW_TIME_BANDS)]
    band_idx = band.div(a["유동_시간평균생활인구"], axis=0)      # 1 = 하루 평균과 동일
    a[[f"유동_{b}_지수" for b in band_idx.columns]] = band_idx.values
    a["유동_피크시간대"] = band_idx.idxmax(axis=1)
    peak_hr = h.groupby(["상권", "시간대구분"])["총생활인구수"].mean().unstack()
    a["유동_피크시각"] = peak_hr.idxmax(axis=1)
    a["유동_피크저점비"] = peak_hr.max(axis=1) / peak_hr.min(axis=1)

    mix = h.groupby("상권")[grp_cols].sum()
    mix = mix.div(mix.sum(axis=1), axis=0) * 100
    a[[f"유동_{c} 비중" for c in grp_cols]] = mix.values
    for age in C.FLOW_AGE_BINS:
        a[f"유동_{age} 비중"] = mix[[f"남성 {age}", f"여성 {age}"]].sum(axis=1).values
    a["유동_여성 비중"] = mix[[c for c in grp_cols if c.startswith("여성")]].sum(axis=1).values

    a = a.reset_index()
    num = a.select_dtypes("number").columns
    a[num] = a[num].round(4)
    return a, hourly


# =============================================================== Stage 2-3. 임대료
def build_rent() -> pd.DataFrame:
    r = pd.read_csv(C.SRC_RENT).drop(columns=["Unnamed: 0"], errors="ignore")
    r["임대료_지수"] = (r["임대료"] / r["임대료"].mean() * 100).round(1)   # 성동구 11개 상권 평균 = 100
    r["임대료_순위"] = r["임대료"].rank(ascending=False, method="min").astype(int)
    log("임대료: 상권별 단일 값, 단위 미기재(원/㎡ 또는 3.3㎡당 추정) → 절대값 대신 지수·순위 위주로 사용")
    return r.sort_values("임대료_순위")


# =============================================================== main
def main() -> None:
    C.OUT_DIR.mkdir(parents=True, exist_ok=True)
    log(f"# 전처리 리포트 (Stage 1~2)\n\n실행: {datetime.now():%Y-%m-%d %H:%M}\n")

    log("## Stage 1. 로드·정제")
    df = load_merged()
    master = build_store_master(df)

    log("\n## Stage 2. 상권 결측 보정")
    master = assign_area(master)

    log("\n## Stage 1-3. 월별 패널 정제")
    panel = clean_panel(df, master)

    log("\n## Stage 2-2/2-3. 상권 외부 데이터")
    flow, flow_hourly = build_floating_pop()
    rent = build_rent()
    areas = set(master["상권"]) - {"미상"}
    log(f"상권 커버리지 — 유동인구 누락: {sorted(areas - set(flow['상권'])) or '없음'}, "
        f"임대료 누락: {sorted(areas - set(rent['상권'])) or '없음'}")

    log("\n## 산출물")
    master_cols = ["가맹점구분번호", "가맹점명", "가맹점주소", "주소_도로명", "위도", "경도",
                   "업종", "업종_대분류", "브랜드구분코드", "브랜드여부",
                   "상권", "상권_원본", "상권_보정방법", "상권_최근접거리m", "상권_득표율",
                   "개설일", "폐업일", "폐업여부", "폐업구분", "관측기간내개업",
                   "첫관측월", "마지막관측월", "관측개월수", "마스터결측"]
    out = master[master_cols].copy()
    for c in ["개설일", "폐업일"]:
        out[c] = out[c].dt.strftime("%Y-%m-%d")
    for c in ["첫관측월", "마지막관측월"]:
        out[c] = out[c].dt.strftime("%Y-%m")
    save(out, "01_store_master.csv")
    save(panel, "01_store_monthly_panel.csv")
    save(master[["가맹점구분번호", "상권_원본", "상권", "상권_보정방법", "상권_최근접거리m", "상권_득표율",
                 "위도", "경도", "주소_도로명"]], "02_store_area_mapping.csv")
    save(flow, "02_area_floating_pop.csv")
    save(flow_hourly, "02_area_floating_pop_hourly.csv")
    save(rent, "02_area_rent.csv")

    (C.OUT_DIR / "00_preprocess_report.md").write_text("\n".join(REPORT) + "\n", encoding="utf-8")
    print(f"\n리포트: {C.OUT_DIR / '00_preprocess_report.md'}")


if __name__ == "__main__":
    main()
