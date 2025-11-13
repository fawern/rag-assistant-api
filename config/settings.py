
import os
from typing import Optional
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    
    gemini_api_key: str = Field(..., env='GEMINI_API_KEY')
    gemini_model: str = Field(default='gemini-2.0-flash-exp', env='GEMINI_MODEL')
    gemini_embedding_model: str = Field(default='models/text-embedding-004', env='GEMINI_EMBEDDING_MODEL')
    embed_dim: int = Field(default=768, env='EMBED_DIM')
    qdrant_host: str = Field(default='localhost', env='QDRANT_HOST')
    qdrant_port: int = Field(default=6333, env='QDRANT_PORT')
    qdrant_collection_name: str = Field(default='boeing_737_manual', env='QDRANT_COLLECTION_NAME')
    qdrant_use_memory: bool = Field(default=True, env='QDRANT_USE_MEMORY')
    
    pdf_path: str = Field(default='Boeing B737 Manual.pdf', env='PDF_PATH')
    chunk_size: int = Field(default=800, env='CHUNK_SIZE')
    chunk_overlap: int = Field(default=200, env='CHUNK_OVERLAP')
    top_k_results: int = Field(default=3, env='TOP_K_RESULTS')
    similarity_threshold: float = Field(default=0.7, env='SIMILARITY_THRESHOLD')
    
    api_host: str = Field(default='0.0.0.0', env='API_HOST')
    api_port: int = Field(default=8000, env='API_PORT')
    api_title: str = Field(default='Boeing 737 Manual RAG API', env='API_TITLE')
    api_version: str = Field(default='1.0.0', env='API_VERSION')
    
    max_tokens: int = Field(default=2048, env='MAX_TOKENS')
    temperature: float = Field(default=0.1, env='TEMPERATURE')
    
    class Config:
        env_file = '.env'
        env_file_encoding = 'utf-8'
        case_sensitive = False


settings = Settings()

