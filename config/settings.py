from pydantic_settings import BaseSettings
from pathlib import Path
from functools import lru_cache


class Settings(BaseSettings):
    APP_NAME: str = "ClinicalNormEngine"
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"
    TESSERACT_PATH: str = "/usr/bin/tesseract"
    SPACY_MODEL: str = "en_core_web_sm"
    MAX_FILE_SIZE_MB: int = 50
    FHIR_SERVER_URL: str = "http://localhost:8080/fhir"
    BASE_DIR: Path = Path(__file__).resolve().parent.parent
    DATA_DIR: Path = BASE_DIR / "data"

    class Config:
        env_file = ".env"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
