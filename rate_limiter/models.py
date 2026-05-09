from dataclasses import dataclass
from enum import Enum


class AlgorithmType(str, Enum):
    FIXED_WINDOW = "fixed_window"
    SLIDING_WINDOW_LOG = "sliding_window_log"
    SLIDING_WINDOW_COUNTER = "sliding_window_counter"
    TOKEN_BUCKET = "token_bucket"
    LEAKY_BUCKET = "leaky_bucket"


class ScopeType(str, Enum):
    USER = "user"
    IP = "ip"
    GLOBAL = "global"


@dataclass(frozen=True)
class RequestContext:
    endpoint: str
    timestamp: float
    user_id: str | None = None
    client_ip: str | None = None


@dataclass(frozen=True)
class RateLimitDecision:
    allowed: bool
    reason: str
    rule_name: str | None = None
    retry_after_seconds: int | None = None

    @classmethod
    def allow(cls, rule_name: str | None = None) -> "RateLimitDecision":
        return cls(allowed=True, reason="allowed", rule_name=rule_name)

    @classmethod
    def reject(
        cls,
        rule_name: str,
        reason: str = "rate limit exceeded",
        retry_after_seconds: int | None = None,
    ) -> "RateLimitDecision":
        return cls(
            allowed=False,
            reason=reason,
            rule_name=rule_name,
            retry_after_seconds=retry_after_seconds,
        )


@dataclass(frozen=True)
class RateLimitRule:
    name: str
    endpoints: tuple[str, ...]
    limit: int
    window_seconds: int
    algorithm: AlgorithmType
    scope: ScopeType = ScopeType.USER
    group_key: str | None = None

    def applies_to(self, endpoint: str) -> bool:
        return endpoint in self.endpoints

    def bucket_key(self, context: RequestContext) -> str:
        logical_api = self.group_key or context.endpoint

        if self.scope == ScopeType.USER:
            principal = context.user_id or "anonymous"
        elif self.scope == ScopeType.IP:
            principal = context.client_ip or "unknown-ip"
        else:
            principal = "global"

        return (
            f"rate_limit:{self.name}:{self.algorithm.value}:"
            f"{logical_api}:{self.scope.value}:{principal}:{self.window_seconds}"
        )

