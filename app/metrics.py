from collections import defaultdict
from threading import Lock

# Thread-safe metrics storage
_lock = Lock()
_http_requests = defaultdict(lambda: defaultdict(int))
_webhook_requests = defaultdict(int)
_latency_buckets = defaultdict(int)
_latency_sum = 0
_latency_count = 0

LATENCY_BUCKETS = [100, 500, 1000, 5000, float('inf')]


def increment_http_requests(path: str, status: int):
    with _lock:
        _http_requests[path][status] += 1


def increment_webhook_requests(result: str):
    with _lock:
        _webhook_requests[result] += 1


def observe_request_latency(latency_ms: float):
    global _latency_sum, _latency_count
    with _lock:
        _latency_sum += latency_ms
        _latency_count += 1
        for bucket in LATENCY_BUCKETS:
            if latency_ms <= bucket:
                _latency_buckets[bucket] += 1


def generate_metrics() -> str:
    lines = []

    with _lock:
        # HTTP requests total
        lines.append("# HELP http_requests_total Total HTTP requests by path and status")
        lines.append("# TYPE http_requests_total counter")
        for path, statuses in _http_requests.items():
            for status, count in statuses.items():
                lines.append(f'http_requests_total{{path="{path}",status="{status}"}} {count}')

        # Webhook requests total
        lines.append("# HELP webhook_requests_total Total webhook requests by result")
        lines.append("# TYPE webhook_requests_total counter")
        for result, count in _webhook_requests.items():
            lines.append(f'webhook_requests_total{{result="{result}"}} {count}')

        # Request latency histogram
        lines.append("# HELP request_latency_ms_bucket Request latency in milliseconds")
        lines.append("# TYPE request_latency_ms_bucket histogram")
        for bucket in LATENCY_BUCKETS:
            bucket_label = "+Inf" if bucket == float('inf') else str(int(bucket))
            lines.append(f'request_latency_ms_bucket{{le="{bucket_label}"}} {_latency_buckets[bucket]}')
        lines.append(f'request_latency_ms_count {_latency_count}')
        lines.append(f'request_latency_ms_sum {_latency_sum}')

    return '\n'.join(lines) + '\n'