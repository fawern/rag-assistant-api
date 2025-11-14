import logging
import sys
from pathlib import Path
from tqdm import tqdm
sys.path.insert(0, str(Path(__file__).parent))

from config.settings import settings
from services.document_processor import DocumentProcessor
from services.embedding_service import EmbeddingService
from services.retrieval_service import RetrievalService

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('initialization.log')
    ]
)

logger = logging.getLogger(__name__)


def main():
    
    try:
        logger.info("Initializing services")
        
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
        
        document_processor = DocumentProcessor(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap
        )
        
        logger.info("Services initialized successfully")
                
        if not Path(settings.pdf_path).exists():
            logger.error(f"ERROR: PDF file not found at: {settings.pdf_path}")
            logger.error("Please ensure the 'Boeing B737 Manual.pdf' is in the project directory")
            sys.exit(1)

        
        chunks = document_processor.process_document(settings.pdf_path, extract_images=True)
                
        texts = [chunk.text for chunk in chunks]
        page_numbers = [chunk.page_number for chunk in chunks]
        chunk_ids = [chunk.chunk_id for chunk in chunks]
        metadata_list = [chunk.metadata for chunk in chunks]
        image_paths = [chunk.image_path for chunk in chunks]
        
        embeddings = []
        batch_size = 10
        
        with tqdm(total=len(texts), desc="Embedding chunks", unit="chunk") as pbar:

            for i in range(0, len(texts), batch_size):
                batch = texts[i:i + batch_size]
                batch_embeddings = embedding_service.embed_documents(batch)
                embeddings.extend(batch_embeddings)
                pbar.update(len(batch))

        
        logger.info(f"Generated {len(embeddings)} embeddings")
                
        retrieval_service.create_collection(recreate=True)
        
        logger.info("Indexing documents into vector database")
        
        retrieval_service.index_documents(
            texts=texts,
            embeddings=embeddings,
            page_numbers=page_numbers,
            chunk_ids=chunk_ids,
            metadata_list=metadata_list,
            image_paths=image_paths
        )
        
        logger.info("Documents indexed successfully")
        
        
        collection_info = retrieval_service.get_collection_info()
        
        logger.info(f"Collection name: {collection_info.get('name')}")
        logger.info(f"Total number of documents: {collection_info.get('points_count')}")
        logger.info(f"Status: {collection_info.get('status')}")
        
        logger.info("INITIALIZATION COMPLETE")
        logger.info("You can now start the API server by running:")
        logger.info(" python main.py")
        
    except Exception as e:
        logger.error("INITIALIZATION FAILED")
        logger.error(f"Error: {str(e)}", exc_info=True)
        logger.error("Please check the error message above and try again.")
        sys.exit(1)


if __name__ == "__main__":
    main()

