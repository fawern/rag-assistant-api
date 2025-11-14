
import logging
from typing import List, Dict
from pathlib import Path
import google.generativeai as genai
from PIL import Image
from tenacity import retry, stop_after_attempt, wait_exponential
from services.retrieval_service import RetrievalResult

logger = logging.getLogger(__name__)


def should_use_images(question: str) -> bool:
    """
    Automatically detect if a question needs image context or text context.
    
    Use IMAGES for:
    - Tables (weight, altitude, performance calculations)
    - Diagrams (panel scans, patterns, visual layouts)
    - Charts and graphs
    
    Use TEXT for:
    - Simple procedures and configurations
    - Text lookups (what does X mean, what is Y)
    
    Args:
        question: The user's question
        
    Returns:
        True if question needs image context, False for text-only
    """
    question_lower = question.lower()
    
    # Keywords that indicate need for visual/image context
    image_keywords = [
        'weight', 'altitude', 'temperature', 'calculate', 'calculating',
        'limit', 'performance', 'field length', 'pressure altitude',
        'oat', 'climb limit', 'takeoff weight', 'landing weight',
        'diagram', 'pattern', 'visual', 'scan', 'panel', 'chart',
        'graph', 'layout', 'looking at', 'shown', 'depicted',
        'flaps', 'runway', 'dry', 'wet',
    ]
    
    # Check if question contains any image keywords
    needs_images = any(keyword in question_lower for keyword in image_keywords)
    
    return needs_images


