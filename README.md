# FeedBridge AI 서버와 납품 챗봇

`priority2`는 Oracle 조회 결과 또는 샘플 CSV로 납품 순위와 추천 출고량을 계산한다. 챗봇은 질문에 맞는 계산 결과를 찾아 보여주고, Ollama는 판단 근거를 한국어로 설명한다. 팀원이 사용하는 화면은 기존 `priority`의 8082번 React 화면이다.

## 사용한 라이브러리와 선택 이유

| 라이브러리·도구 | 사용 이유 | 확인할 곳 |
|---|---|---|
| FastAPI | 추천, AI 설명, 챗봇을 HTTP API로 제공한다. | [app/main.py](app/main.py) |
| Uvicorn | FastAPI 애플리케이션을 실행하고 8000번 포트에서 요청을 받는다. | 아래 서버 실행 명령 |
| Pydantic | 챗봇 요청의 데이터 타입과 질문 길이를 검사한다. 현재 설치 구성에서는 FastAPI의 의존성으로 설치된다. | [app/main.py](app/main.py)의 `ChatRequest` |
| HTTPX | Spring Boot에서 Oracle 조회 결과를 가져오고 로컬 Ollama에 설명 생성을 요청한다. | [priority_api.py](app/data_sources/priority_api.py), [ollama_client.py](app/services/ollama_client.py) |
| Python 표준 `csv` · `decimal` | CSV 샘플을 읽고 소수 수량을 계산에 사용할 형태로 변환한다. | [csv_source.py](app/data_sources/csv_source.py), [ranking.py](app/services/ranking.py) |
| Ollama · `gemma3:4b` | Ollama가 사전 학습된 Gemma 모델을 실행한다. 모델은 계산 근거를 한국어로 설명한다. | [config.py](app/config.py), [ollama_client.py](app/services/ollama_client.py) |

Python은 HTTPX로 Spring Boot의 조회 API에 요청한다. Oracle에 직접 연결하는 역할은 Java의 Oracle JDBC가 담당하므로 Python 쪽에는 Oracle 드라이버를 설치하지 않는다.

순위와 수량은 Python의 업무 규칙으로 계산한다. 챗봇은 품목명·농가명과 `먼저`, `순위`, `재고` 같은 표현을 확인해 조회 대상을 고른다. 이미 학습된 Gemma에 근거를 전달해 설명을 얻는 과정이 **모델 추론**이다. CSV와 Oracle 데이터는 계산과 설명에 사용할 업무 입력이다.

## 실행 방법

Windows 명령 프롬프트(CMD)에서 실행한다. 아래 Conda 경로는 현재 개발 PC의 예시다. 다른 PC에서는 Python 3.12를 사용하는 `priority2` 환경을 선택한다.

```cmd
cd /d C:\PythonStudy\priority2
conda activate "C:\miniconda3\envs\priority2"
python --version
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

[상태 확인 API](http://127.0.0.1:8000/health)에서 `{"status":"ok"}`를 확인한다. 운영 데이터를 읽으려면 Spring Boot를 실행한다. AI 설명을 확인하려면 Ollama가 실행 중인지, `ollama list`에 `gemma3:4b`가 있는지 확인한다.

## 설정과 데이터 출처

| 환경 변수 | 기본값 | 용도 |
|---|---|---|
| `PRIORITY_BASE_URL` | `http://127.0.0.1:8082` | Spring Boot 조회 API 주소 |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | 로컬 Ollama 주소 |
| `OLLAMA_MODEL` | `gemma3:4b` | 설명을 생성하는 모델 |

- **`source=oracle`**은 Spring Boot의 `/api/delivery-priority`를 호출한다. 기준일을 생략하면 서울 기준 오늘을 사용한다.
- **`source=csv`**는 [data/samples](data/samples)의 CSV 10개를 읽는다. 기준일을 생략하면 `2026-12-02`를 사용한다.

