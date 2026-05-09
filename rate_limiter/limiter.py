from rate_limiter.algorithms.base import RateLimitAlgorithm
from rate_limiter.models import AlgorithmType, RateLimitDecision, RequestContext
from rate_limiter.policy_resolver import PolicyResolver
from rate_limiter.storage import InMemoryStore


class RateLimiter:
    """Coordinates policy resolution and algorithm execution."""

    def __init__(
        self,
        policy_resolver: PolicyResolver,
        store: InMemoryStore,
        algorithms: dict[AlgorithmType, RateLimitAlgorithm],
    ) -> None:
        self._policy_resolver = policy_resolver
        self._store = store
        self._algorithms = algorithms

    def is_allowed(self, context: RequestContext) -> RateLimitDecision:
        rules = self._policy_resolver.resolve(context)

        with self._store.atomic():
            snapshot = self._store.snapshot()

            for rule in rules:
                algorithm = self._algorithms[rule.algorithm]
                decision = algorithm.allow(context=context, rule=rule, store=self._store)
                if not decision.allowed:
                    self._store.restore(snapshot)
                    return decision

        return RateLimitDecision.allow()
