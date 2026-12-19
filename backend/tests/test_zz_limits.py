"""Z-xx: runs last because it exhausts a rate-limit bucket on purpose."""
from tests.test_api import assert_error


def test_Z01_rate_limit_returns_429_with_retry_after(http):
    # the demo-creation bucket has a fixed limit of 20/min per client
    codes = [http.post("/api/v1/judge/demos", json={"label": "rl"}).status_code for _ in range(25)]
    assert 429 in codes
    r = http.post("/api/v1/judge/demos", json={"label": "rl"})
    body = assert_error(r, 429, "RATE_LIMITED")
    assert int(r.headers["Retry-After"]) > 0 and body["details"]["bucket"] == "demo"
