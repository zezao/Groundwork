#!/usr/bin/env python3
"""Seed a disposable data directory for the README media capture.

This is development tooling, not product code. It drives the real catalog,
session, artifact, graph, Deep Dive, and evaluation APIs against a throwaway
SQLite database. The only substituted piece is the LLM transport: a deterministic
fixture transport stands in for the provider so captures never touch a real key
or the network (spec §15).

Usage:
    uv run python scripts/readme_media_seed.py --workdir .readme-media

The script writes ``<workdir>/seed.json`` with the session IDs the capture
script needs, and stores the database under ``<workdir>/data``.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import shutil
import sqlite3
import uuid
from itertools import count
from pathlib import Path
from typing import Any

import httpx
from alembic import command
from alembic.config import Config

REPO_ROOT = Path(__file__).resolve().parents[1]

# The three candidate-authored designs. All three are legitimate URL Shortener
# architectures; they differ in topology, roles, protocols, and edge semantics.
ARCHITECTURES: dict[str, dict[str, Any]] = {
    "minimal": {
        "nodes": [
            {
                "id": "browser",
                "role": "client",
                "label": "Browser",
                "subtitle": "Anonymous visitor",
                "annotations": ["No account or login in V1."],
            },
            {
                "id": "short_api",
                "role": "service",
                "label": "Short Link API",
                "technology": "FastAPI",
                "subtitle": "2 replicas · stateless",
                "annotations": ["POST /links creates a code; GET /{code} redirects."],
            },
            {
                "id": "link_store",
                "role": "database",
                "label": "Link Store",
                "technology": "PostgreSQL",
                "subtitle": "Primary + read replica",
                "annotations": ["code is the unique primary key."],
            },
        ],
        "edges": [
            {
                "id": "browser_api",
                "source_node_id": "browser",
                "target_node_id": "short_api",
                "label": "POST /links · GET /{code}",
                "protocol": {"kind": "http_rest"},
                "interaction_pattern": "synchronous",
                "purpose": "Create a short link or follow one back to the original URL.",
            },
            {
                "id": "api_store",
                "source_node_id": "short_api",
                "target_node_id": "link_store",
                "label": "code lookup",
                "protocol": {"kind": "sql"},
                "interaction_pattern": "synchronous",
                "purpose": "Resolve the code on every redirect.",
            },
        ],
        "positions": {
            "browser": {"x": 40, "y": 160},
            "short_api": {"x": 330, "y": 160},
            "link_store": {"x": 620, "y": 160},
        },
    },
    "read-optimized": {
        "nodes": [
            {
                "id": "client",
                "role": "client",
                "label": "Web & Mobile Client",
                "subtitle": "Anonymous visitors",
                "annotations": ["No login; creation and redirect are public."],
            },
            {
                "id": "edge_cache",
                "role": "cdn",
                "label": "Edge Cache",
                "technology": "CDN POP",
                "subtitle": "Global · short TTL",
                "annotations": [
                    "Serves hot codes before origin.",
                    "TTL 60s with stale-while-revalidate.",
                ],
            },
            {
                "id": "redirect_api",
                "role": "service",
                "label": "Redirect API",
                "technology": "Go",
                "subtitle": "4 replicas · stateless",
                "annotations": ["Coalesces cache misses per code."],
            },
            {
                "id": "hot_cache",
                "role": "cache",
                "label": "Hot Code Cache",
                "technology": "Redis",
                "subtitle": "3 nodes · replicated",
                "annotations": ["Redis Cluster keyed by short code."],
            },
            {
                "id": "link_store",
                "role": "database",
                "label": "Link Store",
                "technology": "PostgreSQL",
                "subtitle": "Primary + 2 read replicas",
                "annotations": [
                    "Unique code primary key; no analytics writes on the redirect path."
                ],
            },
            {
                "id": "click_queue",
                "role": "message_queue",
                "label": "Click Events Queue",
                "technology": "Kafka",
                "subtitle": "6 partitions · RF=3",
                "annotations": ["Buffers click events away from the redirect critical path."],
            },
            {
                "id": "analytics_worker",
                "role": "worker",
                "label": "Analytics Worker",
                "technology": "Go consumers",
                "subtitle": "Autoscaled · lag SLO 5m",
                "annotations": ["Aggregates events into per-day counters."],
            },
            {
                "id": "click_store",
                "role": "database",
                "label": "Click Aggregates",
                "technology": "ClickHouse",
                "subtitle": "Columnar · append-only",
                "annotations": ["Stores (code, day) aggregates and total counts."],
            },
        ],
        "edges": [
            {
                "id": "client_edge",
                "source_node_id": "client",
                "target_node_id": "edge_cache",
                "label": "GET /{code}",
                "protocol": {"kind": "http_rest"},
                "interaction_pattern": "synchronous",
                "purpose": "Resolve a code at the nearest POP.",
            },
            {
                "id": "edge_api",
                "source_node_id": "edge_cache",
                "target_node_id": "redirect_api",
                "label": "cache miss · origin fetch",
                "protocol": {"kind": "http_rest"},
                "interaction_pattern": "synchronous",
                "purpose": "Fetch a cold or expired code from the origin.",
            },
            {
                "id": "api_cache",
                "source_node_id": "redirect_api",
                "target_node_id": "hot_cache",
                "label": "GET code",
                "protocol": {"kind": "redis"},
                "interaction_pattern": "synchronous",
                "purpose": "Serve hot codes without touching the link store.",
            },
            {
                "id": "api_store",
                "source_node_id": "redirect_api",
                "target_node_id": "link_store",
                "label": "code lookup on miss",
                "protocol": {"kind": "sql"},
                "interaction_pattern": "synchronous",
                "purpose": "Resolve codes that are not cached.",
            },
            {
                "id": "api_queue",
                "source_node_id": "redirect_api",
                "target_node_id": "click_queue",
                "label": "publish click event",
                "protocol": {"kind": "kafka"},
                "interaction_pattern": "asynchronous",
                "purpose": "Record a click without adding redirect latency.",
            },
            {
                "id": "queue_worker",
                "source_node_id": "click_queue",
                "target_node_id": "analytics_worker",
                "label": "consume events",
                "protocol": {"kind": "kafka"},
                "interaction_pattern": "asynchronous",
                "purpose": "Aggregate click events in the background.",
            },
            {
                "id": "worker_store",
                "source_node_id": "analytics_worker",
                "target_node_id": "click_store",
                "label": "upsert daily counts",
                "protocol": {"kind": "sql"},
                "interaction_pattern": "synchronous",
                "purpose": "Keep totals and per-day counts queryable.",
            },
        ],
        "positions": {
            "client": {"x": 0, "y": 200},
            "edge_cache": {"x": 250, "y": 200},
            "redirect_api": {"x": 500, "y": 120},
            "hot_cache": {"x": 760, "y": 0},
            "link_store": {"x": 760, "y": 220},
            "click_queue": {"x": 500, "y": 360},
            "analytics_worker": {"x": 760, "y": 360},
            "click_store": {"x": 1010, "y": 360},
        },
    },
    "sharded": {
        "nodes": [
            {
                "id": "client",
                "role": "client",
                "label": "Web & Mobile Client",
                "subtitle": "Anonymous visitors",
                "annotations": ["Creation and redirect are public."],
            },
            {
                "id": "gateway",
                "role": "api_gateway",
                "label": "API Gateway",
                "technology": "Envoy",
                "subtitle": "TLS · routing · quotas",
                "annotations": ["Terminates TLS and applies per-IP quotas."],
            },
            {
                "id": "rate_limiter",
                "role": "rate_limiter",
                "label": "Edge Rate Limiter",
                "technology": "Token bucket",
                "subtitle": "Per-IP · 100 req/s",
                "annotations": ["Protects the shard router from abusive clients."],
            },
            {
                "id": "shard_router",
                "role": "service",
                "label": "Shard Router",
                "technology": "Go",
                "subtitle": "2 replicas · consistent hash",
                "annotations": ["Maps code hash ranges to link shards."],
            },
            {
                "id": "shard_cache",
                "role": "cache",
                "label": "Shard Cache",
                "technology": "Redis",
                "subtitle": "1 per shard · 3 nodes",
                "annotations": ["Caches the hottest codes for its shard."],
            },
            {
                "id": "shard_a",
                "role": "database",
                "label": "Link Shard A",
                "technology": "PostgreSQL",
                "subtitle": "codes 00–7f",
                "annotations": ["Primary for the first hash range."],
            },
            {
                "id": "shard_b",
                "role": "database",
                "label": "Link Shard B",
                "technology": "PostgreSQL",
                "subtitle": "codes 80–ff",
                "annotations": ["Primary for the second hash range."],
            },
            {
                "id": "stream_bus",
                "role": "event_broker",
                "label": "Clickstream Bus",
                "technology": "Kafka",
                "subtitle": "12 partitions · RF=3",
                "annotations": ["Durable click-event fan-out."],
            },
            {
                "id": "stream_processor",
                "role": "worker",
                "label": "Stream Processor",
                "technology": "Flink",
                "subtitle": "Checkpointed · 1m windows",
                "annotations": ["Aggregates clicks and detects hot-key skew."],
            },
            {
                "id": "live_console",
                "role": "external_system",
                "label": "Live Ops Console",
                "technology": "SSE",
                "subtitle": "Read-only · on-call",
                "annotations": ["Streams live click and error rates to operators."],
            },
        ],
        "edges": [
            {
                "id": "client_gateway",
                "source_node_id": "client",
                "target_node_id": "gateway",
                "label": "HTTPS",
                "protocol": {"kind": "http_rest"},
                "interaction_pattern": "synchronous",
                "purpose": "All create and redirect traffic enters here.",
            },
            {
                "id": "gateway_limiter",
                "source_node_id": "gateway",
                "target_node_id": "rate_limiter",
                "label": "check quota",
                "protocol": {"kind": "grpc"},
                "interaction_pattern": "synchronous",
                "purpose": "Reject abusive traffic before it reaches a shard.",
            },
            {
                "id": "gateway_router",
                "source_node_id": "gateway",
                "target_node_id": "shard_router",
                "label": "route request",
                "protocol": {"kind": "http_rest"},
                "interaction_pattern": "synchronous",
                "purpose": "Forward the request to the owner of the code's hash range.",
            },
            {
                "id": "router_cache",
                "source_node_id": "shard_router",
                "target_node_id": "shard_cache",
                "label": "hot code lookup",
                "protocol": {"kind": "redis"},
                "interaction_pattern": "synchronous",
                "purpose": "Serve hot codes without a shard read.",
            },
            {
                "id": "router_shard_a",
                "source_node_id": "shard_router",
                "target_node_id": "shard_a",
                "label": "range 00–7f",
                "protocol": {"kind": "sql"},
                "interaction_pattern": "synchronous",
                "purpose": "Read or create a link in the first shard.",
            },
            {
                "id": "router_shard_b",
                "source_node_id": "shard_router",
                "target_node_id": "shard_b",
                "label": "range 80–ff",
                "protocol": {"kind": "sql"},
                "interaction_pattern": "synchronous",
                "purpose": "Read or create a link in the second shard.",
            },
            {
                "id": "router_bus",
                "source_node_id": "shard_router",
                "target_node_id": "stream_bus",
                "label": "publish click",
                "protocol": {"kind": "kafka"},
                "interaction_pattern": "asynchronous",
                "purpose": "Send click events to durable storage without blocking redirects.",
            },
            {
                "id": "bus_processor",
                "source_node_id": "stream_bus",
                "target_node_id": "stream_processor",
                "label": "consume events",
                "protocol": {"kind": "kafka"},
                "interaction_pattern": "asynchronous",
                "purpose": "Aggregate and window the click stream.",
            },
            {
                "id": "processor_console",
                "source_node_id": "stream_processor",
                "target_node_id": "live_console",
                "label": "live metrics",
                "protocol": {"kind": "sse"},
                "interaction_pattern": "streaming",
                "purpose": "Stream live click and error rates to the ops console.",
            },
        ],
        "positions": {
            "client": {"x": 0, "y": 220},
            "gateway": {"x": 240, "y": 220},
            "rate_limiter": {"x": 240, "y": 20},
            "shard_router": {"x": 500, "y": 220},
            "shard_cache": {"x": 760, "y": 20},
            "shard_a": {"x": 760, "y": 150},
            "shard_b": {"x": 760, "y": 280},
            "stream_bus": {"x": 500, "y": 420},
            "stream_processor": {"x": 760, "y": 420},
            "live_console": {"x": 1010, "y": 420},
        },
    },
}

ARTIFACTS: dict[str, Any] = {
    "functional_requirements": [
        {
            "id": "fr_create",
            "priority": "P0",
            "text": (
                "Visitors can create a short link from a long URL with one POST /links request."
            ),
        },
        {
            "id": "fr_redirect",
            "priority": "P0",
            "text": "A short code redirects to the original URL without an interstitial.",
        },
        {
            "id": "fr_stats",
            "priority": "P1",
            "text": "Creators can fetch total click counts and a per-day breakdown for a code.",
        },
    ],
    "non_functional_requirements": [
        {
            "id": "nfr_latency",
            "text": "p99 redirect latency stays under 100 ms at the origin.",
            "metric": "redirect latency",
            "threshold": "100",
            "unit": "ms",
            "scope": "p99",
        },
        {
            "id": "nfr_availability",
            "text": (
                "Redirect reads stay available at 99.99 percent even when analytics is degraded."
            ),
        },
    ],
    "assumptions": [
        {
            "id": "assumption_read_heavy",
            "text": "Redirect reads greatly outnumber link creation writes.",
        },
        {
            "id": "assumption_codes_unique",
            "text": (
                "A random 7-character code plus a unique store constraint is "
                "enough to avoid collisions."
            ),
        },
        {
            "id": "assumption_analytics_lag",
            "text": "Click counts may lag by a few minutes without affecting redirects.",
        },
    ],
    "estimates": [
        {
            "id": "estimate_redirect_qps",
            "text": "About 1,160 redirects/s on average, with a 5x peak near 5,800 redirects/s.",
            "calculation": "100,000,000 redirects/day ÷ 86,400 s ≈ 1,160 redirects/s.",
            "implication": "Burst capacity matters more than average throughput.",
        },
        {
            "id": "estimate_storage",
            "text": "Link records grow by roughly 100 GB/day at 1M new links/day.",
            "calculation": "1,000,000 links/day × 100 bytes ≈ 100 MB/day before indexes.",
            "implication": "Partitioning or retention can wait until growth is real.",
        },
    ],
    "entities": [
        {
            "id": "link",
            "name": "Link",
            "purpose": "Maps a short code to its long URL.",
            "fields": [
                {"name": "code", "type": "char(7)", "constraints": ["unique", "primary key"]},
                {"name": "long_url", "type": "text"},
                {"name": "created_at", "type": "timestamptz"},
            ],
            "keys": ["code"],
            "lifecycle_notes": "Links do not expire in V1.",
        },
        {
            "id": "click_event",
            "name": "ClickEvent",
            "purpose": "Append-only record of one redirect.",
            "fields": [
                {"name": "code", "type": "char(7)"},
                {"name": "clicked_at", "type": "timestamptz"},
            ],
            "lifecycle_notes": "Aggregated asynchronously; individual events are pruned.",
        },
    ],
    "api_operations": [
        {
            "id": "api_post_links",
            "interface_type": "rest",
            "method": "POST",
            "path_or_name": "/links",
            "purpose": "Create a short link for a long URL.",
            "supports_requirement_ids": ["fr_create"],
            "request": '{"long_url": "https://example.com/..."}',
            "response": '201 {"code": "aB3dE9x"}',
            "idempotency": "Optional client key; identical retries return the same code.",
        },
        {
            "id": "api_get_code",
            "interface_type": "rest",
            "method": "GET",
            "path_or_name": "/{code}",
            "purpose": "Redirect a visitor to the original URL.",
            "supports_requirement_ids": ["fr_redirect"],
            "response": "302 Location: original URL; 404 for an unknown code.",
            "consistency": "A create call is read-after-write consistent.",
        },
        {
            "id": "api_get_stats",
            "interface_type": "rest",
            "method": "GET",
            "path_or_name": "/links/{code}/stats",
            "purpose": "Read total and per-day click counts.",
            "supports_requirement_ids": ["fr_stats"],
            "response": '{"total": 42, "days": [{"day": "2026-12-08", "count": 42}]}',
            "consistency": "Eventually consistent within the 5-minute analytics lag.",
        },
    ],
    "data_flow": {
        "steps": [
            {
                "id": "flow_create",
                "description": (
                    "Validate the URL, generate a 7-character base62 code, and "
                    "insert the link with a unique constraint."
                ),
            },
            {
                "id": "flow_redirect",
                "description": (
                    "Resolve the code at the edge, fall back to the cache, then "
                    "the link store, then return a 302."
                ),
            },
            {
                "id": "flow_click",
                "description": (
                    "Publish a click event asynchronously; a worker aggregates "
                    "it into daily counters."
                ),
            },
        ]
    },
}

# The hero capture starts from the cached synchronous core of the read-optimized
# design. The capture then adds the asynchronous analytics branch, so the GIF
# ends on the full eight-node architecture the gallery and Deep Dive use.
GIF_BASE: dict[str, Any] = {
    "node_ids": ("client", "edge_cache", "redirect_api", "hot_cache", "link_store"),
    "edge_ids": ("client_edge", "edge_api", "api_cache", "api_store"),
    "positions": {
        "client": {"x": -300, "y": 0},
        "edge_cache": {"x": -70, "y": 0},
        "redirect_api": {"x": 160, "y": 0},
        "hot_cache": {"x": 390, "y": 0},
        "link_store": {"x": 390, "y": 140},
    },
}

PROBE = {
    "concern_id": "hot_link_read_concentration",
    "category": "Traffic concentration & caching",
    "title": "Hot link read concentration",
    "question_text": (
        "Suppose one code reaches 5,000 redirects/s. How does your edge and cache "
        "path keep that single hot key from overwhelming the link store?"
    ),
    "rationale": "The read path fans out through an edge cache and a Redis tier.",
    "references": [
        {"artifact_type": "graph_node", "artifact_id": "edge_cache", "field": "label"},
        {"artifact_type": "graph_node", "artifact_id": "hot_cache", "field": "label"},
    ],
    "stress_scenario_id": "SS_HOT_LINK",
    "asserted_absent_roles": [],
    "followup_focus": ["cache stampede", "single-flight"],
}

FOLLOW_UP = {
    "question_text": (
        "When that key is evicted during the same burst, how does your read path "
        "keep every request from landing on the shard at once?"
    ),
    "close_probe": False,
    "references": [
        {"artifact_type": "graph_node", "artifact_id": "redirect_api", "field": "label"},
    ],
    "asserted_absent_roles": [],
}

CANDIDATE_ANSWER = (
    "At the edge I serve the code with a short TTL. On a miss, the Redirect API "
    "coalesces requests per code with a single-flight lock, so only one replica "
    "reads from Redis or the link store and the rest wait for that result. The "
    "hot key is replicated across cache nodes, which spreads the burst. If the "
    "cache evicts it, the same lock still caps the load on the shard; other "
    "codes continue to use their own keys and are unaffected."
)

JUDGE = {
    "schema_version": 1,
    "criteria": [
        {
            "criterion_id": "scope.requirement_focus",
            "status": "pass",
            "rationale": "The requirements separate creation, redirect, and click statistics.",
            "evidence": [
                {
                    "reference": {
                        "artifact_type": "requirement",
                        "artifact_id": "fr_create",
                        "field": "text",
                    },
                    "excerpt": None,
                }
            ],
            "strengths": ["Creation and redirect are stated as distinct flows."],
            "gaps": [],
            "improvements": [],
        },
        {
            "criterion_id": "scope.nfr_measurability",
            "status": "pass",
            "rationale": "The latency target has a p99 threshold and a unit.",
            "evidence": [
                {
                    "reference": {
                        "artifact_type": "nfr",
                        "artifact_id": "nfr_latency",
                        "field": "text",
                    },
                    "excerpt": None,
                }
            ],
            "strengths": ["p99 and milliseconds both appear."],
            "gaps": [],
            "improvements": [],
        },
        {
            "criterion_id": "scope.assumptions_clarifications",
            "status": "partial",
            "rationale": "Core read and uniqueness assumptions are recorded.",
            "evidence": [
                {
                    "reference": {
                        "artifact_type": "assumption",
                        "artifact_id": "assumption_read_heavy",
                        "field": "text",
                    },
                    "excerpt": None,
                }
            ],
            "strengths": ["The read-heavy assumption drives the cache design."],
            "gaps": ["Regional latency and URL ownership are not discussed."],
            "improvements": ["Note which assumptions are safest to revisit first."],
        },
        {
            "criterion_id": "scope.capacity",
            "status": "pass",
            "rationale": "Capacity estimates show per-second redirect load and storage growth.",
            "evidence": [
                {
                    "reference": {
                        "artifact_type": "estimate",
                        "artifact_id": "estimate_redirect_qps",
                        "field": "calculation",
                    },
                    "excerpt": None,
                }
            ],
            "strengths": ["The average-to-peak jump is explicit."],
            "gaps": [],
            "improvements": [],
        },
        {
            "criterion_id": "data.entities",
            "status": "pass",
            "rationale": (
                "The link entity carries the unique code key and the columns the API needs."
            ),
            "evidence": [
                {
                    "reference": {
                        "artifact_type": "entity",
                        "artifact_id": "link",
                        "field": "name",
                    },
                    "excerpt": None,
                }
            ],
            "strengths": ["The unique constraint is stated on the entity."],
            "gaps": [],
            "improvements": [],
        },
        {
            "criterion_id": "data.api_coverage",
            "status": "pass",
            "rationale": "Create, redirect, and statistics operations cover the requirements.",
            "evidence": [
                {
                    "reference": {
                        "artifact_type": "api_operation",
                        "artifact_id": "api_post_links",
                        "field": "path_or_name",
                    },
                    "excerpt": None,
                }
            ],
            "strengths": ["Each operation links to the requirement it supports."],
            "gaps": [],
            "improvements": [],
        },
        {
            "criterion_id": "data.contract_semantics",
            "status": "pass",
            "rationale": (
                "The redirect operation states its response and the create "
                "operation addresses retries."
            ),
            "evidence": [
                {
                    "reference": {
                        "artifact_type": "api_operation",
                        "artifact_id": "api_get_code",
                        "field": "path_or_name",
                    },
                    "excerpt": None,
                }
            ],
            "strengths": ["Read-after-write is named for creation."],
            "gaps": [],
            "improvements": [],
        },
        {
            "criterion_id": "arch.requirement_support",
            "status": "pass",
            "rationale": "The edge, cache, and store topology supports the redirect requirement.",
            "evidence": [
                {
                    "reference": {
                        "artifact_type": "graph_node",
                        "artifact_id": "redirect_api",
                        "field": "label",
                    },
                    "excerpt": None,
                }
            ],
            "strengths": ["The redirect path is explicit from client to store."],
            "gaps": [],
            "improvements": [],
        },
        {
            "criterion_id": "arch.bottleneck_scaling",
            "status": "partial",
            "rationale": (
                "The design caches hot codes but does not size the cache tiers explicitly."
            ),
            "evidence": [
                {
                    "reference": {
                        "artifact_type": "graph_node",
                        "artifact_id": "hot_cache",
                        "field": "label",
                    },
                    "excerpt": None,
                }
            ],
            "strengths": ["A dedicated Redis tier separates hot reads from the store."],
            "gaps": ["Cache capacity and eviction policy are not sized."],
            "improvements": ["State a cache hit-rate target and the resulting shard load."],
        },
        {
            "criterion_id": "arch.deep_dive_reasoning",
            "status": "partial",
            "rationale": (
                "The deep-dive answer explains request coalescing but leaves a failover gap."
            ),
            "evidence": [
                {
                    "reference": {
                        "artifact_type": "graph_node",
                        "artifact_id": "edge_cache",
                        "field": "annotations[0]",
                    },
                    "excerpt": None,
                }
            ],
            "strengths": ["Single-flight prevents a stampede on a hot key."],
            "gaps": ["The answer does not cover a cache-node failure during the burst."],
            "improvements": ["Describe how the lock and cache behave when the hot node dies."],
        },
        {
            "criterion_id": "arch.consistency",
            "status": "pass",
            "rationale": "The store is authoritative and the cache can be rebuilt from it.",
            "evidence": [
                {
                    "reference": {
                        "artifact_type": "graph_node",
                        "artifact_id": "link_store",
                        "field": "label",
                    },
                    "excerpt": None,
                }
            ],
            "strengths": ["Cache is a read accelerator, not the source of truth."],
            "gaps": [],
            "improvements": [],
        },
    ],
}


class FixtureTransport:
    """Deterministic provider transport for the seed run (no network, no key)."""

    async def complete(self, request: object) -> Any:
        from groundwork.llm_gateway import TransportResponse

        messages = request.messages
        system = "\n".join(message.content for message in messages if message.role == "system")
        if "Phase 4 evaluation judge" in system:
            return TransportResponse(content=json.dumps(JUDGE))
        if "continuing one active Phase 3 Deep Dive probe" in system:
            return TransportResponse(content=json.dumps(FOLLOW_UP))
        if "Phase 3 adaptive Deep Dive interviewer" in system:
            return TransportResponse(content=json.dumps(PROBE))
        raise AssertionError("unexpected fixture LLM operation")


def alembic_config() -> Config:
    config = Config(str(REPO_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(REPO_ROOT / "backend" / "migrations"))
    return config


def _patch_deterministic_ids() -> None:
    """Make every generated ID stable so media hashes do not churn per run.

    This is a development seed process only. Session, probe, turn, revision, and
    evaluation IDs are all UUIDs; replacing the generator after migrations makes
    the immutable revision hash reproducible.
    """

    sequence = count(1)

    def deterministic_uuid4() -> uuid.UUID:
        return uuid.UUID(int=next(sequence))

    uuid.uuid4 = deterministic_uuid4  # type: ignore[assignment]


async def seed(workdir: Path) -> dict[str, Any]:
    data_dir = workdir / "data"
    secrets_dir = workdir / "secrets"
    if data_dir.exists():
        shutil.rmtree(data_dir)
    data_dir.mkdir(parents=True)
    secrets_dir.mkdir(parents=True, exist_ok=True)

    import os

    os.environ["GROUNDWORK_DATA_DIR"] = str(data_dir)
    os.environ["GROUNDWORK_SECRETS_DIR"] = str(secrets_dir)

    from groundwork.config import AppSettings, get_settings
    from groundwork.main import create_app

    get_settings.cache_clear()
    command.upgrade(alembic_config(), "head")
    _patch_deterministic_ids()
    settings = AppSettings(data_dir=data_dir, secrets_dir=secrets_dir)

    from groundwork.llm_gateway import (
        LLMGateway,
        ModelTarget,
        get_registry,
    )

    gateway = LLMGateway(FixtureTransport(), get_registry())

    async def resolve_target() -> ModelTarget:
        return ModelTarget(
            provider_id="deepseek",
            model="deepseek-chat",
            api_key="fixture-not-a-real-key",
        )

    app = create_app(
        settings,
        llm_gateway=gateway,
        deep_dive_target_resolver=resolve_target,
        evaluation_target_resolver=resolve_target,
    )
    transport = httpx.ASGITransport(app=app)
    ids: dict[str, str] = {}
    async with httpx.AsyncClient(transport=transport, base_url="http://readme") as client:
        for name, design in ARCHITECTURES.items():
            session = await _new_session(client)
            await _save_artifacts(client, session["id"])
            await _save_graph(client, session["id"], design)
            await _update_phase(client, session["id"], 3)
            ids[name] = session["id"]

        gif = await _new_session(client)
        await _save_artifacts(client, gif["id"])
        read_optimized = ARCHITECTURES["read-optimized"]
        await _save_graph(
            client,
            gif["id"],
            {
                "nodes": [
                    node
                    for node in read_optimized["nodes"]
                    if node["id"] in GIF_BASE["node_ids"]
                ],
                "edges": [
                    edge
                    for edge in read_optimized["edges"]
                    if edge["id"] in GIF_BASE["edge_ids"]
                ],
                "positions": GIF_BASE["positions"],
            },
        )
        await _update_phase(client, gif["id"], 3)
        ids["gif"] = gif["id"]

        deep_dive_session = ids["read-optimized"]
        probe = await _post(
            client,
            f"/api/sessions/{deep_dive_session}/deep-dive/probes",
            {},
        )
        active_probe_id = probe["active_probe_id"]
        await _post(
            client,
            f"/api/sessions/{deep_dive_session}/deep-dive/turns",
            {"probe_id": active_probe_id, "content": CANDIDATE_ANSWER},
        )
        _normalize_deep_dive_history(data_dir, deep_dive_session)
        scorecard = await _post(
            client,
            f"/api/sessions/{deep_dive_session}/revisions",
            {"confirmed": True},
        )
        ids["deep_dive"] = deep_dive_session
        ids["scorecard"] = deep_dive_session
        ids["scorecard_evaluation"] = scorecard["evaluation_id"]

    await app.state.engine.dispose()  # type: ignore[union-attr]
    summary = {
        "sessions": ids,
        "architectures": list(ARCHITECTURES),
        "deep_dive_probe": deep_dive_session,
    }
    (workdir / "seed.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def _normalize_deep_dive_history(data_dir: Path, session_id: str) -> None:
    """Give fixture probe/turn IDs and timestamps stable values.

    The immutable revision hash covers persisted probe and turn IDs and
    timestamps. Normalizing them after generation keeps the committed scorecard
    byte-stable across seed runs without changing the API-produced content.
    """

    timestamp = "2026-12-09T10:00:00+00:00"
    database = sqlite3.connect(data_dir / "groundwork.sqlite3")
    try:
        probe_id = "readme-probe-1"
        database.execute(
            "UPDATE deep_dive_probes SET probe_id = ?, created_at = ?, "
            "updated_at = ? WHERE session_id = ?",
            (probe_id, timestamp, timestamp, session_id),
        )
        turn_ids = [
            row[0]
            for row in database.execute(
                "SELECT turn_id FROM deep_dive_turns WHERE session_id = ? ORDER BY sequence",
                (session_id,),
            )
        ]
        for index, turn_id in enumerate(turn_ids, start=1):
            database.execute(
                "UPDATE deep_dive_turns SET turn_id = ?, probe_id = ?, "
                "created_at = ? WHERE turn_id = ?",
                (f"readme-turn-{index}", probe_id, timestamp, turn_id),
            )
        database.commit()
    finally:
        database.close()


async def _new_session(client: httpx.AsyncClient) -> dict[str, Any]:
    return await _post(client, "/api/sessions", {"problem_id": "url-shortener"})


async def _save_artifacts(client: httpx.AsyncClient, session_id: str) -> None:
    await _put(
        client,
        f"/api/sessions/{session_id}/artifacts",
        {"artifacts": ARTIFACTS},
    )


async def _save_graph(client: httpx.AsyncClient, session_id: str, design: dict[str, Any]) -> None:
    await _put(
        client,
        f"/api/sessions/{session_id}/graph",
        {
            "document": {
                "schema_version": 1,
                "nodes": design["nodes"],
                "edges": design["edges"],
            },
            "layout": {
                "schema_version": 1,
                "positions": design["positions"],
            },
        },
    )


async def _update_phase(client: httpx.AsyncClient, session_id: str, phase: int) -> None:
    response = await client.patch(f"/api/sessions/{session_id}/phase", json={"phase": phase})
    _raise(response)


async def _post(client: httpx.AsyncClient, path: str, body: dict[str, Any]) -> Any:
    response = await client.post(path, json=body)
    _raise(response)
    return response.json()


async def _put(client: httpx.AsyncClient, path: str, body: dict[str, Any]) -> Any:
    response = await client.put(path, json=body)
    _raise(response)
    return response.json()


def _raise(response: httpx.Response) -> None:
    if response.is_success:
        return
    raise SystemExit(
        f"{response.request.method} {response.request.url} -> "
        f"{response.status_code}\n{response.text}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--workdir",
        type=Path,
        default=Path(".readme-media"),
        help="Disposable directory for the seed database and seed.json.",
    )
    args = parser.parse_args()
    workdir = args.workdir.resolve()
    workdir.mkdir(parents=True, exist_ok=True)
    summary = asyncio.run(seed(workdir))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
