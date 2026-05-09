# Multi API Rate Limiter LLD

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/FastAPI-Rate%20Limiter-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Design-HLD%20%2B%20LLD-7C3AED?style=for-the-badge" alt="HLD LLD" />
  <img src="https://img.shields.io/badge/Algorithms-5%20Strategies-F97316?style=for-the-badge" alt="Algorithms" />
  <img src="https://img.shields.io/badge/Tests-8%20Passing-16A34A?style=for-the-badge" alt="Tests" />
</p>

This repository contains my interview-level implementation of a flexible rate limiting library using Python and FastAPI.

The goal is to show clean HLD, LLD, SOLID design, multiple rate limiting algorithms, combined API limits, thread safety, and testable behavior. I intentionally kept it small enough to explain in a one-hour system design plus coding interview.

## Problem Statement

Design a rate limiting library that can support:

- Different limits for different APIs.
- Multiple limits for the same API.
- Combined limits across a group of APIs.
- Pluggable algorithms such as fixed window, sliding window, token bucket, and leaky bucket.
- Thread-safe and low-latency decisions.

Example rules:

```text
/login                 -> 5 requests per minute
/search                -> 10 requests per minute
/search                -> 500 requests per day
/upload                -> 20 requests per minute
/download              -> 30 requests per minute
/upload + /download    -> 50 requests per hour combined
```

The most important rule:

```text
A request is allowed only if every applicable rule passes.
```

## High Level Design

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Inter, Segoe UI, Arial", "primaryTextColor": "#0f172a", "lineColor": "#475569"}}}%%
flowchart LR
    A["Client Request"] --> B["FastAPI App"]
    B --> C["RateLimitMiddleware"]
    C --> D["RequestContext"]
    D --> E["RateLimiter"]
    E --> F["PolicyResolver"]
    F --> G["Applicable RateLimitRule list"]
    G --> H["Algorithm Strategy"]
    H --> I["InMemoryStore"]
    I --> J{"All rules pass?"}
    J -- "Yes" --> K["API Handler"]
    J -- "No" --> L["429 Too Many Requests"]
    classDef client fill:#dbeafe,stroke:#2563eb,color:#1e3a8a,stroke-width:2px
    classDef framework fill:#ccfbf1,stroke:#0f766e,color:#134e4a,stroke-width:2px
    classDef core fill:#ede9fe,stroke:#7c3aed,color:#4c1d95,stroke-width:2px
    classDef decision fill:#fef3c7,stroke:#d97706,color:#78350f,stroke-width:2px
    classDef success fill:#dcfce7,stroke:#16a34a,color:#14532d,stroke-width:2px
    classDef reject fill:#fee2e2,stroke:#dc2626,color:#7f1d1d,stroke-width:2px
    class A client
    class B,C framework
    class D,E,F,G,H,I core
    class J decision
    class K success
    class L reject
```

Rate limiting sits in middleware, before the request reaches the actual API handler.

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Inter, Segoe UI, Arial", "actorBkg": "#dbeafe", "actorBorder": "#2563eb", "actorTextColor": "#1e3a8a", "activationBkgColor": "#ede9fe", "activationBorderColor": "#7c3aed", "noteBkgColor": "#fef3c7", "noteTextColor": "#78350f", "sequenceNumberColor": "#475569"}}}%%
sequenceDiagram
    participant Client
    participant Middleware as RateLimitMiddleware
    participant Limiter as RateLimiter
    participant Resolver as PolicyResolver
    participant Algo as Algorithm Strategy
    participant API as API Handler

    Client->>Middleware: HTTP request
    Middleware->>Limiter: RequestContext
    Limiter->>Resolver: Resolve rules for endpoint
    Resolver-->>Limiter: Matching rules
    loop For every matching rule
        Limiter->>Algo: allow(context, rule, store)
        Algo-->>Limiter: RateLimitDecision
    end
    alt All rules pass
        Middleware->>API: Continue request
        API-->>Client: 200 response
    else Any rule fails
        Middleware-->>Client: 429 response
    end
```

