from pydantic_settings import BaseSettings
from functools import lru_cache 
from typing import Optional 
import os 

class Settings(BaseSettings):
    # API Settings 
    API_TITLE: str = "RAG API"
    API_VERSION: str = "1.0.0"
    DEBUG: bool = False 
    ENVIRONMENT: str = "production"

    # Security 
    API_KEY_HEADER: str = "X-API-key"
    ALLOWED_ORIGINS: list[str] = ["https://yourdomain.com"]
    RATE_LIMIT_PER_MINUTE: int = 60
    
    # Database
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "rag_db"
    
    # Vector Database
    VECTOR_DB_TYPE: str = "pgvector"  # or "pinecone", "weaviate"
    PINECONE_API_KEY: Optional[str] = None
    PINECONE_ENVIRONMENT: Optional[str] = None
    
    # Redis Cache
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: Optional[str] = None
    CACHE_TTL: int = 3600  # 1 hour
    
    # LLM Configuration
    LLM_PROVIDER: str = "openai"  # or "ollama", "azure", "anthropic", "vertex"
    OPENAI_API_KEY: Optional[str] = None
    AZURE_OPENAI_ENDPOINT: Optional[str] = None
    AZURE_OPENAI_API_KEY: Optional[str] = None
    
    # Ollama Configuration (for local models)
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    
    # Model names (adjust based on provider)
    MODEL_NAME: str = "gpt-4"  # or "llama3.2:3b" for Ollama
    EMBEDDING_MODEL: str = "text-embedding-3-large"  # or "nomic-embed-text" for Ollama
    MAX_TOKENS: int = 1000
    TEMPERATURE: float = 0.2
    
    # RAG Configuration
    CHUNK_SIZE: int = 1000
    CHUNK_OVERLAP: int = 200
    TOP_K_RETRIEVAL: int = 5
    SIMILARITY_THRESHOLD: float = 0.3  # Lowered for better matching with Ollama embeddings
    
    # Monitoring
    SENTRY_DSN: Optional[str] = None
    LOG_LEVEL: str = "INFO"
    ENABLE_METRICS: bool = True
    
    # Message Queue
    RABBITMQ_URL: str = "amqp://guest:guest@localhost:5672/"
    
    # File Storage
    MAX_FILE_SIZE_MB: int = 50
    ALLOWED_FILE_TYPES: list[str] = [".pdf", ".docx", ".txt", ".md"]
    
    @property
    def database_url(self) -> str:
        # Using psycopg (sync) for PGVector compatibility
        return f"postgresql+psycopg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
    
    @property
    def redis_url(self) -> str:
        auth = f":{self.REDIS_PASSWORD}@" if self.REDIS_PASSWORD else ""
        return f"redis://{auth}{self.REDIS_HOST}:{self.REDIS_PORT}"
    
    class Config:
        env_file = ".env"
        case_sensitive = True

@lru_cache()
def get_settings() -> Settings:
    return Settings()
