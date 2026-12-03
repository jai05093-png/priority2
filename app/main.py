"""FeedBridge AI API의 실행 진입점."""
from datetime import date, datetime, timedelta, timezone

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.data_sources import csv_source, priority_api
from app.models import Source
from app.services import chat, explanation, ranking

app = FastAPI(title="FeedBridge Priority AI")
SEOUL = timezone(timedelta(hours=9))
CSV_BASELINE = date(2026, 12, 2)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


def load_recommendations(source, baseline):
    if baseline is None:
        baseline = CSV_BASELINE if source == "csv" else datetime.now(SEOUL).date()
    try:
        snapshot = csv_source.load() if source == "csv" else priority_api.load()
        return baseline, ranking.calculate(snapshot, baseline)
    except httpx.HTTPError as error:
        raise HTTPException(502, "priority 조회 실패. Spring Boot 실행과 PRIORITY_BASE_URL을 확인하세요.") from error
    except (KeyError, ValueError, OSError, TypeError, ArithmeticError) as error:
        raise HTTPException(502, "추천 입력의 데이터 형식을 확인하세요.") from error


@app.get("/recommendations")
def recommendations(source: Source = "oracle", baseline: date | None = None):
    reference_date, products = load_recommendations(source, baseline)
    return {"source": source, "baseline": reference_date, "products": products}


@app.get("/recommendations/{product_id}/items/{order_item_id}/explanation")
def explain_item(product_id: int, order_item_id: int, source: Source = "oracle", baseline: date | None = None):
    reference_date, products = load_recommendations(source, baseline)
    for product in products:
        if product["product_id"] == product_id:
            for row in product["rows"]:
                if row["order_item_id"] == order_item_id:
                    return {"source": source, "baseline": reference_date, **explanation.explain(product, row)}
            break
    raise HTTPException(404, "해당 상품의 미출고 주문 품목을 찾을 수 없습니다.")


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=300)
    previous_farm_id: int | None = None


@app.post("/chat")
def chat_endpoint(request: ChatRequest, source: Source = "oracle", baseline: date | None = None):
    question = request.question.strip()
    if not question:
        raise HTTPException(422, "질문을 입력하세요.")
    reference_date, products = load_recommendations(source, baseline)
    return {"baseline": reference_date, **chat.reply(question, products, request.previous_farm_id)}
