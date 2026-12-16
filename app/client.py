import os
from urllib.parse import urlsplit

import httpx
from dotenv import load_dotenv

from core.config import ROOT

load_dotenv(ROOT / ".env")


class APIError(RuntimeError):
    pass


def call(method, path, **kwargs):
    url = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
    offline = os.getenv("OFFLINE_MODE", "true").lower() not in {"false", "0", "no", "off"}
    # 'backend' is the fixed internal Compose service, explicitly enabled only there.
    allowed = {"127.0.0.1", "::1", "localhost"}
    if os.getenv("FACTORY_CONTAINER_NETWORK") == "1":
        allowed.add("backend")
    parsed = urlsplit(url)
    if offline and (
        parsed.scheme != "http"
        or parsed.hostname not in allowed
        or parsed.username
        or parsed.password
    ):
        raise APIError("Offline mode requires a local HTTP backend; no request was sent.")
    try:
        with httpx.Client(timeout=40, trust_env=False) as client:
            response = client.request(
                method, url + path, headers={"X-API-Key": os.getenv("API_WRITE_KEY", "")}, **kwargs
            )
        if response.is_error:
            messages = {
                401: "This workspace requires a valid write key before saving. Check the local configuration.",
                404: "That record is no longer available. Refresh the list and choose another record.",
                409: "This incident is already recorded. Check Incident Explorer before trying again.",
                422: "Some details need attention. Check the required fields and filter ranges, then try again.",
                503: "The local service could not complete this request. Check System Health and try again.",
            }
            raise APIError(
                messages.get(
                    response.status_code, "The request could not be completed. Please try again."
                )
            )
        return response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise APIError(
            "We couldn’t reach the local service. Make sure the backend is running, then try again."
        ) from exc
