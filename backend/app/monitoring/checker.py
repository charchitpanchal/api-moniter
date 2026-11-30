import time
import httpx
from dataclasses import dataclass
from fastapi import HTTPException
from app.models.monitored_api import MonitoredApi
from app.core.ssrf import validate_url_safe, verify_connection_level_ip

MAX_RESPONSE_BYTES = 1024 * 1024  # 1 MB max response body


@dataclass
class CheckResult:
    status_code: int | None
    response_time: float | None  # milliseconds
    success: bool
    error_message: str | None
    timeout: bool


async def perform_health_check(api: MonitoredApi) -> CheckResult:
    """
    Sends a real HTTP request to the monitored API's URL and returns
    a structured result. Enforces SSRF safety, redirect inspection,
    and size limits. Never raises uncaught exceptions.
    """
    start = time.perf_counter()

    # Step 1: SSRF Validation
    try:
        validate_url_safe(api.url)
    except HTTPException as e:
        elapsed_ms = (time.perf_counter() - start) * 1000
        return CheckResult(
            status_code=None,
            response_time=round(elapsed_ms, 2),
            success=False,
            error_message=f"SSRF Protection: {e.detail}",
            timeout=False,
        )
    except Exception as e:
        elapsed_ms = (time.perf_counter() - start) * 1000
        return CheckResult(
            status_code=None,
            response_time=round(elapsed_ms, 2),
            success=False,
            error_message=f"URL validation failed: {str(e)}",
            timeout=False,
        )

    # Step 2: Safe HTTP execution with redirect verification
    try:
        # Custom redirect validator event hook
        async def on_redirect(response: httpx.Response):
            verify_connection_level_ip(response)
            if response.has_redirect_location and response.headers.get("Location"):
                next_url = str(response.next_request.url) if response.next_request else response.headers["Location"]
                validate_url_safe(next_url)

        timeout = min(max(api.timeout, 1), 30)  # Bound between 1s and 30s
        limits = httpx.Limits(max_keepalive_connections=5, max_connections=10)

        async with httpx.AsyncClient(
            timeout=timeout,
            follow_redirects=True,
            event_hooks={"response": [on_redirect]},
            limits=limits,
        ) as client:
            request = client.build_request(
                method=api.method,
                url=api.url,
                headers=api.headers or None,
                json=api.request_body or None,
            )
            response = await client.send(request, stream=True)

            # Enforce connection-level SSRF / DNS rebinding validation on established socket
            verify_connection_level_ip(response)
            
            # Read at most MAX_RESPONSE_BYTES
            content_bytes = bytearray()
            async for chunk in response.aiter_bytes(chunk_size=8192):
                content_bytes.extend(chunk)
                if len(content_bytes) > MAX_RESPONSE_BYTES:
                    break
            await response.aclose()

        elapsed_ms = (time.perf_counter() - start) * 1000
        success = response.status_code == api.expected_status_code

        error_message = None
        if not success:
            error_message = (
                f"Expected status {api.expected_status_code}, "
                f"got {response.status_code}"
            )

        return CheckResult(
            status_code=response.status_code,
            response_time=round(elapsed_ms, 2),
            success=success,
            error_message=error_message,
            timeout=False,
        )

    except httpx.TimeoutException:
        elapsed_ms = (time.perf_counter() - start) * 1000
        return CheckResult(
            status_code=None,
            response_time=round(elapsed_ms, 2),
            success=False,
            error_message=f"Request timed out after {api.timeout}s",
            timeout=True,
        )

    except httpx.ConnectError as e:
        elapsed_ms = (time.perf_counter() - start) * 1000
        return CheckResult(
            status_code=None,
            response_time=round(elapsed_ms, 2),
            success=False,
            error_message=f"Connection error: {str(e)}",
            timeout=False,
        )

    except httpx.RequestError as e:
        elapsed_ms = (time.perf_counter() - start) * 1000
        return CheckResult(
            status_code=None,
            response_time=round(elapsed_ms, 2),
            success=False,
            error_message=f"Request error: {str(e)}",
            timeout=False,
        )

    except HTTPException as e:
        elapsed_ms = (time.perf_counter() - start) * 1000
        return CheckResult(
            status_code=None,
            response_time=round(elapsed_ms, 2),
            success=False,
            error_message=f"Security check failed: {e.detail}",
            timeout=False,
        )

    except Exception as e:
        elapsed_ms = (time.perf_counter() - start) * 1000
        return CheckResult(
            status_code=None,
            response_time=round(elapsed_ms, 2),
            success=False,
            error_message=f"Unexpected error: {str(e)}",
            timeout=False,
        )
