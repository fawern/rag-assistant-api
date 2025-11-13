from pydantic import BaseModel, Field
from typing import List, Dict


class QueryRequest(BaseModel):
    question: str = Field(
        description="The question to ask about the Boeing 737 Manual",
        min_length=1,
        max_length=1000
    )
    use_images: bool = Field(
        default=None,
        description="Whether to use images (True) or text (False). If None (default), auto-detects based on question."
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "question": "What is the maximum operating altitude for the Boeing 737?",
                "use_images": None
            }
        }


class QueryResponse(BaseModel):
    answer: str = Field(description="The answer to the user's question based on the manual")
    pages: List[int] = Field(description="Array of 1-based page numbers from the PDF that support the answer")
    page_scores: Dict[int, float] = Field(default_factory=dict, description="Similarity scores for each retrieved page (page_number -> score)")
    used_images: bool = Field(default=None, description="Whether images were used for generation (True=images, False=text)")
    context_type: str = Field(default=None, description="Type of context used ('IMAGE' or 'TEXT')")
    
    class Config:
        json_schema_extra = {
            "example": {
                "answer": "The maximum operating altitude for the Boeing 737 is 41,000 feet.",
                "pages": [15, 23, 87],
                "page_scores": {15: 0.85, 23: 0.82, 87: 0.79},
                "used_images": True,
                "context_type": "IMAGE"
            }
        }


class HealthResponse(BaseModel):
    status: str
    message: str
    collection_info: dict = {}

