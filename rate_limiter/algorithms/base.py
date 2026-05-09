from abc import ABC, abstractmethod

from rate_limiter.models import RateLimitDecision, RateLimitRule, RequestContext
from rate_limiter.storage import InMemoryStore


class RateLimitAlgorithm(ABC):
    @abstractmethod
    def allow(
        self,
        context: RequestContext,
        rule: RateLimitRule,
        store: InMemoryStore,
    ) -> RateLimitDecision:
        """Return allow/reject and update storage atomically when allowed."""

