from rate_limiter.algorithms.base import RateLimitAlgorithm
from rate_limiter.models import RateLimitDecision, RateLimitRule, RequestContext
from rate_limiter.storage import InMemoryStore


class SlidingWindowLogAlgorithm(RateLimitAlgorithm):
    """TODO: Implement sliding window log.

    Expected idea:
    - Store timestamps for each bucket.
    - Remove timestamps older than current_time - rule.window_seconds.
    - Allow if remaining timestamp count < rule.limit.
    - Append current timestamp when allowed.
    """

    def allow(
        self,
        context: RequestContext,
        rule: RateLimitRule,
        store: InMemoryStore,
    ) -> RateLimitDecision:
        key = rule.bucket_key(context)
        current_time = context.timestamp
        window_start = current_time - rule.window_seconds

        with store.atomic():
            request_logs = store.get(key, [])
            request_logs = [
                timestamp for timestamp in request_logs if timestamp > window_start
            ]

            if len(request_logs) < rule.limit:
                request_logs.append(current_time)
                store.set(key, request_logs)
                return RateLimitDecision.allow(rule.name)

            store.set(key, request_logs)
            return RateLimitDecision.reject(
                rule_name=rule.name,
                reason="sliding window log limit exceeded",
                retry_after_seconds=1,
            )
