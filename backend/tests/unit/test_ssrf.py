import pytest
from fastapi import HTTPException
from unittest.mock import MagicMock
import httpx
from app.core.ssrf import validate_url_safe, verify_connection_level_ip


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


def test_connection_level_ssrf_allows_public_ip():
    mock_resp = MagicMock(spec=httpx.Response)
    mock_stream = MagicMock()
    mock_sock = MagicMock()
    mock_sock.getpeername.return_value = ("93.184.216.34", 443)  # example.com public IP
    mock_stream.get_extra_info.return_value = mock_sock
    mock_resp.extensions = {"network_stream": mock_stream}

    ip = verify_connection_level_ip(mock_resp)
    assert ip == "93.184.216.34"


def test_connection_level_ssrf_blocks_private_rebinding_ip():
    mock_resp = MagicMock(spec=httpx.Response)
    mock_stream = MagicMock()
    mock_sock = MagicMock()
    mock_sock.getpeername.return_value = ("169.254.169.254", 80)  # AWS metadata
    mock_stream.get_extra_info.return_value = mock_sock
    mock_resp.extensions = {"network_stream": mock_stream}

    with pytest.raises(HTTPException) as exc:
        verify_connection_level_ip(mock_resp)
    assert exc.value.status_code == 400
    assert "DNS rebinding" in exc.value.detail

