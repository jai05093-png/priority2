"""서버 주소와 모델 설정."""
import os
from pathlib import Path

PRIORITY_BASE_URL = os.getenv("PRIORITY_BASE_URL", "http://127.0.0.1:8082")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gemma3:4b")
SAMPLE_DIR = Path(__file__).resolve().parents[1] / "data" / "samples"
