from fastapi import FastAPI

from rate_limiter.algorithms.fixed_window import FixedWindowAlgorithm
from rate_limiter.algorithms.leaky_bucket import LeakyBucketAlgorithm
from rate_limiter.algorithms.sliding_window_counter import SlidingWindowCounterAlgorithm
from rate_limiter.algorithms.sliding_window_log import SlidingWindowLogAlgorithm
from rate_limiter.algorithms.token_bucket import TokenBucketAlgorithm
from rate_limiter.limiter import RateLimiter
from rate_limiter.middleware import RateLimitMiddleware
from rate_limiter.models import AlgorithmType, RateLimitRule
from rate_limiter.policy_resolver import PolicyResolver
from rate_limiter.storage import InMemoryStore


def build_sample_rules() -> list[RateLimitRule]:
    return [
        RateLimitRule(
            name="login-per-minute",
            endpoints=("/login",),
            limit=5,
            window_seconds=60,
            algorithm=AlgorithmType.SLIDING_WINDOW_LOG,
        ),
        RateLimitRule(
            name="search-per-minute",
            endpoints=("/search",),
            limit=10,
            window_seconds=60,
            algorithm=AlgorithmType.TOKEN_BUCKET,
        ),
        RateLimitRule(
            name="search-per-day",
            endpoints=("/search",),
            limit=500,
            window_seconds=24 * 60 * 60,
            algorithm=AlgorithmType.FIXED_WINDOW,
        ),
        RateLimitRule(
            name="upload-per-minute",
            endpoints=("/upload",),
            limit=20,
            window_seconds=60,
            algorithm=AlgorithmType.SLIDING_WINDOW_COUNTER,
        ),
        RateLimitRule(
            name="download-per-minute",
            endpoints=("/download",),
            limit=30,
            window_seconds=60,
            algorithm=AlgorithmType.SLIDING_WINDOW_COUNTER,
        ),
        RateLimitRule(
            name="upload-download-combined-per-hour",
            endpoints=("/upload", "/download"),
            limit=50,
            window_seconds=60 * 60,
            algorithm=AlgorithmType.SLIDING_WINDOW_LOG,
            group_key="upload_download_group",
        ),
    ]


def build_rate_limiter() -> RateLimiter:
    algorithms = {
        AlgorithmType.FIXED_WINDOW: FixedWindowAlgorithm(),
        AlgorithmType.SLIDING_WINDOW_LOG: SlidingWindowLogAlgorithm(),
        AlgorithmType.SLIDING_WINDOW_COUNTER: SlidingWindowCounterAlgorithm(),
        AlgorithmType.TOKEN_BUCKET: TokenBucketAlgorithm(),
        AlgorithmType.LEAKY_BUCKET: LeakyBucketAlgorithm(),
    }

    return RateLimiter(
        policy_resolver=PolicyResolver(build_sample_rules()),
        store=InMemoryStore(),
        algorithms=algorithms,
    )


app = FastAPI(title="Interview Rate Limiter LLD")

app.add_middleware(
    RateLimitMiddleware,
    limiter=build_rate_limiter(),
    exempt_paths={"/health", "/docs", "/openapi.json", "/redoc"},
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/login")
def login() -> dict[str, str]:
    return {"message": "login accepted"}


@app.get("/search")
def search() -> dict[str, str]:
    return {"message": "search accepted"}


@app.post("/upload")
def upload() -> dict[str, str]:
    return {"message": "upload accepted"}


@app.get("/download")
def download() -> dict[str, str]:
    return {"message": "download accepted"}

