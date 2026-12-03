"""10개 샘플 CSV를 Oracle 조회 API와 같은 형태로 읽는다."""
import csv
from decimal import Decimal

from app.config import SAMPLE_DIR
from app.models import SECTIONS, validate_snapshot


def read_value(key, value):
    if value == "":
        return None
    if key.endswith("_id") or key == "delivery_lead_days":
        return int(value)
    if key.endswith("_kg"):
        return Decimal(value)
    return value


def load():
    data = {}
    for section in SECTIONS:
        with (SAMPLE_DIR / f"{section}.csv").open(encoding="utf-8-sig", newline="") as file:
            data[section] = [
                {key: read_value(key, value) for key, value in row.items()}
                for row in csv.DictReader(file)
            ]
    return validate_snapshot(data)
