"""
Beemint.ai — Redis Client
Shared state between API instances and Celery workers.
"""
import json
import time
from typing import Any, Optional

import redis
from app.config import Config

_pool = redis.ConnectionPool.from_url(Config.REDIS_URL, decode_responses=True)


def get_redis() -> redis.Redis:
    return redis.Redis(connection_pool=_pool)


# ── Progress tracking ────────────────────────────────────────────────────────

def set_progress(job_id: str, pct: float, message: str, status: str = 'processing',
                 ttl: int = 86400):
    r = get_redis()
    r.setex(f'progress:{job_id}', ttl, json.dumps({
        'job_id': job_id,
        'pct': round(pct, 1),
        'message': message,
        'status': status,
        'ts': time.time()
    }))


def get_progress(job_id: str) -> Optional[dict]:
    r = get_redis()
    raw = r.get(f'progress:{job_id}')
    return json.loads(raw) if raw else None


# ── Event stream (SSE) ───────────────────────────────────────────────────────

def publish_event(channel: str, event_type: str, data: Any):
    r = get_redis()
    r.publish(channel, json.dumps({'event': event_type, 'data': data, 'ts': time.time()}))


def push_event(job_id: str, event_type: str, data: Any, ttl: int = 3600):
    """Push event to a Redis list so SSE can stream it."""
    r = get_redis()
    key = f'events:{job_id}'
    r.rpush(key, json.dumps({'event': event_type, 'data': data, 'ts': time.time()}))
    r.expire(key, ttl)


def pop_events(job_id: str, count: int = 20) -> list:
    r = get_redis()
    key = f'events:{job_id}'
    pipe = r.pipeline()
    pipe.lrange(key, 0, count - 1)
    pipe.ltrim(key, count, -1)
    results, _ = pipe.execute()
    return [json.loads(e) for e in results]


# ── Shared simulation state ──────────────────────────────────────────────────

def set_sim_state(sim_id: str, state: dict, ttl: int = 86400):
    r = get_redis()
    r.setex(f'sim_state:{sim_id}', ttl, json.dumps(state))


def get_sim_state(sim_id: str) -> Optional[dict]:
    r = get_redis()
    raw = r.get(f'sim_state:{sim_id}')
    return json.loads(raw) if raw else None


def update_sim_counter(sim_id: str, field: str, increment: int = 1) -> int:
    r = get_redis()
    return r.hincrby(f'sim_counters:{sim_id}', field, increment)


def get_sim_counters(sim_id: str) -> dict:
    r = get_redis()
    raw = r.hgetall(f'sim_counters:{sim_id}')
    return {k: int(v) for k, v in raw.items()}


# ── Rate limiting ────────────────────────────────────────────────────────────

def check_rate_limit(key: str, max_requests: int, window_seconds: int) -> bool:
    """Returns True if request is allowed, False if rate limit exceeded."""
    r = get_redis()
    pipe = r.pipeline()
    now = time.time()
    window_key = f'rate:{key}:{int(now // window_seconds)}'
    pipe.incr(window_key)
    pipe.expire(window_key, window_seconds * 2)
    count, _ = pipe.execute()
    return int(count) <= max_requests


# ── Simple cache ─────────────────────────────────────────────────────────────

def cache_set(key: str, value: Any, ttl: int = 300):
    get_redis().setex(f'cache:{key}', ttl, json.dumps(value))


def cache_get(key: str) -> Optional[Any]:
    raw = get_redis().get(f'cache:{key}')
    return json.loads(raw) if raw else None
