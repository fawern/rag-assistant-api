from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

class APIKeySettings(BaseSettings):
    gemini_api_key: str = Field(env='GEMINI_API_KEY')
    
    class Config:
        env_file = '.env'
        env_file_encoding = 'utf-8'
        case_sensitive = False


class Settings:
    
    def __init__(self):
        api_key_settings = APIKeySettings()
        self.gemini_api_key = api_key_settings.gemini_api_key
        
        config_path = Path(__file__).parent.parent / 'config.toml'
        
        if not config_path.exists():
            raise FileNotFoundError(f"config.toml not found at {config_path}. \nPlease create it with the required configuration.")
        
        with open(config_path, 'rb') as f:
            config = tomllib.load(f)
        
        self.gemini_model: str = config['gemini']['model']
        self.gemini_embedding_model: str = config['gemini']['embedding_model']
        self.embed_dim: int = config['gemini']['embed_dim']
        self.qdrant_host: str = config['qdrant']['host']
        self.qdrant_port: int = config['qdrant']['port']
        self.qdrant_collection_name: str = config['qdrant']['collection_name']
        self.qdrant_use_memory: bool = config['qdrant']['use_memory']
        self.pdf_path: str = config['document']['pdf_path']
        self.chunk_size: int = config['document']['chunk_size']
        self.chunk_overlap: int = config['document']['chunk_overlap']
        self.top_k_results: int = config['retrieval']['top_k_results']
        self.similarity_threshold: float = config['retrieval']['similarity_threshold']
        self.api_host: str = config['api']['host']
        self.api_port: int = config['api']['port']
        self.api_title: str = config['api']['title']
        self.api_version: str = config['api']['version']
        self.max_tokens: int = config['generation']['max_tokens']
        self.temperature: float = config['generation']['temperature']
        self.text_prompt: str = config['prompts']['text_prompt']
        self.image_prompt: str = config['prompts']['image_prompt']
        self.image_keywords: list = config['context_detection']['image_keywords']


settings = Settings()

