from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

def find_repo_root(start: Path = Path(__file__)) -> Path:
    for p in (start, *start.parents):
        if (p / ".git").exists():
            return p

    raise RuntimeError("racine du depot introuvable")

REPO_ROOT = find_repo_root()

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    wtat_db_path: str = "data/warehouse/wtat.dev.duckdb"
    wtat_raw_root: str = "data/raw"
    wtat_pages: str = ""

    llm_api_base: str | None = None
    llm_api_key: str | None = None
    llm_model: str | None = None
    llm_timeout: int = 300
    llm_max_concurrent_requests: int = 5
    llm_batch_size: int = 1


    def _resolve(self, value: str | Path) -> Path:
        p = Path(value)
        return p if p.is_absolute() else REPO_ROOT / p

    @property
    def db_path(self) -> Path:
        return self._resolve(self.wtat_db_path)

    @property
    def raw_root(self) -> Path:
        return self._resolve(self.wtat_raw_root)

    @property
    def pages(self) -> list[str]:
        if self.wtat_pages.strip():
            return [p.strip() for p in self.wtat_pages.split(",") if p.strip()]

        return sorted(
            p.name
            for p in self.raw_root.iterdir()
            if p.is_dir() and not p.name.startswith(".")
        )

settings = Settings()
