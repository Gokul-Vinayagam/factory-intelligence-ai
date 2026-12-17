import httpx
import pytest

from scripts.verify_http_workload import check_response, latency_summary


def test_http_error_is_not_counted_as_success():
    with pytest.raises(AssertionError, match="Expected HTTP 201, received 503"):
        check_response(httpx.Response(503, json={"detail": "unavailable"}), 201)
    assert (
        check_response(httpx.Response(409, json={"detail": "duplicate"}), 409)["detail"]
        == "duplicate"
    )


def test_percentile_reports_preserve_tail_latency():
    report = latency_summary([1.0] * 18 + [100.0, 900.0])
    assert report == {"requests": 20, "p50_ms": 1.0, "p95_ms": 100.0, "max_ms": 900.0}
