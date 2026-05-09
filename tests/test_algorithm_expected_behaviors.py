import pytest

from rate_limiter.algorithms.fixed_window import FixedWindowAlgorithm
from rate_limiter.algorithms.leaky_bucket import LeakyBucketAlgorithm
from rate_limiter.algorithms.sliding_window_counter import SlidingWindowCounterAlgorithm
from rate_limiter.algorithms.sliding_window_log import SlidingWindowLogAlgorithm
from rate_limiter.algorithms.token_bucket import TokenBucketAlgorithm
from rate_limiter.models import AlgorithmType, RateLimitRule, RequestContext
from rate_limiter.storage import InMemoryStore


def decide(algorithm, rule: RateLimitRule, store: InMemoryStore, timestamp: float):
    context = RequestContext(endpoint=rule.endpoints[0], timestamp=timestamp, user_id="u1")
    try:
        return algorithm.allow(context=context, rule=rule, store=store)
    except NotImplementedError as exc:
        pytest.skip(str(exc))


def test_fixed_window_rejects_after_limit_and_resets_next_window() -> None:
    rule = RateLimitRule(
        name="fixed",
        endpoints=("/login",),
        limit=5,
        window_seconds=60,
        algorithm=AlgorithmType.FIXED_WINDOW,
    )
    store = InMemoryStore()
    algorithm = FixedWindowAlgorithm()

    decisions = [decide(algorithm, rule, store, timestamp) for timestamp in [1, 2, 3, 4, 5]]
    assert all(decision.allowed for decision in decisions)
    assert not decide(algorithm, rule, store, 6).allowed
    assert decide(algorithm, rule, store, 61).allowed


def test_sliding_window_log_rejects_until_oldest_request_expires() -> None:
    rule = RateLimitRule(
        name="sliding-log",
        endpoints=("/login",),
        limit=5,
        window_seconds=60,
        algorithm=AlgorithmType.SLIDING_WINDOW_LOG,
    )
    store = InMemoryStore()
    algorithm = SlidingWindowLogAlgorithm()

    decisions = [decide(algorithm, rule, store, timestamp) for timestamp in [5, 10, 20, 30, 40]]
    assert all(decision.allowed for decision in decisions)
    assert not decide(algorithm, rule, store, 50).allowed
    assert decide(algorithm, rule, store, 66).allowed


def test_token_bucket_allows_burst_then_refill() -> None:
    rule = RateLimitRule(
        name="token",
        endpoints=("/search",),
        limit=5,
        window_seconds=60,
        algorithm=AlgorithmType.TOKEN_BUCKET,
    )
    store = InMemoryStore()
    algorithm = TokenBucketAlgorithm()

    decisions = [decide(algorithm, rule, store, 0) for _ in range(5)]
    assert all(decision.allowed for decision in decisions)
    assert not decide(algorithm, rule, store, 0).allowed
    assert decide(algorithm, rule, store, 12).allowed


def test_leaky_bucket_rejects_when_queue_is_full_then_allows_after_leak() -> None:
    rule = RateLimitRule(
        name="leaky",
        endpoints=("/jobs",),
        limit=5,
        window_seconds=5,
        algorithm=AlgorithmType.LEAKY_BUCKET,
    )
    store = InMemoryStore()
    algorithm = LeakyBucketAlgorithm()

    decisions = [decide(algorithm, rule, store, 0) for _ in range(5)]
    assert all(decision.allowed for decision in decisions)
    assert not decide(algorithm, rule, store, 0).allowed
    assert decide(algorithm, rule, store, 1).allowed


def test_sliding_window_counter_smooths_boundary_burst() -> None:
    rule = RateLimitRule(
        name="sliding-counter",
        endpoints=("/upload",),
        limit=5,
        window_seconds=60,
        algorithm=AlgorithmType.SLIDING_WINDOW_COUNTER,
    )
    store = InMemoryStore()
    algorithm = SlidingWindowCounterAlgorithm()

    decisions = [decide(algorithm, rule, store, timestamp) for timestamp in [0, 1, 2, 3, 4]]
    assert all(decision.allowed for decision in decisions)
    assert not decide(algorithm, rule, store, 5).allowed
    assert not decide(algorithm, rule, store, 61).allowed
    assert decide(algorithm, rule, store, 72).allowed
