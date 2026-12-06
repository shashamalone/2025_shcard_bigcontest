"""
데이터 로딩 단일 진입점.

우선순위: agent/data/<name>.parquet → agent/data/<name>.csv → 원격(DATA_BASE_URL)에서 parquet 다운로드.
- 로컬 개발: agent/data/ 에 parquet(또는 CSV)를 둔다. 원본 CSV 는 저장소 루트 data/ 에 있고 scripts/csv_to_parquet.py 로 변환한다
- 배포: DATA_BASE_URL(+선택 DATA_TOKEN)을 환경변수로 주면 최초 1회 내려받아 agent/data/에 캐시
  예) 비공개 HF Dataset: https://huggingface.co/datasets/<org>/<repo>/resolve/main
프로세스 안에서는 lru_cache로 한 번만 읽고, 호출부에는 복사본을 돌려준다.
"""
import os
import urllib.request
from functools import lru_cache
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent / "data"  # agent/data
CSV_ENCODINGS = ("utf-8-sig", "cp949", "euc-kr")


def _download(name: str) -> Path:
    base = os.environ.get("DATA_BASE_URL", "").rstrip("/")
    if not base:
        raise FileNotFoundError(
            f"{name}: agent/data/{name}.parquet|.csv 가 없고 DATA_BASE_URL 도 설정되지 않았습니다."
        )
    req = urllib.request.Request(f"{base}/{name}.parquet")
    token = os.environ.get("DATA_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    dest = DATA_DIR / f"{name}.parquet"
    tmp = dest.with_suffix(".part")
    with urllib.request.urlopen(req, timeout=60) as resp, open(tmp, "wb") as f:
        f.write(resp.read())
    tmp.replace(dest)  # 다운로드 중단 시 깨진 parquet가 남지 않도록
    return dest


def _read_csv(path: Path) -> pd.DataFrame:
    for enc in CSV_ENCODINGS:
        try:
            return pd.read_csv(path, encoding=enc, low_memory=False)
        except UnicodeDecodeError:
            continue
    raise UnicodeDecodeError("csv", b"", 0, 1, f"{path.name}: 지원 인코딩 {CSV_ENCODINGS} 모두 실패")


@lru_cache(maxsize=None)
def _load(name: str) -> pd.DataFrame:
    parquet = DATA_DIR / f"{name}.parquet"
    if parquet.exists():
        return pd.read_parquet(parquet)
    csv = DATA_DIR / f"{name}.csv"
    if csv.exists():
        return _read_csv(csv)
    return pd.read_parquet(_download(name))


def load(name: str) -> pd.DataFrame:
    """name은 확장자 없는 파일명. 예: load("store_segmentation_final_re")"""
    return _load(name).copy()


# 앱이 읽는 파일 목록 (csv_to_parquet 변환 대상 + 컨테이너 시작 시 prefetch 대상)
APP_FILES = [
    "유동인구",
    "통합_제공데이터",
    "store_monthly_sales_operations",
    "store_monthly_customer_profile",
    "store_analysis_features",
    "store_segmentation_final_re",
    "pca_components_by_industry",
    "kmeans_clusters_by_industry",
]

if __name__ == "__main__":
    # 컨테이너 시작 시 1회: 원격 parquet를 디스크에 미리 받아 첫 방문자 대기 제거
    for n in APP_FILES:
        if not any((DATA_DIR / f"{n}{ext}").exists() for ext in (".parquet", ".csv")):
            _download(n)
            print(f"prefetched {n}")