## Project Structure

```text
rate-limiter-interview-lld-extracted/
|
|-- main.py
|-- requirements.txt
|-- README.md
|
|-- rate_limiter/
|   |-- models.py
|   |-- storage.py
|   |-- policy_resolver.py
|   |-- limiter.py
|   |-- middleware.py
|   |
|   `-- algorithms/
|       |-- base.py
|       |-- fixed_window.py
|       |-- sliding_window_log.py
|       |-- sliding_window_counter.py
|       |-- token_bucket.py
|       `-- leaky_bucket.py
|
|-- examples/
|   `-- run_simulation.py
|
`-- tests/
    |-- test_algorithm_expected_behaviors.py
    |-- test_limiter_atomicity.py
    `-- test_policy_resolver.py
```

## Important Components

### `RequestContext`

Represents the current request.

```text
endpoint   -> Which API is being called
timestamp  -> Request time
user_id    -> User-based limiting
client_ip  -> IP-based limiting
```

### `RateLimitRule`

Represents one rate limiting rule.

```text
name            -> Human readable rule name
endpoints       -> APIs this rule applies to
limit           -> Maximum allowed requests or bucket capacity
window_seconds  -> Time window
algorithm       -> Algorithm strategy
scope           -> USER, IP, or GLOBAL
group_key       -> Shared bucket for combined limits
```

### `PolicyResolver`

Finds all rules that apply to the current endpoint.

Example:

```text
/upload request
  -> upload-per-minute rule
  -> upload-download-combined-per-hour rule
```

### `RateLimiter`

Coordinates the decision.

```text
1. Resolve all rules for the endpoint.
2. Run each rule through its algorithm.
3. If any rule rejects, reject the full request.
4. If all rules pass, allow the request.
```

The in-memory implementation uses a snapshot and rollback so that if an earlier rule increments a bucket but a later rule rejects, the earlier increment is undone. This keeps multi-rule decisions all-or-nothing.

### `InMemoryStore`

Simple thread-safe dictionary store.

For this interview version:

```text
dict + RLock
```

For production, this boundary can be replaced with:

```text
Redis + Lua script
```

## SOLID Design

| Principle | How it is applied |
|---|---|
| Single Responsibility | Middleware, limiter, resolver, storage, and algorithms each have one job. |
| Open Closed | New algorithms can be added without changing the core limiter flow. |
| Liskov Substitution | Every algorithm implements the same `RateLimitAlgorithm` interface. |
| Interface Segregation | Storage and algorithm responsibilities are separate. |
| Dependency Inversion | `RateLimiter` depends on algorithm and storage abstractions, not concrete business logic. |

## Algorithm 1: Fixed Window Counter

### Idea

Divide time into fixed windows and count requests inside the current window.

Example:

```text
Limit = 5 requests per 60 seconds
Window 1 = 00s to 59s
Window 2 = 60s to 119s
```

### Visual Flow

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Inter, Segoe UI, Arial", "primaryTextColor": "#0f172a", "lineColor": "#475569"}}}%%
flowchart TD
    A["Request arrives"] --> B["Find fixed window id"]
    B --> C["Read count for this window"]
    C --> D{"count < limit?"}
    D -- "Yes" --> E["Increment count"]
    E --> F["Allow"]
    D -- "No" --> G["Reject"]
    classDef input fill:#dbeafe,stroke:#2563eb,color:#1e3a8a,stroke-width:2px
    classDef work fill:#e0f2fe,stroke:#0284c7,color:#0c4a6e,stroke-width:2px
    classDef decision fill:#fef3c7,stroke:#d97706,color:#78350f,stroke-width:2px
    classDef success fill:#dcfce7,stroke:#16a34a,color:#14532d,stroke-width:2px
    classDef reject fill:#fee2e2,stroke:#dc2626,color:#7f1d1d,stroke-width:2px
    class A input
    class B,C,E work
    class D decision
    class F success
    class G reject
```

