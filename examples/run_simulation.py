import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from rate_limiter.algorithms.fixed_window import FixedWindowAlgorithm
from rate_limiter.algorithms.leaky_bucket import LeakyBucketAlgorithm
from rate_limiter.algorithms.sliding_window_counter import SlidingWindowCounterAlgorithm
from rate_limiter.algorithms.sliding_window_log import SlidingWindowLogAlgorithm
from rate_limiter.algorithms.token_bucket import TokenBucketAlgorithm
from rate_limiter.models import AlgorithmType, RateLimitRule, RequestContext
from rate_limiter.storage import InMemoryStore


def print_decision(label: str, allowed: bool, reason: str) -> None:
    status = "ALLOW" if allowed else "REJECT"
    print(f"{label:<28} {status:<8} {reason}")


def simulate_algorithm(title: str, algorithm, rule: RateLimitRule, timestamps: list[float]) -> None:
    print()
    print("=" * 72)
    print(title)
    print("=" * 72)

    store = InMemoryStore()

    for index, timestamp in enumerate(timestamps, start=1):
        context = RequestContext(
            endpoint=rule.endpoints[0],
            timestamp=timestamp,
            user_id="u1",
            client_ip="127.0.0.1",
        )

        try:
            decision = algorithm.allow(context=context, rule=rule, store=store)
        except NotImplementedError as exc:
            print(f"Missing implementation: {exc}")
            return

        print_decision(
            label=f"request {index} at t={timestamp}",
            allowed=decision.allowed,
            reason=decision.reason,
        )


def main() -> None:
    simulate_algorithm(
        title="Fixed window: 5 requests per 60 seconds",
        algorithm=FixedWindowAlgorithm(),
        rule=RateLimitRule(
            name="login-fixed-window",
            endpoints=("/login",),
            limit=5,
            window_seconds=60,
            algorithm=AlgorithmType.FIXED_WINDOW,
        ),
        timestamps=[1, 10, 20, 30, 40, 50, 61],
    )

    simulate_algorithm(
        title="Sliding window log: 5 requests per rolling 60 seconds",
        algorithm=SlidingWindowLogAlgorithm(),
        rule=RateLimitRule(
            name="login-sliding-log",
            endpoints=("/login",),
            limit=5,
            window_seconds=60,
            algorithm=AlgorithmType.SLIDING_WINDOW_LOG,
        ),
        timestamps=[5, 10, 20, 30, 40, 50, 66],
    )

    simulate_algorithm(
        title="Token bucket: capacity 5, refills fully in 60 seconds",
        algorithm=TokenBucketAlgorithm(),
        rule=RateLimitRule(
            name="search-token-bucket",
            endpoints=("/search",),
            limit=5,
            window_seconds=60,
            algorithm=AlgorithmType.TOKEN_BUCKET,
        ),
        timestamps=[0, 0, 0, 0, 0, 0, 12],
    )

    simulate_algorithm(
        title="Sliding window counter: 5 requests per 60 seconds, smoothed boundary",
        algorithm=SlidingWindowCounterAlgorithm(),
        rule=RateLimitRule(
            name="upload-sliding-counter",
            endpoints=("/upload",),
            limit=5,
            window_seconds=60,
            algorithm=AlgorithmType.SLIDING_WINDOW_COUNTER,
        ),
        timestamps=[0, 1, 2, 3, 4, 5, 61, 72],
    )

    simulate_algorithm(
        title="Leaky bucket: capacity 5, drains fully in 5 seconds",
        algorithm=LeakyBucketAlgorithm(),
        rule=RateLimitRule(
            name="jobs-leaky-bucket",
            endpoints=("/jobs",),
            limit=5,
            window_seconds=5,
            algorithm=AlgorithmType.LEAKY_BUCKET,
        ),
        timestamps=[0, 0, 0, 0, 0, 0, 1],
    )


if __name__ == "__main__":
    main()
