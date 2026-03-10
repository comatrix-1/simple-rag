from pathlib import Path
from datetime import datetime
import json

from src.clients.azure_search import azure_search_client
from src.clients.gemini_client import get_embedding
from src.config import settings
import structlog

logger = structlog.get_logger()

EVAL_DIR = Path(__file__).parent.parent.parent / "eval"
EVAL_DIR.mkdir(parents=True, exist_ok=True)


def run_evaluation(top_k: int = 10, n_chunks: int = 50):
    try:
        from smallevals import evaluate_retrievals, SmallEvalsVDBConnection
    except ImportError:
        logger.warning("smallevals_not_installed")
        return None
    
    logger.info("starting_evaluation", top_k=top_k, n_chunks=n_chunks)
    
    vdb = SmallEvalsVDBConnection(
        connection=azure_search_client.search_client,
        collection=settings.azure_search_index,
        embedding=get_embedding
    )
    
    try:
        results = evaluate_retrievals(
            connection=vdb,
            top_k=top_k,
            n_chunks=n_chunks
        )
    except Exception as e:
        logger.error("evaluation_failed", error=str(e))
        return None
    
    timestamp = datetime.utcnow().strftime("%Y-%m-%d")
    results_file = EVAL_DIR / "results" / f"{timestamp}.json"
    results_file.parent.mkdir(parents=True, exist_ok=True)
    
    with open(results_file, "w") as f:
        json.dump(results, f, indent=2)
    
    logger.info("evaluation_complete", results_file=str(results_file))
    
    return results


def get_latest_results() -> dict | None:
    results_dir = EVAL_DIR / "results"
    if not results_dir.exists():
        return None
    
    files = sorted(results_dir.glob("*.json"), reverse=True)
    if not files:
        return None
    
    with open(files[0]) as f:
        return json.load(f)


def compare_with_baseline(current_results: dict, baseline_date: str = None) -> dict:
    baseline_file = EVAL_DIR / "results" / f"{baseline_date}.json"
    
    if not baseline_file.exists():
        logger.warning("baseline_not_found", date=baseline_date)
        return {"drift_detected": False}
    
    with open(baseline_file) as f:
        baseline = json.load(f)
    
    drift = {}
    for key in ["recall", "mrr", "ndcg"]:
        if key in current_results and key in baseline:
            current = current_results[key]
            old = baseline[key]
            pct_change = ((current - old) / old) * 100 if old else 0
            drift[key] = {"current": current, "baseline": old, "change_pct": pct_change}
    
    return drift
