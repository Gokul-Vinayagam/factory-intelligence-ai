import os

import httpx
from dotenv import load_dotenv

from core.config import ROOT

load_dotenv(ROOT / ".env")


class APIError(RuntimeError):
    pass


def call(method, path, **kwargs):
    url = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
    try:
        with httpx.Client(timeout=40, trust_env=False) as client:
            response = client.request(
                method, url + path, headers={"X-API-Key": os.getenv("API_WRITE_KEY", "")}, **kwargs
            )
        if response.is_error:
            raise APIError(
                f"HTTP {response.status_code}: {response.json().get('detail', 'Request failed')}"
            )
        return response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise APIError("Backend unavailable. Start the API and verify BACKEND_URL.") from exc
