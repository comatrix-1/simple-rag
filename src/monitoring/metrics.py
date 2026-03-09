import time
from functools import wraps
from typing import Callable, Any
from datetime import datetime
import json
from pathlib import Path

import structlog

logger = structlog.get_logger()

METRICS_DIR = Path(__file__).parent.parent.parent / "data" / "metrics"
METRICS_DIR.mkdir(parents=True, exist_ok=True)


class MetricsCollector:
    def __init__(self):
        self.metrics = []
    
    def record(self, metric_type: str, name: str, value: float, metadata: dict = None):
        entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "type": metric_type,
            "name": name,
            "value": value,
            "metadata": metadata or {}
        }
        self.metrics.append(entry)
        logger.info("metric_recorded", **entry)
    
    def flush(self):
        if not self.metrics:
            return
        
        date = datetime.utcnow().strftime("%Y-%m-%d")
        file_path = METRICS_DIR / f"{date}.jsonl"
        
        with open(file_path, "a") as f:
            for metric in self.metrics:
                f.write(json.dumps(metric) + "\n")
        
        self.metrics = []


metrics_collector = MetricsCollector()


def track_latency(func: Callable) -> Callable:
    @wraps(func)
    def wrapper(*args, **kwargs) -> Any:
        start = time.perf_counter()
        try:
            result = func(*args, **kwargs)
            elapsed = time.perf_counter() - start
            metrics_collector.record("latency", func.__name__, elapsed)
            return result
        except Exception as e:
            elapsed = time.perf_counter() - start
            metrics_collector.record("latency_error", func.__name__, elapsed, {"error": str(e)})
            raise
    return wrapper


def track_tokens(func: Callable) -> Callable:
    @wraps(func)
    def wrapper(*args, **kwargs) -> Any:
        result = func(*args, **kwargs)
        
        if "token_count" in kwargs:
            metrics_collector.record("tokens", func.__name__, kwargs["token_count"])
        
        return result
    return wrapper


def get_daily_metrics(date: str = None) -> list:
    if date is None:
        date = datetime.utcnow().strftime("%Y-%m-%d")
    
    file_path = METRICS_DIR / f"{date}.jsonl"
    
    if not file_path.exists():
        return []
    
    metrics = []
    with open(file_path) as f:
        for line in f:
            metrics.append(json.loads(line))
    
    return metrics


def get_average_latency(date: str = None) -> float:
    metrics = get_daily_metrics(date)
    latencies = [m["value"] for m in metrics if m["type"] == "latency"]
    
    return sum(latencies) / len(latencies) if latencies else 0.0
