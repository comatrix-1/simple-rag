import yaml
from pathlib import Path
from typing import Optional

from src.config import settings
import structlog

logger = structlog.get_logger()

PROMPTS_FILE = Path(__file__).parent.parent.parent / "config" / "prompts.yaml"


def load_prompts() -> dict:
    if not PROMPTS_FILE.exists():
        logger.warning("prompts_file_not_found")
        return {}
    
    with open(PROMPTS_FILE) as f:
        return yaml.safe_load(f)


def get_prompt(version: str = "latest") -> str:
    prompts = load_prompts()
    
    if not prompts or "prompts" not in prompts:
        return DEFAULT_PROMPT
    
    prompt_versions = prompts["prompts"]
    
    if version == "latest":
        sorted_versions = sorted(prompt_versions.keys())
        version = sorted_versions[-1] if sorted_versions else "v1"
    
    if version not in prompt_versions:
        logger.warning("prompt_version_not_found", version=version)
        return DEFAULT_PROMPT
    
    template = prompt_versions[version]["template"]
    return template.format(context="{context}", question="{question}")


def build_prompt(context: str, question: str, version: str = "latest") -> str:
    template = get_prompt(version)
    return template.format(context=context, question=question)


DEFAULT_PROMPT = """You are a helpful assistant.
Answer the question using ONLY the context below.
If the answer is not present, say you do not know.

Context:
{context}

Question:
{question}
"""
