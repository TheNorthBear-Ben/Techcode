"""
Beemint.ai — Server-Sent Events (SSE) API
Streams live progress from Celery workers to the browser.
No WebSocket server needed — pure HTTP/1.1.
"""
import json
import time
from flask import Blueprint, Response, stream_with_context, request

from app.utils.redis_client import get_progress, pop_events, get_redis
from app.utils.logger import get_logger

bp = Blueprint('events', __name__)
logger = get_logger('api.events')


def _sse_format(event_type: str, data: dict) -> str:
    """Format a Server-Sent Event."""
    return f"event: {event_type}\ndata: {json.dumps(data)}\n\n"


def _sse_stream(job_id: str, timeout: int = 3600):
    """Generator that streams SSE events for a job_id."""
    start = time.time()
    heartbeat_interval = 15

    # Send current progress immediately
    progress = get_progress(job_id)
    if progress:
        yield _sse_format('progress', progress)

    last_heartbeat = time.time()

    while time.time() - start < timeout:
        # Drain queued events from Redis
        events = pop_events(job_id, count=10)
        for event in events:
            yield _sse_format(event['event'], event.get('data', {}))

            # Stop streaming on terminal events
            if event['event'] in ('complete', 'error'):
                return

        # Heartbeat to keep connection alive
        if time.time() - last_heartbeat > heartbeat_interval:
            yield _sse_format('ping', {'ts': int(time.time())})
            last_heartbeat = time.time()

        # Check latest progress
        progress = get_progress(job_id)
        if progress and progress.get('status') in ('completed', 'failed'):
            yield _sse_format('progress', progress)
            return

        time.sleep(0.5)

    yield _sse_format('timeout', {'message': 'Stream timeout'})


# ── Endpoints ────────────────────────────────────────────────────────────────

@bp.route('/progress/<job_id>')
def stream_progress(job_id):
    """
    SSE stream for any job (graph build, sim prepare, report gen).
    Frontend connects once and gets live updates pushed.

    Usage:
        const es = new EventSource('/api/events/progress/JOB_ID')
        es.addEventListener('progress', e => console.log(JSON.parse(e.data)))
        es.addEventListener('complete', e => { es.close() })
    """
    response = Response(
        stream_with_context(_sse_stream(job_id)),
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'X-Accel-Buffering': 'no',   # Disable nginx buffering
            'Connection': 'keep-alive',
        }
    )
    return response


@bp.route('/status/<job_id>')
def get_status(job_id):
    """Non-streaming fallback: single JSON snapshot of job progress."""
    from flask import jsonify
    progress = get_progress(job_id)
    if not progress:
        return jsonify({'success': False, 'error': 'Job not found'}), 404
    return jsonify({'success': True, 'data': progress})


@bp.route('/sim/<sim_id>/live')
def stream_simulation(sim_id):
    """SSE stream for live simulation ticks (rounds, actions, posts)."""
    response = Response(
        stream_with_context(_sse_stream(sim_id, timeout=7200)),
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'X-Accel-Buffering': 'no',
            'Connection': 'keep-alive',
        }
    )
    return response
