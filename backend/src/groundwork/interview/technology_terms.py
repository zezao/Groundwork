"""Technology and pattern names the clarification answer may not introduce.

Canonical rule: spec §10.2. A clarification answer may name a technology or
design pattern only when it already occurs in the problem's declared facts.
This is a tier-2 lint (heuristic by nature, spec §10.10), so the list is a
maintained, versioned application configuration rather than a contract.

Terms are plain lowercase text. Matching is word-bounded and case-insensitive;
a term is allowed when the same pattern occurs in the problem's facts.
"""

from __future__ import annotations

TECHNOLOGY_TERM_SET_VERSION = "1"

TECHNOLOGY_AND_PATTERN_TERMS: tuple[str, ...] = (
    "architecture",
    "bloom filter",
    "cache",
    "caching",
    "cached",
    "cdn",
    "container",
    "content delivery network",
    "consistent hashing",
    "data warehouse",
    "database",
    "deduplication",
    "dns",
    "docker",
    "event bus",
    "eventual consistency",
    "hash ring",
    "index",
    "indexing",
    "kafka",
    "kubernetes",
    "leader election",
    "load balancer",
    "load balancing",
    "lru",
    "machine learning",
    "memcached",
    "message queue",
    "microservice",
    "mongodb",
    "mysql",
    "nosql",
    "object storage",
    "partition",
    "partitioning",
    "postgres",
    "postgresql",
    "pub/sub",
    "queue",
    "rabbitmq",
    "rate limit",
    "rate limiting",
    "redis",
    "replica",
    "replication",
    "reverse proxy",
    "serverless",
    "shard",
    "sharding",
    "sql",
    "storage",
    "stream processing",
    "analytics pipeline",
    "301",
    "302",
    "307",
    "308",
)
