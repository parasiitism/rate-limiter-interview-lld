import math

from rate_limiter.algorithms.base import RateLimitAlgorithm
from rate_limiter.models import RateLimitDecision, RateLimitRule, RequestContext
from rate_limiter.storage import InMemoryStore


class FixedWindowAlgorithm(RateLimitAlgorithm):
    """Fixed window counter.

    Idea:
    - Convert timestamp into a fixed window id.
    - Build key = rule.bucket_key(context) + window id.
    - Atomically increment count if count < rule.limit.
    - Reject when count is already at the limit.
    """

    def allow(
        self,
        context: RequestContext,
        rule: RateLimitRule,
        store: InMemoryStore,
    ) -> RateLimitDecision:
        current_time = context.timestamp
        window_id = int(current_time // rule.window_seconds)
        window_end = (window_id + 1) * rule.window_seconds
        key = f"{rule.bucket_key(context)}:window:{window_id}"

        with store.atomic():
            count = store.get(key, 0)

            if count < rule.limit:
                store.set(key, count + 1)
                return RateLimitDecision.allow(rule.name)

            retry_after = max(1, math.ceil(window_end - current_time))
            return RateLimitDecision.reject(
                rule_name=rule.name,
                reason="fixed window limit exceeded",
                retry_after_seconds=retry_after,
            )
