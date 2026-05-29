import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    """Central configuration for Jarvis Swarm v5."""

    # NVIDIA NIM
    NVIDIA_API_KEY: str = os.getenv("NVIDIA_API_KEY", "")
    NIM_MODEL: str = os.getenv("NIM_MODEL", "meta/llama-3.1-70b-instruct")
    NIM_URL: str = "https://integrate.api.nvidia.com/v1/chat/completions"

    # Qdrant
    QDRANT_HOST: str = os.getenv("QDRANT_HOST", "localhost")
    QDRANT_PORT: int = int(os.getenv("QDRANT_PORT", "6333"))
    QDRANT_COLLECTION: str = "jarvis_memory"

    # Redis
    REDIS_HOST: str = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", "6379"))

    # Server
    SERVER_HOST: str = os.getenv("SERVER_HOST", "0.0.0.0")
    SERVER_PORT: int = int(os.getenv("SERVER_PORT", "8000"))
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

    # Swarm
    MAX_AGENTS: int = 10
    MAX_RETRIES: int = 3
    SCORE_THRESHOLD: float = 80.0
    EMBEDDING_DIM: int = 384

    # Self-replication
    REPLICATION_THRESHOLD_LOAD: float = 0.8
    REPLICATION_BASE_PATH: str = "./replicas"

    # Universe
    UNIVERSE_GRAVITY_BASE: float = 0.01
    UNIVERSE_CHAOS_FACTOR: float = 0.05


settings = Settings()
