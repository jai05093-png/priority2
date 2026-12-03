"""납품 질문을 기존 추천 결과에 연결하는 조회 전용 챗봇."""
import re

import httpx

from app.services import ollama_client


def normalize(text):
    return re.sub(r"\s+", "", text).casefold()


def quantity(value):
    return f"{value:,.2f}".rstrip("0").rstrip(".") + "kg"


def find_answer(question, products, previous_farm_id=None):
    query = normalize(question)
    matched_products = []
    for product in products:
        name = normalize(product["product_name"])
        aliases = {name, name.removeprefix("소용")}
        if name.endswith("사일리지"):
            aliases.add("사일리지")
        if any(alias and alias in query for alias in aliases):
            matched_products.append(product)

    farm_names = {
        row["farm_id"]: row["farm_name"]
        for product in products for row in product["rows"]
    }
    if len(matched_products) > 1:
        return {"answer": "한 번에 사료 품목 하나를 지정해 주세요.", "facts": [], "needs_farm_id": None}
    product = matched_products[0] if matched_products else None
    matched_farms = [
        farm_id for farm_id, name in farm_names.items()
        if normalize(name) in query
    ]
    if len(matched_farms) > 1:
        return {"answer": "한 번에 농가 한 곳을 지정해 주세요.", "facts": [], "needs_farm_id": None}
    farm_id = matched_farms[0] if matched_farms else None
    stock_question = any(word in query for word in ("재고", "잔량", "가용량"))
    if farm_id is None and product and not stock_question and previous_farm_id in farm_names:
        farm_id = previous_farm_id

    if farm_id is not None:
        candidates = [
            item for item in ([product] if product else products)
            if any(row["farm_id"] == farm_id for row in item["rows"])
        ]
        if len(candidates) > 1:
            names = ", ".join(item["product_name"] for item in candidates)
            return {"answer": f"{farm_names[farm_id]}의 어느 품목인가요? {names}",
                    "facts": [], "needs_farm_id": farm_id}
        if not candidates:
            return {"answer": "해당 농가와 품목의 미출고 추천 내역이 없습니다.", "facts": [], "needs_farm_id": None}
        item = candidates[0]
        rows = [row for row in item["rows"] if row["farm_id"] == farm_id]
        facts = [recommendation_fact(item, row) for row in rows]
        answer = "해당 농가의 미출고량과 추천 출고량입니다."
    elif stock_question and product:
        facts = [{
            "product_name": product["product_name"],
            "total_stock_kg": product["total_stock_kg"],
            "available_stock_kg": product["available_stock_kg"],
        }]
        answer = f'{product["product_name"]} 출고 가능 재고는 {quantity(product["available_stock_kg"])}입니다.'
    elif product and any(word in query for word in ("우선", "먼저", "추천", "순위", "납품")):
        facts = [recommendation_fact(product, row) for row in product["rows"][:3]]
        answer = (
            f'{product["product_name"]}은 {facts[0]["farm_name"]}부터 확인하세요.'
            if facts else f'{product["product_name"]}의 미출고 추천 내역이 없습니다.'
        )
    else:
        return {"answer": "사료 품목과 확인할 내용을 알려주세요. 예를 들어 ‘볏짚을 어느 농가에 먼저 납품해?’ 또는 ‘볏짚 출고 가능 재고가 얼마야?’라고 물어볼 수 있습니다.",
                "facts": [], "needs_farm_id": None}

    return {"answer": answer, "facts": facts, "needs_farm_id": None}


def recommendation_fact(product, row):
    return {"product_name": product["product_name"], **{
        key: row[key] for key in (
            "order_item_id", "farm_name", "rank", "remaining_kg", "allocation_kg",
            "delivery_date", "depletion_date", "reason", "status",
        )
    }}


def reply(question, products, previous_farm_id=None):
    result = find_answer(question, products, previous_farm_id)
    result["ai_summary"] = None
    if result["facts"]:
        try:
            result["ai_summary"] = ollama_client.summarize_answer(question, result["answer"], result["facts"])
        except (httpx.HTTPError, ValueError):
            pass
    return result
