from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration sourced from environment variables."""

    WHISPER_DEFAULT_MODEL: str = "openai/whisper-large-v3-turbo"
    BPM: int = 480
    BEAT_MS: float = 125.0  # 60000 / BPM
    CREPE_MODEL: str = "full"
    CREPE_STEP_SIZE: int = 10  # ms between CREPE frames
    DEMUCS_MODEL: str = "htdemucs"
    TMP_DIR: Path = Path("./tmp")
    OUTPUT_DIR: Path = Path("./output")
    PITCH_VARIANCE_THRESHOLD: float = 0.05
    SENTENCE_PAUSE_THRESHOLD: float = 0.4  # seconds
    MAX_SENTENCE_WORDS: int = 12
    MAX_CONCURRENT_JOBS: int = 2
    CLEANUP_TTL_SECONDS: int = 3600

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=True)


settings = Settings()