### Simulation

| Time | Count Before | Decision | Count After |
|---:|---:|---|---:|
| 1s | 0 | Allow | 1 |
| 10s | 1 | Allow | 2 |
| 20s | 2 | Allow | 3 |
| 30s | 3 | Allow | 4 |
| 40s | 4 | Allow | 5 |
| 50s | 5 | Reject | 5 |
| 61s | 0 in new window | Allow | 1 |

### Boundary Problem

Fixed window is simple, but it can allow bursts near boundaries.

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Inter, Segoe UI, Arial", "primaryColor": "#dbeafe", "primaryBorderColor": "#2563eb", "primaryTextColor": "#1e3a8a", "secondaryColor": "#fef3c7", "tertiaryColor": "#fee2e2", "lineColor": "#475569"}}}%%
timeline
    title Fixed Window Boundary Burst
    58s : 5 requests allowed
    60s : new window starts
    61s : 5 more requests allowed
```

In this case, 10 requests happen in about 3 seconds even though the rule says 5 per minute.

### Complexity

```text
Time: O(1)
Space: O(number of active windows)
```

### Best For

```text
Simple limits, low-scale APIs, interview baseline implementation.
```

## Algorithm 2: Sliding Window Log

### Idea

Store timestamps of allowed requests. For every new request, remove timestamps that are outside the rolling window.

Example:

```text
Limit = 5 requests per rolling 60 seconds
Current time = 66s
Window start = 6s
Only timestamps greater than 6s are counted
```

### Visual Flow

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Inter, Segoe UI, Arial", "primaryTextColor": "#0f172a", "lineColor": "#475569"}}}%%
flowchart TD
    A["Request arrives"] --> B["window_start = now - window_seconds"]
    B --> C["Remove expired timestamps"]
    C --> D["Count remaining timestamps"]
    D --> E{"count < limit?"}
    E -- "Yes" --> F["Append current timestamp"]
    F --> G["Allow"]
    E -- "No" --> H["Reject"]
    classDef input fill:#dbeafe,stroke:#2563eb,color:#1e3a8a,stroke-width:2px
    classDef window fill:#ecfeff,stroke:#0891b2,color:#164e63,stroke-width:2px
    classDef decision fill:#fef3c7,stroke:#d97706,color:#78350f,stroke-width:2px
    classDef success fill:#dcfce7,stroke:#16a34a,color:#14532d,stroke-width:2px
    classDef reject fill:#fee2e2,stroke:#dc2626,color:#7f1d1d,stroke-width:2px
    class A input
    class B,C,D,F window
    class E decision
    class G success
    class H reject
```

### Simulation

Rule:

```text
5 requests per rolling 60 seconds
```

| Time | Active Logs Before Decision | Decision |
|---:|---|---|
| 5s | [] | Allow |
| 10s | [5] | Allow |
| 20s | [5, 10] | Allow |
| 30s | [5, 10, 20] | Allow |
| 40s | [5, 10, 20, 30] | Allow |
| 50s | [5, 10, 20, 30, 40] | Reject |
| 66s | [10, 20, 30, 40] | Allow |

At 66 seconds, the request at 5 seconds expired because it is outside the last 60 seconds.

### Complexity

```text
Time: O(k), where k is number of timestamps in the window
Space: O(k)
```

### Best For

```text
Login, OTP, password reset, payment attempts, security-sensitive APIs.
```

## Algorithm 3: Sliding Window Counter

### Idea

This is a memory-efficient approximation of the sliding window log.

Instead of storing every timestamp, it stores:

```text
previous_window_count
current_window_count
elapsed time in current window
```

Formula:

```text
estimated_count =
    previous_count * remaining_window_ratio + current_count
```

