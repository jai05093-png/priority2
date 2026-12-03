"""Oracle 조회와 CSV가 공유하는 입력 구조."""
from typing import Literal, TypeAlias

Source: TypeAlias = Literal["oracle", "csv"]
SECTIONS = (
    "products", "farms", "profiles", "consumption", "orders",
    "shipments", "lots", "movements", "orderItems", "shipmentItems",
)


def validate_snapshot(data):
    if not isinstance(data, dict) or any(
        not isinstance(data.get(section), list)
        or any(not isinstance(row, dict) for row in data[section])
        for section in SECTIONS
    ):
        raise ValueError("추천 데이터에는 10개 조회 목록이 필요합니다.")
    return data
