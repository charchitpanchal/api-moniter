import pytest
from fastapi import HTTPException
from app.core.ssrf import validate_url_safe


def test_ssrf_blocks_localhost():
    with pytest.raises(HTTPException) as exc:
        validate_url_safe("http://localhost/metrics")
    assert exc.value.status_code == 400
    assert "blocked" in exc.value.detail.lower()


def test_ssrf_blocks_loopback_ip():
    with pytest.raises(HTTPException) as exc:
        validate_url_safe("http://127.0.0.1:8000/api")
    assert exc.value.status_code == 400


def test_ssrf_blocks_ipv6_loopback():
    with pytest.raises(HTTPException) as exc:
        validate_url_safe("http://[::1]:8080/")
    assert exc.value.status_code == 400


def test_ssrf_blocks_cloud_metadata():
    with pytest.raises(HTTPException) as exc:
        validate_url_safe("http://169.254.169.254/latest/meta-data/")
    assert exc.value.status_code == 400


def test_ssrf_blocks_private_rfc1918_ips():
    for private_url in [
        "http://10.0.0.1/admin",
        "http://172.16.0.5/api",
        "http://192.168.1.1/router",
    ]:
        with pytest.raises(HTTPException) as exc:
            validate_url_safe(private_url)
        assert exc.value.status_code == 400


def test_ssrf_blocks_unsupported_schemes():
    for unsafe_scheme in [
        "ftp://example.com/file",
        "file:///etc/passwd",
        "gopher://example.com/",
        "data:text/plain;base64,SGVsbG8=",
    ]:
        with pytest.raises(HTTPException) as exc:
            validate_url_safe(unsafe_scheme)
        assert exc.value.status_code == 400
        assert "scheme" in exc.value.detail.lower()


def test_ssrf_allows_valid_public_https_urls():
    valid = validate_url_safe("https://httpbin.org/status/200")
    assert valid == "https://httpbin.org/status/200"
