import logging
import time
from typing import List, Tuple, Dict
import numpy as np
from sklearn.ensemble import IsolationForest
from app.models.api_check import ApiCheck

logger = logging.getLogger("ml.anomaly_detector")

MIN_CHECKS_REQUIRED = 10

# In-memory cache: api_id -> {"last_check_id": int, "cached_time": float, "results": list}
_ANOMALY_CACHE: Dict[int, dict] = {}
CACHE_TTL_SECONDS = 60  # Cache for 60 seconds unless a new check occurs


def detect_anomalies(
    checks: List[ApiCheck],
    api_id: int | None = None,
    contamination: float = 0.1,
) -> List[Tuple[ApiCheck, bool]]:
    """
    Runs Isolation Forest on response_time values from a list of checks.
    Includes caching to prevent retraining unnecessarily on every request.
    Handles invalid/missing response times gracefully.
    """
    if not checks:
        return []

    # Check cache if api_id provided
    latest_check = checks[0] if checks else None
    latest_check_id = latest_check.id if latest_check else None

    if api_id is not None and latest_check_id is not None:
        cached = _ANOMALY_CACHE.get(api_id)
        if cached:
            is_fresh = (time.time() - cached["cached_time"]) < CACHE_TTL_SECONDS
            has_same_head = cached["last_check_id"] == latest_check_id
            if is_fresh and has_same_head and len(cached["results"]) == len(checks):
                # Return cached anomaly boolean flags mapped to current check objects
                return [(checks[i], cached["results"][i]) for i in range(len(checks))]

    valid_checks = [c for c in checks if c.response_time is not None]

    if len(valid_checks) < MIN_CHECKS_REQUIRED:
        logger.info(
            f"Not enough data for anomaly detection "
            f"({len(valid_checks)}/{MIN_CHECKS_REQUIRED} checks with valid response_time)."
        )
        return [(c, False) for c in checks]

    response_times = np.array([[c.response_time] for c in valid_checks])

    # Bound contamination parameter between 0.01 and 0.25
    safe_contamination = min(max(contamination, 0.01), 0.25)

    try:
        model = IsolationForest(contamination=safe_contamination, random_state=42)
        predictions = model.fit_predict(response_times)  # -1 = anomaly, 1 = normal

        result = []
        valid_index = 0
        bool_flags = []
        for check in checks:
            if check.response_time is None:
                result.append((check, False))
                bool_flags.append(False)
            else:
                is_anomaly = bool(predictions[valid_index] == -1)
                result.append((check, is_anomaly))
                bool_flags.append(is_anomaly)
                valid_index += 1

        # Cache results
        if api_id is not None and latest_check_id is not None:
            _ANOMALY_CACHE[api_id] = {
                "last_check_id": latest_check_id,
                "cached_time": time.time(),
                "results": bool_flags,
            }

        return result
    except Exception as e:
        logger.error(f"Anomaly detection failed: {e}")
        return [(c, False) for c in checks]
