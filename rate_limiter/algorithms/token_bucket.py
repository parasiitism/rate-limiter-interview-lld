import math

from rate_limiter.algorithms.base import RateLimitAlgorithm
from rate_limiter.models import RateLimitDecision, RateLimitRule, RequestContext
from rate_limiter.storage import InMemoryStore


class TokenBucketAlgorithm(RateLimitAlgorithm):
    """Token bucket.

    Idea:
    - rule.limit is bucket capacity.
    - rule.window_seconds means the full bucket refills over that window.
    - refill_rate = rule.limit / rule.window_seconds tokens per second.
    - On request, refill based on elapsed time since last update.
    - Allow if tokens >= 1, then consume one token.
    """

    def allow(
        self,
        context: RequestContext,
        rule: RateLimitRule,
        store: InMemoryStore,
    ) -> RateLimitDecision:
        key = rule.bucket_key(context)
        current_time = context.timestamp
        capacity = float(rule.limit)
        refill_rate = rule.limit / rule.window_seconds

        with store.atomic():
            state = store.get(
                key,
                {
                    "tokens": capacity,
                    "last_refill_time": current_time,
                },
            )

            elapsed_time = max(0.0, current_time - state["last_refill_time"])
            tokens = min(capacity, state["tokens"] + elapsed_time * refill_rate)

            if tokens >= 1.0:
                tokens -= 1.0
                store.set(
                    key,
                    {
                        "tokens": tokens,
                        "last_refill_time": current_time,
                    },
                )
                return RateLimitDecision.allow(rule.name)

            store.set(
                key,
                {
                    "tokens": tokens,
                    "last_refill_time": current_time,
                },
            )
            seconds_until_next_token = (1.0 - tokens) / refill_rate
            return RateLimitDecision.reject(
                rule_name=rule.name,
                reason="token bucket is empty",
                retry_after_seconds=max(1, math.ceil(seconds_until_next_token)),
            )
