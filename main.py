
import logging
import sys
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

sys.path.insert(0, str(Path(__file__).parent))

from config.settings import settings
from api.routes import router, set_services
from services.embedding_service import EmbeddingService
from services.retrieval_service import RetrievalService
from services.generation_service import GenerationService

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('rag_service.log')
    ]
)

logger = logging.getLogger(__name__)


def initialize_services() -> tuple:
    """
    Initialize all required services.
    
    Returns:
        Tuple of (embedding_service, retrieval_service, generation_service)
    """
    
    try:
        embedding_service = EmbeddingService(
            api_key=settings.gemini_api_key,
            model_name=settings.gemini_embedding_model,
            embed_dim=settings.embed_dim
        )
        
        retrieval_service = RetrievalService(
            host=settings.qdrant_host,
            port=settings.qdrant_port,
            collection_name=settings.qdrant_collection_name,
            vector_size=settings.embed_dim,
            use_memory=settings.qdrant_use_memory
        )
        
        generation_service = GenerationService(
            api_key=settings.gemini_api_key,
            model_name=settings.gemini_model,
            temperature=settings.temperature,
            max_tokens=settings.max_tokens
        )
        
        logger.info("All services initialized successfully")
        return embedding_service, retrieval_service, generation_service
        
    except Exception as e:
        logger.error(f"Failed to initialize services: {str(e)}")
        raise


@asynccontextmanager
async def lifespan(app: FastAPI):

    logger.info("=" * 80)
    logger.info("Starting Boeing 737 Manual RAG API")
    logger.info("=" * 80)
    
    try:
        # Initialize services
        embedding_service, retrieval_service, generation_service = initialize_services()
        
        set_services(embedding_service, retrieval_service, generation_service)
        
        collection_info = retrieval_service.get_collection_info()
        if collection_info.get('points_count', 0) == 0:
            logger.warning("=" * 80)
            logger.warning("WARNING: Vector database is empty!")
            logger.warning("Please run 'python initialize_db.py' to process the PDF and populate the database.")
            logger.warning("=" * 80)
        else:
            logger.info(f"Vector database ready with {collection_info.get('points_count', 0)} documents")
        
        logger.info("API startup complete. Ready to accept requests.")
        
    except Exception as e:
        logger.error(f"Startup failed: {str(e)}")
        raise
    
    yield
    
    logger.info("Shutting down Boeing 737 Manual RAG API")


def create_app() -> FastAPI:
    """
    Create and configure the FastAPI application.
    
    Returns:
        Configured FastAPI application instance
    """
    app = FastAPI(
        title=settings.api_title,
        version=settings.api_version,
        description="RAG API for querying the Boeing 737 Technical Manual with grounded answers and page citations",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan
    )
    
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    app.include_router(router)
    
    return app


app = create_app()

def main():
    logger.info(f"Starting server on {settings.api_host}:{settings.api_port}")
    
    uvicorn.run(
        "main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=False,
        log_level="info"
    )


if __name__ == "__main__":
    main()

