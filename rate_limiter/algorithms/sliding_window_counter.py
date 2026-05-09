import math

from rate_limiter.algorithms.base import RateLimitAlgorithm
from rate_limiter.models import RateLimitDecision, RateLimitRule, RequestContext
from rate_limiter.storage import InMemoryStore


class SlidingWindowCounterAlgorithm(RateLimitAlgorithm):
    """Sliding window counter.

    Idea:
    - Track current fixed window count and previous fixed window count.
    - Estimate usage with:
      previous_count * remaining_window_ratio + current_count
    - Allow if estimated usage plus the incoming request fits the limit.
    - Increment current window count when allowed.
    """

    def allow(
        self,
        context: RequestContext,
        rule: RateLimitRule,
        store: InMemoryStore,
    ) -> RateLimitDecision:
        key = rule.bucket_key(context)
        current_time = context.timestamp
        window_seconds = rule.window_seconds
        current_window_id = int(current_time // window_seconds)
        current_window_start = current_window_id * window_seconds

        with store.atomic():
            state = store.get(
                key,
                {
                    "current_window_id": current_window_id,
                    "current_count": 0,
                    "previous_window_id": current_window_id - 1,
                    "previous_count": 0,
                },
            )

            state = self._normalize_state(state, current_window_id)
            elapsed_in_window = current_time - current_window_start
            remaining_window_ratio = max(
                0.0,
                (window_seconds - elapsed_in_window) / window_seconds,
            )

            estimated_count = (
                state["previous_count"] * remaining_window_ratio
                + state["current_count"]
            )

            if estimated_count + 1 <= rule.limit:
                state["current_count"] += 1
                store.set(key, state)
                return RateLimitDecision.allow(rule.name)

            store.set(key, state)
            retry_after = self._retry_after_seconds(
                estimated_count=estimated_count,
                previous_count=state["previous_count"],
                current_count=state["current_count"],
                limit=rule.limit,
                window_seconds=window_seconds,
                elapsed_in_window=elapsed_in_window,
            )
            return RateLimitDecision.reject(
                rule_name=rule.name,
                reason="sliding window counter limit exceeded",
                retry_after_seconds=retry_after,
            )

    def _normalize_state(self, state: dict, current_window_id: int) -> dict:
        stored_window_id = state["current_window_id"]

        if stored_window_id == current_window_id:
            return state

        if stored_window_id == current_window_id - 1:
            return {
                "current_window_id": current_window_id,
                "current_count": 0,
                "previous_window_id": stored_window_id,
                "previous_count": state["current_count"],
            }

        return {
            "current_window_id": current_window_id,
            "current_count": 0,
            "previous_window_id": current_window_id - 1,
            "previous_count": 0,
        }

    def _retry_after_seconds(
        self,
        estimated_count: float,
        previous_count: int,
        current_count: int,
        limit: int,
        window_seconds: int,
        elapsed_in_window: float,
    ) -> int:
        required_decrease = estimated_count + 1 - limit
        if required_decrease <= 0:
            return 1

        if previous_count <= 0:
            seconds_until_next_window = max(0.0, window_seconds - elapsed_in_window)
            if current_count <= 0:
                return max(1, math.ceil(seconds_until_next_window))

            next_window_decrease = current_count + 1 - limit
            if next_window_decrease <= 0:
                return max(1, math.ceil(seconds_until_next_window))

            seconds_after_next_window = (
                next_window_decrease * window_seconds / current_count
            )
            return max(1, math.ceil(seconds_until_next_window + seconds_after_next_window))

        seconds = required_decrease * window_seconds / previous_count
        return max(1, math.ceil(seconds))