### Visual Flow

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Inter, Segoe UI, Arial", "primaryTextColor": "#0f172a", "lineColor": "#475569"}}}%%
flowchart TD
    A["Request arrives"] --> B["Find current window"]
    B --> C["Normalize previous and current counts"]
    C --> D["Calculate remaining window ratio"]
    D --> E["Estimate rolling count"]
    E --> F{"estimated_count + 1 <= limit?"}
    F -- "Yes" --> G["Increment current count"]
    G --> H["Allow"]
    F -- "No" --> I["Reject"]
    classDef input fill:#dbeafe,stroke:#2563eb,color:#1e3a8a,stroke-width:2px
    classDef counter fill:#f0fdf4,stroke:#16a34a,color:#14532d,stroke-width:2px
    classDef estimate fill:#ede9fe,stroke:#7c3aed,color:#4c1d95,stroke-width:2px
    classDef decision fill:#fef3c7,stroke:#d97706,color:#78350f,stroke-width:2px
    classDef success fill:#dcfce7,stroke:#16a34a,color:#14532d,stroke-width:2px
    classDef reject fill:#fee2e2,stroke:#dc2626,color:#7f1d1d,stroke-width:2px
    class A input
    class B,C,D,G counter
    class E estimate
    class F decision
    class H success
    class I reject
```

### Example Calculation

```text
Limit = 100 requests per minute
Previous window count = 80
Current window count = 30
Elapsed in current window = 15 seconds
Remaining ratio = 45 / 60 = 0.75
```

Estimated count:

```text
80 * 0.75 + 30 = 90
```

The next request is allowed because:

```text
90 + 1 <= 100
```

### Simulation

Rule:

```text
5 requests per 60 seconds
```

| Time | Explanation | Decision |
|---:|---|---|
| 0s | current count becomes 1 | Allow |
| 1s | current count becomes 2 | Allow |
| 2s | current count becomes 3 | Allow |
| 3s | current count becomes 4 | Allow |
| 4s | current count becomes 5 | Allow |
| 5s | current window already full | Reject |
| 61s | previous window still contributes high weight | Reject |
| 72s | previous window weight has reduced enough | Allow |

### Why It Is Useful

It reduces the fixed-window boundary burst problem without storing every timestamp.

### Complexity

```text
Time: O(1)
Space: O(1) per bucket
```

### Best For

```text
High-traffic APIs where exact logs are too expensive but smoother limits are needed.
```

## Algorithm 4: Token Bucket

### Idea

Imagine a bucket filled with tokens.

```text
Each request consumes 1 token.
Tokens refill over time.
If there is no token, reject.
```

In this project:

```text
rule.limit = bucket capacity
rule.window_seconds = time needed to refill the full bucket
refill_rate = limit / window_seconds
```

### Visual Flow

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Inter, Segoe UI, Arial", "primaryTextColor": "#0f172a", "lineColor": "#475569"}}}%%
flowchart TD
    A["Request arrives"] --> B["Calculate elapsed time"]
    B --> C["Refill tokens based on elapsed time"]
    C --> D{"tokens >= 1?"}
    D -- "Yes" --> E["Consume 1 token"]
    E --> F["Allow"]
    D -- "No" --> G["Reject"]
    classDef input fill:#dbeafe,stroke:#2563eb,color:#1e3a8a,stroke-width:2px
    classDef token fill:#ffedd5,stroke:#f97316,color:#7c2d12,stroke-width:2px
    classDef decision fill:#fef3c7,stroke:#d97706,color:#78350f,stroke-width:2px
    classDef success fill:#dcfce7,stroke:#16a34a,color:#14532d,stroke-width:2px
    classDef reject fill:#fee2e2,stroke:#dc2626,color:#7f1d1d,stroke-width:2px
    class A input
    class B,C,E token
    class D decision
    class F success
    class G reject
```

### Simulation

Rule:

```text
capacity = 5 tokens
refill window = 60 seconds
refill rate = 5 / 60 tokens per second
```

| Time | Tokens Before | Decision | Tokens After |
|---:|---:|---|---:|
| 0s | 5 | Allow | 4 |
| 0s | 4 | Allow | 3 |
| 0s | 3 | Allow | 2 |
| 0s | 2 | Allow | 1 |
| 0s | 1 | Allow | 0 |
| 0s | 0 | Reject | 0 |
| 12s | 1 token refilled | Allow | 0 |

