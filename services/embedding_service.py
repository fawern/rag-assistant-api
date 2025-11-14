
import logging
from typing import List, Union
import google.generativeai as genai
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)


class EmbeddingService:

    def __init__(self, api_key: str, model_name: str = "models/text-embedding-004", embed_dim: int = 768):
        """
        Service for generating embeddings using Google Gemini.
        Implements retry logic and batch processing for robust operation.
        
        Args:
            api_key: Google Gemini API key
            model_name: Name of the embedding model to use
            embed_dim: Dimension of the embedding vectors
        """
        self.api_key = api_key
        self.model_name = model_name
        self.embed_dim = embed_dim
        
        genai.configure(api_key=api_key)
        
        logger.info(f"EmbeddingService initialized with model: {model_name}, dimension: {embed_dim}")
    
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10), reraise=True)
    def embed_text(self, text: str, task_type: str = "retrieval_document") -> List[float]:
        """
        Generate embedding for a single text.
        
        Args:
            text: Text to embed
            task_type: Type of embedding task ("retrieval_document" or "retrieval_query")
            
        Returns:
            Embedding vector as list of floats
        """
        try:
            text = text.strip()
            if not text:
                logger.warning("Empty text provided for embedding")
                return []
            
            # Generate embedding using Gemini
            result = genai.embed_content(
                model=self.model_name,
                content=text,
                task_type=task_type
            )
            
            return result['embedding']
            
        except Exception as e:
            logger.error(f"Error generating embedding: {str(e)}")
            raise
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True
    )
    def embed_batch(
        self, 
        texts: List[str], 
        task_type: str = "retrieval_document",
        batch_size: int = 100
    ) -> List[List[float]]:
        """
        Generate embeddings for multiple texts with batching.
        
        Args:
            texts: List of texts to embed
            task_type: Type of embedding task
            batch_size: Number of texts to process in each batch
            
        Returns:
            List of embedding vectors
        """
        
        all_embeddings = []
        
        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            batch_embeddings = []
            
            for text in batch:
                try:
                    embedding = self.embed_text(text, task_type=task_type)
                    batch_embeddings.append(embedding)
                except Exception as e:
                    logger.error(f"Failed to embed text at index {i}: {str(e)}")
                    # Use zero vector as fallback
                    batch_embeddings.append([0.0] * self.embed_dim)
            
            all_embeddings.extend(batch_embeddings)
        
        return all_embeddings
    
    def embed_query(self, query: str) -> List[float]:
        """
        Generate embedding for a search query.
        
        Args:
            query: Search query text
            
        Returns:
            Embedding vector as list of floats
        """

        logger.info(f"Embedding query: {query[:100]}...")
        return self.embed_text(query, task_type="retrieval_query")
    
    def embed_documents(self, documents: List[str]) -> List[List[float]]:
        """
        Generate embeddings for documents.
        
        Args:
            documents: List of document texts
            
        Returns:
            List of embedding vectors
        """

        logger.info(f"Embedding {len(documents)} documents")
        return self.embed_batch(documents, task_type="retrieval_document")
    
    def get_embedding_dimension(self) -> int:
        """
        Get the dimension of embeddings produced by this model.
        
        Returns:
            Embedding dimension size
        """
        return self.embed_dim


def create_embedding_service(api_key: str, model_name: str = "models/text-embedding-004", embed_dim: int = 768) -> EmbeddingService:
    """
    Factory function to create an embedding service.
    
    Args:
        api_key: Google Gemini API key
        model_name: Name of the embedding model
        embed_dim: Dimension of the embedding vectors
        
    Returns:
        Configured EmbeddingService instance
    """
    return EmbeddingService(api_key=api_key, model_name=model_name, embed_dim=embed_dim)

