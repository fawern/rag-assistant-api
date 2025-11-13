import logging
from fastapi import APIRouter, HTTPException, Depends
from api.models import QueryRequest, QueryResponse, HealthResponse
from services.embedding_service import EmbeddingService
from services.retrieval_service import RetrievalService
from services.generation_service import GenerationService
from config.settings import settings

logger = logging.getLogger(__name__)

router = APIRouter()

embedding_service: EmbeddingService = None
retrieval_service: RetrievalService = None
generation_service: GenerationService = None


def set_services( emb_service: EmbeddingService, ret_service: RetrievalService, gen_service: GenerationService):
    """
    Set global service instances.
    Called during application startup.
    """
    global embedding_service, retrieval_service, generation_service
    embedding_service = emb_service
    retrieval_service = ret_service
    generation_service = gen_service


@router.post("/query", response_model=QueryResponse)
async def query(request: QueryRequest) -> QueryResponse:
    """
    Main endpoint for querying the Boeing 737 Manual.
    
    Takes a question and returns an answer with page references.
    
    Args:
        request: QueryRequest with the user's question
        
    Returns:
        QueryResponse with answer and page numbers
    """
    try:
        logger.info(f"Received query: {request.question}")
        
        # Validate services are initialized
        if not all([embedding_service, retrieval_service, generation_service]):
            raise HTTPException(
                status_code=503,
                detail="Services not initialized. Please ensure the system is fully started."
            )
        
        # Step 1: Embed the query
        query_embedding = embedding_service.embed_query(request.question)
        
        # Step 2: Retrieve relevant documents
        retrieval_results, pages, page_scores = retrieval_service.search_with_pages(
            query_embedding=query_embedding,
            top_k=settings.top_k_results,
            score_threshold=settings.similarity_threshold
        )
        
        # Check if any results were found
        if not retrieval_results:
            return QueryResponse(
                answer="I couldn't find relevant information.",
                pages=[],
                page_scores={}
            )
        
        # Step 3: Generate grounded answer (auto-detects context if use_images is None)
        response = generation_service.generate_grounded_response(
            query=request.question,
            retrieval_results=retrieval_results,
            pages=pages,
            use_images=request.use_images
        )
        
        context_info = f"(context: {response.get('context_type', 'unknown')})"
        logger.info(f"Successfully processed query with {len(pages)} page references {context_info}")
        
        return QueryResponse(
            answer=response["answer"],
            pages=response["pages"],
            page_scores=page_scores,
            used_images=response.get("used_images"),
            context_type=response.get("context_type")
        )
        
    except Exception as e:
        logger.error(f"Error processing query: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"An error occurred while processing your request: {str(e)}")


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """
    Health check endpoint.
    
    Returns service status and collection information.
    """
    try:
        # Check if services are initialized
        if not all([embedding_service, retrieval_service, generation_service]):
            return HealthResponse(
                status="unhealthy",
                message="Services not fully initialized",
                collection_info={}
            )
        
        collection_info = retrieval_service.get_collection_info()
        
        return HealthResponse(
            status="healthy",
            message="All services operational",
            collection_info=collection_info
        )
        
    except Exception as e:
        logger.error(f"Health check failed: {str(e)}")
        return HealthResponse(
            status="unhealthy",
            message=str(e),
            collection_info={}
        )


@router.get("/")
async def root():
    return {
        "service": "Boeing 737 Manual RAG API",
        "version": settings.api_version,
        "endpoints": {
            "query": "/query - POST - Ask questions about the Boeing 737 Manual",
            "health": "/health - GET - Check service health",
            "docs": "/docs - GET - Interactive API documentation"
        }
    }