두 입력을 같은 구조로 맞춰 `ranking.calculate()`에 전달한다. CSV 추천 계산만 확인할 때는 Oracle과 Ollama 없이 실행할 수 있다.

## API 사용법

| 요청 | 확인할 내용 |
|---|---|
| `GET /health` | Python 서버 응답 상태 |
| `GET /recommendations?source=oracle` | 운영 데이터로 계산한 품목별 재고와 추천 목록 |
| `GET /recommendations?source=csv` | 고정 날짜의 시연용 추천 목록 |
| `GET /recommendations/{product_id}/items/{order_item_id}/explanation` | 특정 추천 행의 계산값과 설명. CSV 예제는 아래 링크에서 확인할 수 있다. |
| `POST /chat` | 질문에 맞는 기본 답변, 계산 근거, AI 설명 |

[CSV A농가 추천 이유](http://127.0.0.1:8000/recommendations/1/items/1/explanation?source=csv)에서 계산 결과를 담은 `recommendation`과 설명을 담은 `explanation`을 확인한다. `ai_generated`가 거짓이면 기본 근거가 반환된 것이다.

챗봇 요청 본문 예시

```json
{
  "question": "볏짚을 어느 농가에 먼저 납품해야 해?"
}
```

응답의 `answer`는 기본 답변, `facts`는 순위나 수량 등 계산 근거, `ai_summary`는 Ollama의 보충 설명이다. 한 농가에 해당 품목이 여러 개면 챗봇이 품목을 되묻는다. 화면은 응답의 `needs_farm_id`를 다음 요청의 `previous_farm_id`로 전달한다. Ollama 응답을 받지 못해도 기본 답변과 계산값은 표시된다.

## 추천 수량 계산과 검증

1. 주문 품목별 주문량에서 **확정 출고량**을 빼 미출고량을 구한다.
2. 재고 원장의 증감량을 LOT별로 더한다. 상품의 활성·공급 상태, LOT 품질과 유통기한을 확인해 출고 가능 재고를 구한다.
3. 최근 소비 기록과 농가의 보고 잔량으로 예상 소진일을 계산한다. 조건을 충족하지 못하면 미산출로 표시한다.
4. 긴급 여부와 출고 판단 기한 등을 기준으로 정렬한다. 각 행에 남은 가용 재고와 미출고량 중 작은 값을 배정한다.

[CSV 추천 결과](http://127.0.0.1:8000/recommendations?source=csv)에서 볏짚의 B농가 행을 찾으면 `remaining_kg`은 400이고 `allocation_kg`은 100이다. 가용 재고 700kg에서 A농가에 먼저 600kg을 배정했기 때문이다.

Oracle 조회 결과로 기존 React와 Python의 추천 순서와 배정량을 비교했고, 브라우저에서 AI 설명과 챗봇 응답을 확인했다. CSV로 부분 출고, LOT 차단, 소비 기록 누락을 재현할 수 있다. `tests/`에는 저장된 자동 테스트 파일이 없다.

## 주요 파일

| 파일 | 역할 |
|---|---|
| [app/main.py](app/main.py) | 데이터 출처와 기준일 선택, API 진입점 |
| [app/config.py](app/config.py) | Spring Boot·Ollama 주소와 모델 이름 설정 |
| [priority_api.py](app/data_sources/priority_api.py) | Spring Boot에서 Oracle 조회 결과 가져오기 |
| [csv_source.py](app/data_sources/csv_source.py) | 샘플 CSV를 계산용 데이터로 변환 |
| [ranking.py](app/services/ranking.py) | 미출고량·소진일·가용 재고·순위·배정량 계산 |
| [explanation.py](app/services/explanation.py) | 추천 행에서 모델에 전달할 판단 근거 구성 |
| [chat.py](app/services/chat.py) | 질문의 대상 농가·품목을 찾고 기본 답변과 근거 구성 |
| [ollama_client.py](app/services/ollama_client.py) | 모델에 근거를 보내고 설명 응답 처리 |
