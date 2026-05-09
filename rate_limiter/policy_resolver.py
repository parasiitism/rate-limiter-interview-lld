from rate_limiter.models import RateLimitRule, RequestContext


class PolicyResolver:
    """Finds every rule that applies to a request endpoint."""

    def __init__(self, rules: list[RateLimitRule]) -> None:
        self._rules = tuple(rules)

    def resolve(self, context: RequestContext) -> list[RateLimitRule]:
        return [rule for rule in self._rules if rule.applies_to(context.endpoint)]

