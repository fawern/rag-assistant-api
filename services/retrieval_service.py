"""
Retrieval Service
Manages vector database operations using Qdrant.
Handles indexing, searching, and retrieving relevant document chunks.
"""

import logging
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance, 
    VectorParams, 
    PointStruct,
    SearchParams,
    Filter,
    FieldCondition,
    MatchValue
)
from qdrant_client.http import models

logger = logging.getLogger(__name__)


@dataclass
class RetrievalResult:
    text: str
    page_number: int
    score: float
    chunk_id: str
    metadata: Dict
    image_path: str = None 


class RetrievalService:

    def __init__(
        self,
        host: str = "localhost",
        port: int = 6333,
        collection_name: str = "boeing_737_manual",
        vector_size: int = 768,
        use_memory: bool = True
    ):
        """
        Service for managing vector search using Qdrant.
        Handles document indexing and semantic search operations.
        
        Args:
            host: Qdrant server host
            port: Qdrant server port
            collection_name: Name of the collection to use
            vector_size: Dimension of embedding vectors
            use_memory: Whether to use in-memory storage (for development)
        """
        self.collection_name = collection_name
        self.vector_size = vector_size
        
        if use_memory:
            logger.info("Initializing Qdrant with in-memory storage")
            self.client = QdrantClient(":memory:")
        else:
            logger.info("Initializing Qdrant with local persistent storage: ./qdrant_storage")
            self.client = QdrantClient(path="./qdrant_storage")
        
        logger.info(f"RetrievalService initialized with collection: {collection_name}")
    
    def create_collection(self, recreate: bool = False) -> None:
        """
        Create or recreate the vector collection.
        
        Args:
            recreate: Whether to delete existing collection and create new one
        """
        try:
            # Check if collection exists
            collections = self.client.get_collections().collections
            collection_exists = any(c.name == self.collection_name for c in collections)
            
            if collection_exists:
                if recreate:
                    logger.info(f"Deleting existing collection: {self.collection_name}")
                    self.client.delete_collection(collection_name=self.collection_name)
                else:
                    logger.info(f"Collection {self.collection_name} already exists")
                    return
            
            # Create new collection
            logger.info(f"Creating collection: {self.collection_name}")
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=self.vector_size,
                    distance=Distance.COSINE
                )
            )
            logger.info(f"Collection {self.collection_name} created successfully")
            
        except Exception as e:
            logger.error(f"Error creating collection: {str(e)}")
            raise
    
    def index_documents(
        self,
        texts: List[str],
        embeddings: List[List[float]],
        page_numbers: List[int],
        chunk_ids: List[str],
        metadata_list: List[Dict],
        image_paths: List[str] = None
    ) -> None:
        """
        Index documents into Qdrant vector database.
        
        Args:
            texts: List of text chunks
            embeddings: List of embedding vectors
            page_numbers: List of page numbers for each chunk
            chunk_ids: List of unique chunk identifiers
            metadata_list: List of metadata dictionaries
            image_paths: List of image paths for each chunk (optional)
        """
        
        try:
            if image_paths is None:
                image_paths = [None] * len(texts)
            
            # Prepare points for insertion
            points = []
            for idx, (text, embedding, page_num, chunk_id, metadata, image_path) in enumerate(
                zip(texts, embeddings, page_numbers, chunk_ids, metadata_list, image_paths)
            ):
                payload = {
                    "text": text,
                    "page_number": page_num,
                    "chunk_id": chunk_id,
                    **metadata
                }
                
                if image_path:
                    payload["image_path"] = image_path
                
                point = PointStruct(
                    id=idx,
                    vector=embedding,
                    payload=payload
                )
                points.append(point)
            
            # Upload points in batches
            batch_size = 100
            for i in range(0, len(points), batch_size):
                batch = points[i:i + batch_size]
                self.client.upsert(
                    collection_name=self.collection_name,
                    points=batch
                )

        except Exception as e:
            logger.error(f"Error indexing documents: {str(e)}")
            raise
    
    def search(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        score_threshold: Optional[float] = None
    ) -> List[RetrievalResult]:
        """
        Search for relevant documents using vector similarity.
        
        Args:
            query_embedding: Query embedding vector
            top_k: Number of top results to return
            score_threshold: Minimum similarity score threshold
            
        Returns:
            List of RetrievalResult objects
        """
        
        try:
            search_result = self.client.search(
                collection_name=self.collection_name,
                query_vector=query_embedding,
                limit=top_k,
                score_threshold=score_threshold
            )
            
            # Convert results to RetrievalResult objects
            results = []
            for hit in search_result:
                result = RetrievalResult(
                    text=hit.payload.get("text", ""),
                    page_number=hit.payload.get("page_number", 0),
                    score=hit.score,
                    chunk_id=hit.payload.get("chunk_id", ""),
                    metadata=hit.payload,
                    image_path=hit.payload.get("image_path")
                )
                results.append(result)
            
            logger.info(f"Found {len(results)} results")
            return results
            
        except Exception as e:
            logger.error(f"Error during search: {str(e)}")
            raise
    
    def get_unique_pages(self, results: List[RetrievalResult]) -> List[int]:
        """
        Extract unique page numbers from retrieval results, sorted by relevance.
        
        Args:
            results: List of retrieval results
            
        Returns:
            List of unique page numbers, sorted by highest relevance score
        """
        # Track pages with their best scores
        page_scores = {}
        for result in results:
            page_num = result.page_number
            if page_num not in page_scores or result.score > page_scores[page_num]:
                page_scores[page_num] = result.score
        
        sorted_pages = sorted(page_scores.items(), key=lambda x: x[1], reverse=True)
        return [page for page, _ in sorted_pages]
    
    def get_page_scores(self, results: List[RetrievalResult]) -> Dict[int, float]:
        """
        Extract page scores from retrieval results.
        
        Args:
            results: List of retrieval results
            
        Returns:
            Dictionary mapping page numbers to their highest similarity scores
        """
        # Track pages with their best scores
        page_scores = {}
        for result in results:
            page_num = result.page_number
            if page_num not in page_scores or result.score > page_scores[page_num]:
                page_scores[page_num] = result.score
        
        return page_scores
    
    def search_with_pages(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        score_threshold: Optional[float] = None
    ) -> Tuple[List[RetrievalResult], List[int], Dict[int, float]]:
        """
        Search and return results, unique page numbers, and page scores.
        
        Args:
            query_embedding: Query embedding vector
            top_k: Number of top results to return
            score_threshold: Minimum similarity score threshold
            
        Returns:
            Tuple of (retrieval results, unique page numbers, page scores dictionary)
        """
        results = self.search(query_embedding, top_k, score_threshold)
        pages = self.get_unique_pages(results)
        page_scores = self.get_page_scores(results)
        return results, pages, page_scores
    
    def get_collection_info(self) -> Dict:
        """
        Get information about the current collection.
        
        Returns:
            Dictionary with collection information
        """
        try:
            info = self.client.get_collection(collection_name=self.collection_name)
            return {
                "name": self.collection_name,
                "vectors_count": info.vectors_count,
                "points_count": info.points_count,
                "status": info.status
            }
        except Exception as e:
            logger.error(f"Error getting collection info: {str(e)}")
            return {}


def create_retrieval_service(
    host: str = "localhost",
    port: int = 6333,
    collection_name: str = "boeing_737_manual",
    vector_size: int = 768,
    use_memory: bool = True
) -> RetrievalService:
    """
    Factory function to create a retrieval service.
    
    Args:
        host: Qdrant server host
        port: Qdrant server port
        collection_name: Name of the collection
        vector_size: Dimension of embedding vectors
        use_memory: Whether to use in-memory storage
        
    Returns:
        Configured RetrievalService instance
    """
    return RetrievalService(
        host=host,
        port=port,
        collection_name=collection_name,
        vector_size=vector_size,
        use_memory=use_memory
    )