class GenerationService:
    
    def __init__(
        self,
        api_key: str,
        model_name: str = "gemini-1.5-flash",
        temperature: float = 0.1,
        max_tokens: int = 2048
    ):

        self.api_key = api_key
        self.model_name = model_name
        self.temperature = temperature
        self.max_tokens = max_tokens
        
        genai.configure(api_key=api_key)
        
        self.model = genai.GenerativeModel(model_name)
        
    
    def _create_context(self, retrieval_results: List[RetrievalResult]) -> str:
        """
        Create context string from retrieval results (for text-only mode).
        
        Args:
            retrieval_results: List of retrieved document chunks
            
        Returns:
            Formatted context string
        """
        context_parts = []
        
        for idx, result in enumerate(retrieval_results, 1):
            context_parts.append(f"[Source {idx} - Page {result.page_number}]\n{result.text}\n")
        
        return "\n".join(context_parts)
    
    def _load_page_images(self, retrieval_results: List[RetrievalResult]) -> Dict[int, Image.Image]:
        """
        Load unique page images from retrieval results.
        
        Args:
            retrieval_results: List of retrieved document chunks
            
        Returns:
            Dictionary mapping page numbers to PIL Images
        """
        page_images = {}
        
        for result in retrieval_results:
            page_num = result.page_number
            image_path = result.image_path
            
            # Skip if already loaded or no image path
            if page_num in page_images or not image_path:
                continue
            
            try:
                if Path(image_path).exists():
                    img = Image.open(image_path)
                    page_images[page_num] = img
                else:
                    logger.warning(f"Image not found for page {page_num}: {image_path}")
            except Exception as e:
                logger.error(f"Error loading image for page {page_num}: {str(e)}")
        
        return page_images
    
    def _create_prompt(self, query: str, context: str = None, use_images: bool = False) -> str:
        """
        Create prompt for the language model.
        
        Args:
            query: User's question
            context: Retrieved context from documents (for text-only mode)
            use_images: Whether images are being provided
            
        Returns:
            Formatted prompt string
        """
        if use_images:
            # Multimodal prompt
            prompt = f"""You are a Boeing 737 technical assistant. Answer based ONLY on the page images shown.

FOR TABLES:
- Find correct row (check row label)
- Find correct column (check column header)  
- Read value at intersection - VERIFY it's the right cell
- Apply multipliers: "(1000 KG)" means ×1000
- Include units

FOR DIAGRAMS:
- Read legend first (what does each symbol mean?)
- Find the area mentioned
- Match symbol to legend

ANSWER: Direct answer only. 1-2 sentences. Be precise with numbers and units.

QUESTION: {query}

Answer:"""
        else:
            # Text-only prompt
            prompt = f"""You are a Boeing 737 technical assistant. Answer based ONLY on the context below.

RULES:
- Read carefully (watch for IF/WHEN/THEN, NOT, roles like PF/PNF)
- Use ONLY information from context
- Be concise: 1-2 sentences for facts, 2-3 for procedures
- If info missing, say so clearly
- Use exact manual terminology

CONTEXT:
{context}

QUESTION: {query}

Answer:"""
        return prompt
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True
    )
    def generate_answer(
        self,
        query: str,
        retrieval_results: List[RetrievalResult],
        use_images: bool = True
    ) -> str:
        """
        Generate an answer based on query and retrieval results.
        Supports both text-only and multimodal (text + images) generation.
        
        Args:
            query: User's question
            retrieval_results: Retrieved relevant document chunks
            use_images: Whether to use page images for generation (multimodal mode)
            
        Returns:
            Generated answer text
        """
        logger.info(f"Generating answer for query: {query[:100]}...")
        logger.info(f"Generation mode: {'Multimodal (images)' if use_images else 'Text-only'}")
        
        try:
            if use_images:
                # Multimodal generation with images
                page_images = self._load_page_images(retrieval_results)
                
                if not page_images:
                    logger.warning("No images available, falling back to text-only mode")
                    use_images = False
                else:
                    prompt = self._create_prompt(query, use_images=True)
                    
                    content = [prompt]
                    for page_num in sorted(page_images.keys()):
                        content.append(page_images[page_num])
                    
                    response = self.model.generate_content(
                        content,
                        generation_config=genai.GenerationConfig(
                            temperature=self.temperature,
                            max_output_tokens=self.max_tokens,
                        )
                    )
                    
                    answer = response.text.strip()
                    logger.info(f"Successfully generated multimodal answer ({len(answer)} characters)")
                    return answer
            
            # Text-only generation (fallback or explicitly requested)
            context = self._create_context(retrieval_results)
            prompt = self._create_prompt(query, context, use_images=False)
            
            response = self.model.generate_content(
                prompt,
                generation_config=genai.GenerationConfig(
                    temperature=self.temperature,
                    max_output_tokens=self.max_tokens,
                )
            )
            
            answer = response.text.strip()
            logger.info(f"Successfully generated text-only answer ({len(answer)} characters)")
            return answer
            
        except Exception as e:
            logger.error(f"Error generating answer: {str(e)}")
            raise
    
    def generate_grounded_response(
        self,
        query: str,
        retrieval_results: List[RetrievalResult],
        pages: List[int],
        use_images: bool = None
    ) -> Dict[str, any]:
        """
        Generate a complete grounded response with answer and page citations.
        
        Args:
            query: User's question
            retrieval_results: Retrieved relevant document chunks
            pages: List of unique page numbers
            use_images: Whether to use page images for generation (multimodal mode).
                       If None, will auto-detect based on question content.
            
        Returns:
            Dictionary with 'answer' and 'pages' keys
        """
        logger.info(f"Generating grounded response for query: {query[:100]}...")
        
        # Auto-detect if use_images is not specified
        if use_images is None:
            use_images = should_use_images(query)
            logger.info(f"Auto-detected context type: {'IMAGE' if use_images else 'TEXT'}")
        
        try:
            answer = self.generate_answer(query, retrieval_results, use_images=use_images)
            
            context_type = "IMAGE" if use_images else "TEXT"
            response = {
                "answer": answer,
                "pages": pages,
                "used_images": use_images,
                "context_type": context_type
            }
            
            return response
            
        except Exception as e:
            logger.error(f"Error generating grounded response: {str(e)}")
            return {
                "answer": "I apologize, but I encountered an error while generating the answer. Please try again.",
                "pages": []
            }
    
    def validate_response_quality(self, answer: str) -> bool:
        """
        Validate the quality of generated answer.
        
        Args:
            answer: Generated answer text
            
        Returns:
            True if answer meets quality criteria
        """
        if len(answer) < 20:
            return False
        
        error_patterns = [
            "i cannot",
            "i don't have",
            "i'm unable",
            "error occurred"
        ]
        
        answer_lower = answer.lower()
        if any(pattern in answer_lower for pattern in error_patterns):
            logger.warning("Answer contains error patterns")
            return False
        
        return True


def create_generation_service(
    api_key: str,
    model_name: str = "gemini-1.5-flash",
    temperature: float = 0.1,
    max_tokens: int = 2048
) -> GenerationService:
    """
    Factory function to create a generation service.
    
    Args:
        api_key: Google Gemini API key
        model_name: Name of the language model
        temperature: Sampling temperature
        max_tokens: Maximum tokens in response
        
    Returns:
        Configured GenerationService instance
    """
    return GenerationService(
        api_key=api_key,
        model_name=model_name,
        temperature=temperature,
        max_tokens=max_tokens
    )

