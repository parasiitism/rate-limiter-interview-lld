from rate_limiter.algorithms.base import RateLimitAlgorithm
from rate_limiter.models import RateLimitDecision, RateLimitRule, RequestContext
from rate_limiter.storage import InMemoryStore


class LeakyBucketAlgorithm(RateLimitAlgorithm):
    """TODO: Implement leaky bucket.

    Expected idea:
    - rule.limit is queue capacity.
    - rule.window_seconds means the full queue drains over that window.
    - leak_rate = rule.limit / rule.window_seconds requests per second.
    - Drain old queued work based on elapsed time.
    - If queue size < capacity, enqueue request and allow.
    - Otherwise reject.
    """

    def allow(
        self,
        context: RequestContext,
        rule: RateLimitRule,
        store: InMemoryStore,
    ) -> RateLimitDecision:
        key = rule.bucket_key(context)
        current_time = context.timestamp
        capacity = rule.limit
        leak_rate = rule.limit / rule.window_seconds

        with store.atomic():
            state = store.get(
                key,
                {
                    "queue_size": 0.0,
                    "last_leak_time": current_time,
                },
            )

            elapsed_time = max(0.0, current_time - state["last_leak_time"])
            leaked_requests = elapsed_time * leak_rate
            queue_size = max(0.0, state["queue_size"] - leaked_requests)

            if queue_size < capacity:
                queue_size += 1
                store.set(
                    key,
                    {
                        "queue_size": queue_size,
                        "last_leak_time": current_time,
                    },
                )
                return RateLimitDecision.allow(rule.name)

            store.set(
                key,
                {
                    "queue_size": queue_size,
                    "last_leak_time": current_time,
                },
            )
            return RateLimitDecision.reject(
                rule_name=rule.name,
                reason="leaky bucket is full",
                retry_after_seconds=1,
            )
