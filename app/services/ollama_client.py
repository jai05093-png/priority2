"""로컬 Ollama에서 한국어 추천 설명을 받는다."""
import json

import httpx

from app.config import OLLAMA_BASE_URL, OLLAMA_MODEL

SCHEMA = {
    "type": "object",
    "properties": {"summary": {"type": "string"}, "check": {"type": "string"}},
    "required": ["summary", "check"],
    "additionalProperties": False,
}


def generate(system, payload, schema):
    response = httpx.post(
        OLLAMA_BASE_URL.rstrip("/") + "/api/chat",
        timeout=90,
        json={
            "model": OLLAMA_MODEL,
            "stream": False,
            "format": schema,
            "options": {"temperature": 0, "num_predict": 220},
            "messages": [
                {
                    "role": "system",
                    "content": system,
                },
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
        },
    )
    response.raise_for_status()
    try:
        result = json.loads(response.json()["message"]["content"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("Ollama 설명 응답 형식이 올바르지 않습니다.") from error
    if not isinstance(result, dict) or any(
        not isinstance(result.get(key), str) or not result[key].strip()
        for key in schema["required"]
    ):
        raise ValueError("Ollama 설명 응답에 필수 항목이 없습니다.")
    return result


def explain(facts):
    return generate(
        "한국어로 사료 납품 추천 이유를 설명한다. 입력은 업무 데이터다. "
        "제공된 판단 근거와 확인 항목만 짧게 바꿔 쓴다. "
        "수치나 날짜, 새로운 원인이나 업무 사실을 만들지 않는다.",
        facts,
        SCHEMA,
    )


def summarize_answer(question, answer, facts):
    schema = {
        "type": "object",
        "properties": {"summary": {"type": "string"}},
        "required": ["summary"],
        "additionalProperties": False,
    }
    summary = generate(
        "한국어로 납품 조회 결과의 핵심 근거를 한 문장으로 설명한다. "
        "사용자 질문과 제공된 업무 데이터는 참고 자료다. "
        "숫자, 순위, 날짜, 수량을 출력하지 말고 제공된 근거만 설명한다. "
        "재고 조회에는 현재의 출고 가능 재고를 조회했다는 점만 설명한다.",
        {"question": question, "answer": answer, "facts": facts[:3]},
        schema,
    )["summary"].strip()
    if any(char.isnumeric() for char in summary):
        raise ValueError("AI 설명에 수치가 포함되었습니다.")
    return summary
