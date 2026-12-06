"""
data/*.csv(저장소 루트 원본) → agent/data/*.parquet 변환 (앱이 쓰는 파일만).
실행: python scripts/csv_to_parquet.py
생성된 parquet를 비공개 저장소(예: private HF Dataset)에 올리고 DATA_BASE_URL로 연결한다.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "agent"))
import pandas as pd  # noqa: E402
from data_store import APP_FILES, DATA_DIR, _read_csv  # noqa: E402

CSV_DIR = Path(__file__).resolve().parent.parent / "data"  # 원본 CSV
DATA_DIR.mkdir(parents=True, exist_ok=True)

for name in APP_FILES:
    src = CSV_DIR / f"{name}.csv"
    if not src.exists():
        print(f"skip  {name} (csv 없음)")
        continue
    if src.stat().st_size == 0:
        print(f"skip  {name} (빈 파일)")
        continue
    df = _read_csv(src)
    # 혼합 타입 object 컬럼은 parquet가 거부하므로 문자열로 통일
    for col in df.columns[df.dtypes == object]:
        df[col] = df[col].astype("string")
    dst = DATA_DIR / f"{name}.parquet"
    df.to_parquet(dst, compression="zstd", index=False)
    back = pd.read_parquet(dst)
    assert back.shape == df.shape, f"{name}: 행/열 수 불일치 {back.shape} != {df.shape}"
    print(f"ok    {name}: {src.stat().st_size/1e6:.1f}MB → {dst.stat().st_size/1e6:.1f}MB {df.shape}")
