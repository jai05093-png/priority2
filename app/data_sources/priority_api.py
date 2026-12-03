"""기존 priority의 Oracle 조회 API를 호출한다."""
import httpx

from app.config import PRIORITY_BASE_URL
from app.models import validate_snapshot


def load():
    url = PRIORITY_BASE_URL.rstrip("/") + "/api/delivery-priority"
    response = httpx.get(url, timeout=15)
    response.raise_for_status()
    return validate_snapshot(response.json())
