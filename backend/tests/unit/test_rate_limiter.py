import pytest
from unittest.mock import AsyncMock, patch
from fastapi import HTTPException
from app.cache.rate_limiter import check_rate_limit


@pytest.mark.asyncio
async def test_rate_limit_allows_under_threshold():
    with patch("app.cache.rate_limiter.redis_client") as mock_redis:
        mock_redis.incr = AsyncMock(return_value=1)
        mock_redis.expire = AsyncMock(return_value=True)

        # Should not raise any exception
        await check_rate_limit("test_key", max_requests=5, window_seconds=60)
        mock_redis.incr.assert_called_once_with("test_key")
        mock_redis.expire.assert_called_once_with("test_key", 60)


@pytest.mark.asyncio
async def test_rate_limit_increments_without_re_expiring():
    with patch("app.cache.rate_limiter.redis_client") as mock_redis:
        mock_redis.incr = AsyncMock(return_value=3)
        mock_redis.expire = AsyncMock(return_value=True)

        await check_rate_limit("test_key", max_requests=5, window_seconds=60)
        mock_redis.incr.assert_called_once_with("test_key")
        mock_redis.expire.assert_not_called()


@pytest.mark.asyncio
async def test_rate_limit_exceeded_raises_429():
    with patch("app.cache.rate_limiter.redis_client") as mock_redis:
        mock_redis.incr = AsyncMock(return_value=6)
        mock_redis.expire = AsyncMock(return_value=True)

        with pytest.raises(HTTPException) as exc_info:
            await check_rate_limit("test_key", max_requests=5, window_seconds=60)

        assert exc_info.value.status_code == 429
        assert "Rate limit exceeded" in exc_info.value.detail


@pytest.mark.asyncio
async def test_rate_limit_fails_open_on_redis_error():
    with patch("app.cache.rate_limiter.redis_client") as mock_redis:
        mock_redis.incr = AsyncMock(side_effect=ConnectionError("Redis connection refused"))

        # Should swallow the error and allow first request through
        await check_rate_limit("test_key_fallback_first", max_requests=2, window_seconds=60)


@pytest.mark.asyncio
async def test_rate_limit_local_fallback_blocks_brute_force_when_redis_down():
    with patch("app.cache.rate_limiter.redis_client") as mock_redis:
        mock_redis.incr = AsyncMock(side_effect=ConnectionError("Redis connection refused"))

        key = "test_key_fallback_brute"
        await check_rate_limit(key, max_requests=2, window_seconds=60)
        await check_rate_limit(key, max_requests=2, window_seconds=60)

        with pytest.raises(HTTPException) as exc_info:
            await check_rate_limit(key, max_requests=2, window_seconds=60)
        assert exc_info.value.status_code == 429
