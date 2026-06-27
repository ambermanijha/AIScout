from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    OLLAMA_BASE_URL: str = "http://localhost:11434"
    SUMMARY_MODEL: str = "mistral:7b-instruct"
    CRITIC_MODEL: str = "phi4-mini"
    LLM_NUM_CTX: int = 8192
    LLM_TIMEOUT_S: int = 120

    EMBED_MODEL: str = "BAAI/bge-base-en-v1.5"
    EMBED_DEVICE: str = "cuda"

    QDRANT_URL: str = "http://localhost:6333"
    QDRANT_INMEMORY: bool = False
    SQLITE_PATH: str = "aiscout.db"
    PIPELINE_INTERVAL_HOURS: int = 6
    ARXIV_MAX_RESULTS: int = 10
    HF_MAX_RESULTS: int = 20
    CLUSTER_SIM_THRESHOLD: float = 0.82
    INTEREST_PROFILE_PATH: str = "interest_profile.json"

    @property
    def sqlite_full_path(self) -> str:
        p = Path(self.SQLITE_PATH)
        if p.is_absolute():
            return str(p)
        return str(Path(__file__).resolve().parent.parent / p)

    @property
    def interest_profile_full_path(self) -> str:
        p = Path(self.INTEREST_PROFILE_PATH)
        if p.is_absolute():
            return str(p)
        return str(Path(__file__).resolve().parent.parent / p)


settings = Settings()
