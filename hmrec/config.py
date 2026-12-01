"""경로·기간·상수. 설계서 5.1 의 기간 나누기를 그대로 옮긴다."""
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PARQUET = ROOT / "data" / "parquet"
IMAGES_SMALL = ROOT / "data" / "images_small"
ARTIFACTS = ROOT / "artifacts"

VALID_START = date(2020, 9, 9)   # 검증 주간 09-09 ~ 09-15
TEST_START = date(2020, 9, 16)   # 시험 주간 09-16 ~ 09-22
SERVE_CUTOFF = date(2020, 9, 23) # 서빙은 마지막 날 다음 날에 있다고 본다

K = 12
MAX_EVENTS = 50
