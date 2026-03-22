"""Configuration management for Audit Archaeologist"""

import os
from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv

# Load .env file
load_dotenv()


@dataclass
class LLMConfig:
    provider: str = os.getenv("LLM_PROVIDER", "openai")
    model: str = os.getenv("LLM_MODEL", "gpt-4")
    api_key: str = os.getenv("OPENAI_API_KEY", "") or os.getenv("ANTHROPIC_API_KEY", "")
    enabled: bool = os.getenv("ENABLE_LLM", "true").lower() == "true"


@dataclass
class PathConfig:
    data_dir: Path = Path(os.getenv("DATA_DIR", "./data"))
    output_dir: Path = Path(os.getenv("OUTPUT_DIR", "./data/output"))

    def __post_init__(self):
        self.output_dir.mkdir(parents=True, exist_ok=True)


@dataclass
class Config:
    llm: LLMConfig = field(default_factory=LLMConfig)
    paths: PathConfig = field(default_factory=PathConfig)
    verbose: bool = False

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            llm=LLMConfig(),
            paths=PathConfig(),
            verbose=os.getenv("ENABLE_VERBOSE", "false").lower() == "true",
        )


# Global config instance
config = Config.from_env()
