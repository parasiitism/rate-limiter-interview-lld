from rate_limiter.algorithms.fixed_window import FixedWindowAlgorithm
from rate_limiter.limiter import RateLimiter
from rate_limiter.models import AlgorithmType, RateLimitRule, RequestContext
from rate_limiter.policy_resolver import PolicyResolver
from rate_limiter.storage import InMemoryStore


def test_limiter_rolls_back_earlier_bucket_when_later_rule_rejects() -> None:
    endpoint_rule = RateLimitRule(
        name="upload-endpoint",
        endpoints=("/upload",),
        limit=10,
        window_seconds=60,
        algorithm=AlgorithmType.FIXED_WINDOW,
    )
    combined_rule = RateLimitRule(
        name="upload-download-combined",
        endpoints=("/upload", "/download"),
        limit=1,
        window_seconds=60,
        algorithm=AlgorithmType.FIXED_WINDOW,
        group_key="upload_download",
    )
    context = RequestContext(endpoint="/upload", timestamp=1, user_id="u1")
    store = InMemoryStore()

    combined_key = f"{combined_rule.bucket_key(context)}:window:0"
    store.set(combined_key, 1)

    limiter = RateLimiter(
        policy_resolver=PolicyResolver([endpoint_rule, combined_rule]),
        store=store,
        algorithms={AlgorithmType.FIXED_WINDOW: FixedWindowAlgorithm()},
    )

    decision = limiter.is_allowed(context)

    endpoint_key = f"{endpoint_rule.bucket_key(context)}:window:0"
    assert not decision.allowed
    assert store.get(endpoint_key, 0) == 0
    assert store.get(combined_key) == 1