### Why It Is Useful

Token bucket allows short bursts while still controlling the average request rate.

### Complexity

```text
Time: O(1)
Space: O(1) per bucket
```

### Best For

```text
Search APIs, public APIs, read-heavy endpoints, external API quota protection.
```

## Algorithm 5: Leaky Bucket

### Idea

Imagine requests entering a queue. The queue drains at a constant rate.

```text
If the queue has space, accept the request.
If the queue is full, reject.
```

In this project:

```text
rule.limit = queue capacity
rule.window_seconds = time needed to drain the full queue
leak_rate = limit / window_seconds
```

### Visual Flow

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Inter, Segoe UI, Arial", "primaryTextColor": "#0f172a", "lineColor": "#475569"}}}%%
flowchart TD
    A["Request burst"] --> B["Drain queue based on elapsed time"]
    B --> C{"queue_size < capacity?"}
    C -- "Yes" --> D["Add request to queue"]
    D --> E["Allow"]
    C -- "No" --> F["Reject"]
    classDef input fill:#dbeafe,stroke:#2563eb,color:#1e3a8a,stroke-width:2px
    classDef queue fill:#fce7f3,stroke:#db2777,color:#831843,stroke-width:2px
    classDef decision fill:#fef3c7,stroke:#d97706,color:#78350f,stroke-width:2px
    classDef success fill:#dcfce7,stroke:#16a34a,color:#14532d,stroke-width:2px
    classDef reject fill:#fee2e2,stroke:#dc2626,color:#7f1d1d,stroke-width:2px
    class A input
    class B,D queue
    class C decision
    class E success
    class F reject
```

### Simulation

Rule:

```text
capacity = 5
drain window = 5 seconds
leak rate = 1 request per second
```

| Time | Queue Before | Decision | Queue After |
|---:|---:|---|---:|
| 0s | 0 | Allow | 1 |
| 0s | 1 | Allow | 2 |
| 0s | 2 | Allow | 3 |
| 0s | 3 | Allow | 4 |
| 0s | 4 | Allow | 5 |
| 0s | 5 | Reject | 5 |
| 1s | 4 after leak | Allow | 5 |

### Token Bucket vs Leaky Bucket

| Token Bucket | Leaky Bucket |
|---|---|
| Allows controlled bursts | Smooths traffic |
| Request needs a token | Request needs queue space |
| Good for client-facing APIs | Good for downstream protection |
| Controls average rate | Controls output rate |

### Complexity

```text
Time: O(1)
Space: O(1) per bucket
```

### Best For

```text
Background jobs, payment processing, third-party API calls, downstream service protection.
```

## Combined API Limit

Combined limits are handled using `group_key`.

Example:

```text
/upload + /download -> 50 requests per hour
```

Both endpoints share the same logical bucket:

```text
group_key = "upload_download_group"
```

### Visual

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Inter, Segoe UI, Arial", "primaryTextColor": "#0f172a", "lineColor": "#475569"}}}%%
flowchart TD
    A["/upload request"] --> B["Check /upload specific rule"]
    A --> C["Check upload_download_group rule"]
    D["/download request"] --> E["Check /download specific rule"]
    D --> C
    B --> F{"All applicable rules pass?"}
    C --> F
    E --> F
    F -- "Yes" --> G["Allow"]
    F -- "No" --> H["Reject"]
    classDef endpoint fill:#dbeafe,stroke:#2563eb,color:#1e3a8a,stroke-width:2px
    classDef specific fill:#ecfeff,stroke:#0891b2,color:#164e63,stroke-width:2px
    classDef group fill:#ede9fe,stroke:#7c3aed,color:#4c1d95,stroke-width:2px
    classDef decision fill:#fef3c7,stroke:#d97706,color:#78350f,stroke-width:2px
    classDef success fill:#dcfce7,stroke:#16a34a,color:#14532d,stroke-width:2px
    classDef reject fill:#fee2e2,stroke:#dc2626,color:#7f1d1d,stroke-width:2px
    class A,D endpoint
    class B,E specific
    class C group
    class F decision
    class G success
    class H reject
```

