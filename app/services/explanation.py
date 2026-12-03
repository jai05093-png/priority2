"""확정된 계산값과 Ollama의 설명을 분리해 반환한다."""
import httpx

from app.services import ollama_client


def explain(product, row):
    check = "납품 일정과 가용 재고를 확인하세요."
    if row["shipped_after_report"]:
        check = "잔량 보고 이후 확정 출고가 있어 농가 잔량을 재확인하세요."
    elif row["depletion_date"] is None:
        check = "최근 소비 기록과 사료 잔량 보고를 확인하세요."
    facts = {
        "reason": row["reason"], "allocation_status": row["status"],
        "check": check,
    }
    try:
        explanation = ollama_client.explain(facts)
        generated = True
    except (httpx.HTTPError, ValueError):
        explanation = {"summary": row["reason"], "check": check}
        generated = False
    return {
        "product_id": product["product_id"],
        "product_name": product["product_name"],
        "recommendation": row,
        "ai_generated": generated,
        "explanation": explanation,
    }
