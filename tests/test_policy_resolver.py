from rate_limiter.models import AlgorithmType, RateLimitRule, RequestContext
from rate_limiter.policy_resolver import PolicyResolver


def test_resolver_returns_endpoint_specific_and_combined_rules() -> None:
    rules = [
        RateLimitRule(
            name="upload-only",
            endpoints=("/upload",),
            limit=20,
            window_seconds=60,
            algorithm=AlgorithmType.FIXED_WINDOW,
        ),
        RateLimitRule(
            name="upload-download-combined",
            endpoints=("/upload", "/download"),
            limit=50,
            window_seconds=3600,
            algorithm=AlgorithmType.SLIDING_WINDOW_LOG,
            group_key="upload_download",
        ),
    ]

    context = RequestContext(endpoint="/upload", timestamp=0, user_id="u1")
    resolved = PolicyResolver(rules).resolve(context)

    assert [rule.name for rule in resolved] == [
        "upload-only",
        "upload-download-combined",
    ]


def test_combined_rule_uses_same_bucket_for_upload_and_download() -> None:
    rule = RateLimitRule(
        name="upload-download-combined",
        endpoints=("/upload", "/download"),
        limit=50,
        window_seconds=3600,
        algorithm=AlgorithmType.SLIDING_WINDOW_LOG,
        group_key="upload_download",
    )

    upload_context = RequestContext(endpoint="/upload", timestamp=0, user_id="u1")
    download_context = RequestContext(endpoint="/download", timestamp=0, user_id="u1")

    assert rule.bucket_key(upload_context) == rule.bucket_key(download_context)