### Simulation

Rules:

```text
/upload              -> 20 requests per minute
/download            -> 30 requests per minute
/upload + /download  -> 50 requests per hour combined
```

| Request Pattern | Combined Count | Result |
|---|---:|---|
| 20 uploads | 20 | Allowed |
| 30 downloads | 50 | Allowed |
| 1 more upload | 50 | Rejected |
| 1 more download | 50 | Rejected |

The endpoint-specific rule may pass, but the combined group rule can still reject the request.

## Decision Atomicity

Multiple rules can apply to the same request. For example:

```text
/upload request
  -> /upload per-minute rule
  -> /upload + /download hourly rule
```

The decision must be atomic:

```text
If rule 1 passes but rule 2 fails, rule 1's counter must not be permanently incremented.
```

This project handles that in the in-memory version by taking a store snapshot before running all rules and restoring it if any rule rejects.

In production, I would implement the same idea with Redis Lua scripts so check-and-update happens atomically in Redis.

## FastAPI Integration

`main.py` only wires the application.

```python
app = FastAPI(title="Interview Rate Limiter LLD")

app.add_middleware(
    RateLimitMiddleware,
    limiter=build_rate_limiter(),
    exempt_paths={"/health", "/docs", "/openapi.json", "/redoc"},
)
```

Business logic does not live in the routes.

The route handler only runs if the middleware allows the request.

## Run Locally

```powershell
cd "C:\Users\hp\OneDrive\Desktop\rate-limiter-interview-lld-extracted"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn main:app --reload
```

Open:

```text
http://127.0.0.1:8000/docs
```

## Run Tests

```powershell
python -m pytest -q
```

Current expected result:

```text
8 passed
```

## Run Simulation

```powershell
python examples/run_simulation.py
```

The simulation prints request-by-request decisions for:

- Fixed window
- Sliding window log
- Token bucket
- Sliding window counter
- Leaky bucket

## API Examples

```powershell
curl -H "X-User-Id: u1" http://127.0.0.1:8000/health
curl -H "X-User-Id: u1" -X POST http://127.0.0.1:8000/login
curl -H "X-User-Id: u1" http://127.0.0.1:8000/search
curl -H "X-User-Id: u1" -X POST http://127.0.0.1:8000/upload
curl -H "X-User-Id: u1" http://127.0.0.1:8000/download
```

## Interview Explanation

This is how I would explain the design:

```text
I designed the rate limiter as a reusable library instead of putting logic inside routes.
FastAPI middleware converts the HTTP request into a RequestContext. The RateLimiter asks
PolicyResolver for every rule that applies to the endpoint. Each rule chooses an algorithm
strategy, such as fixed window, sliding window, token bucket, or leaky bucket.

A request is allowed only if all applicable rules pass. Combined limits are supported by
using a shared group_key, so multiple endpoints can point to the same logical bucket.

For this interview implementation, I used an in-memory thread-safe store with a reentrant
lock and rollback for multi-rule atomicity. In production, I would replace this store with
Redis and Lua scripts so the same check-and-update logic is atomic across multiple app
instances.
```

## Algorithm Selection Guide

| Use Case | Best Algorithm |
|---|---|
| Simple API quota | Fixed window |
| Login or OTP protection | Sliding window log |
| High-scale rolling limit | Sliding window counter |
| Public API with controlled bursts | Token bucket |
| Smoothing downstream traffic | Leaky bucket |

## Future Improvements

- Add Redis-backed storage.
- Add distributed atomic updates using Lua scripts.
- Add per-route configuration from YAML or database.
- Add admin endpoint to inspect current buckets.
- Add metrics for allowed, rejected, and retry-after counts.
