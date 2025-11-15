# Boeing 737 Manual RAG Service

A Multimodal Retrieval-Augmented Generation (RAG) API service that provides accurate, grounded answers to questions about the Boeing 737 Technical Manual with page-level citations. The service automatically detects whether to use text or image context based on the question type.

## Overview

This service processes the Boeing 737 Manual PDF, creates embeddings of document chunks, stores them in a vector database, and uses Google Gemini models to generate contextually accurate responses with specific page references.

## Multimodal Support

The service features intelligent context detection that automatically determines the optimal way to answer each question:

**Text Context Mode**
- Used for procedural questions, definitions, and system descriptions
- Processes retrieved text chunks from the manual
- Example questions: "What are the electrical system components?", "How do I configure the autopilot?"

**Image Context Mode**
- Automatically activated for questions requiring visual interpretation
- Uses actual page images instead of text chunks for generation
- Handles tables, charts, diagrams, and performance data
- Example questions: "What is the maximum takeoff weight at 5000 ft?", "Show me the panel scan pattern"

**Auto-Detection Keywords**
The system detects when to use images based on keywords such as:
- Performance data: weight, altitude, temperature, limit, field length, pressure altitude
- Calculations: calculate, calculating, performance
- Visual elements: diagram, pattern, chart, graph, layout, panel, scan
- Aircraft operations: flaps, runway, dry, wet, takeoff weight, landing weight

**Manual Override**
You can explicitly specify the context mode by setting `use_images: true` or `use_images: false` in the request. Setting `use_images: null` enables auto-detection (default behavior).

### How It Works

**Request Flow:**

1. User sends question to `/query` endpoint
2. Query is embedded using Gemini embedding model
3. Vector similarity search retrieves top-k relevant chunks with page numbers
4. Generation service calls `should_use_images(question)` to detect context mode
5. Based on detection:
   - **TEXT Mode**: Formats retrieved text chunks as context, uses text_prompt template
   - **IMAGE Mode**: Loads corresponding page images from disk, uses image_prompt template
6. Gemini model generates answer from either text context or page images
7. Response includes answer, page numbers, and context type used

**Implementation Details:**

The `should_use_images()` function in `generation_service.py` performs keyword matching:

```python
def should_use_images(question: str) -> bool:
    question_lower = question.lower()
    needs_images = any(keyword in question_lower for keyword in settings.image_keywords)
    return needs_images
```

When images are used, the system constructs multimodal input:

```python
content = [prompt]  # Text prompt with instructions
for page_num in sorted(page_images.keys()):
    content.append(page_images[page_num])  # Add PIL Image objects
response = model.generate_content(content)
```

This allows Gemini to directly "see" the pages and read tables, charts, and diagrams.

## Architecture

The service is organized into four main components:

- **Document Processor**: Extracts text and images from the PDF, splits content into semantic chunks
- **Embedding Service**: Generates vector embeddings using Google Gemini embedding models
- **Retrieval Service**: Manages Qdrant vector database for efficient similarity search
- **Generation Service**: Produces grounded answers using Google Gemini with automatic context detection (text vs image-based)

## Why We Used Qdrant

We selected Qdrant as the vector database for this project because it provides the optimal balance of performance, offline capability, and hybrid retrieval required for a technical manual RAG system.

Key reasons:

**Fully Offline Operation**
Qdrant runs locally with no internet dependency, ensuring compliance with the challenge requirement of avoiding managed RAG services. It can operate in-memory or persist data on disk, making it ideal for air-gapped or on-device environments.

**High-Performance Similarity Search**
Qdrant's HNSW (Hierarchical Navigable Small World) index delivers fast and accurate vector similarity search even across hundreds of thousands of chunks, ensuring low-latency retrieval for real-time question answering.

**Hybrid Retrieval (Dense + Sparse)**
The Boeing 737 Manual contains both natural language and structured technical content (tables, acronyms, checklists). Qdrant natively supports hybrid search, combining semantic and keyword-based similarity for higher retrieval precision.

**Rich Metadata and Filtering**
Each chunk is stored with detailed metadata (page number, section, content type), and Qdrant's payload filtering allows retrieving context selectively (e.g., only table-based chunks or specific sections).

**Multimodal Ready**
Qdrant supports named vectors, enabling the storage of both text and image embeddings within the same collection. This is critical for our multimodal RAG architecture, which uses text for procedural questions and image embeddings for diagram-based queries.

**Simple Integration & Open Source**
It integrates seamlessly with Python via the official qdrant-client library, requires minimal setup, and can be easily containerized or embedded for local development.

In summary, Qdrant was chosen because it is lightweight, fast, open-source, fully offline, and supports hybrid multimodal retrieval—all essential for building an accurate and reliable Retrieval-Augmented Generation system over a highly technical, schema-heavy aviation manual.

## Features

- **Multimodal RAG**: Automatically switches between text and image context based on question type
- **Intelligent Context Detection**: Keyword-based classification determines optimal context mode
- **Page-Level Citations**: Every answer includes specific page numbers with confidence scores
- **Dual Prompt System**: Specialized prompts for text-based vs image-based generation
- **Visual Content Processing**: Extracts and processes tables, charts, and diagrams from PDF pages
- **REST API**: Clean endpoints with comprehensive request/response models
- **Health Monitoring**: Service health check with database statistics
- **Interactive Documentation**: Auto-generated Swagger UI for API testing

## Prerequisites

- Python 3.8+
- Google Gemini API Key
- Qdrant vector database (runs in-memory by default)
- Boeing B737 Manual.pdf file

## Installation

1. Clone the repository:
```
git clone https://github.com/fawern/rag-assistant-api.git
cd rag-assistant-api
```

2. Install dependencies:
```
pip install -r requirements.txt
```

3. Create a `.env` file in the project root:
```
GEMINI_API_KEY=api-key-here
```

4. Ensure the `Boeing B737 Manual.pdf` file is in the project root directory

5. Configure settings in `config.toml` if needed (default settings are optimized for the task)

## Setup

Initialize the vector database by processing the PDF:
```
python initialize_db.py
```

This will:
- Extract text from all 146 pages and save full-resolution page images
- Create semantic chunks with overlap for context preservation
- Generate embeddings for each chunk using Gemini embedding model
- Store image paths in metadata for multimodal generation
- Index everything (text embeddings + metadata with image paths) in the Qdrant vector database

This process takes approximately 5-10 minutes depending on your machine and API rate limits. Page images are saved to the `page_images/` directory.

## Usage

Start the API server:
```
python main.py
```

The server will start on `http://localhost:8000` by default.

For detailed API documentation with code examples, see [API_REFERENCE.md](API_REFERENCE.md).

### API Endpoints

**POST /query**

Send a question and receive an answer with page references.

Request (with auto-detection):
```json
{
  "question": "What is the maximum takeoff weight at 5000 ft pressure altitude?",
  "use_images": null
}
```

Response:
```json
{
  "answer": "The answer based on the manual...",
  "pages": [45, 46],
  "page_scores": {"45": 0.85, "46": 0.78},
  "used_images": true,
  "context_type": "IMAGE"
}
```

**GET /health**

Check service status and database information.

**GET /docs**

Interactive API documentation (Swagger UI).

For complete API documentation with detailed examples, see [API_REFERENCE.md](API_REFERENCE.md).

### Example Queries

Text Context Mode (procedural question):
```bash
curl -X POST "http://localhost:8000/query" \
     -H "Content-Type: application/json" \
     -d '{"question": "What are the electrical system components?"}'
```

Image Context Mode (performance data):
```bash
curl -X POST "http://localhost:8000/query" \
     -H "Content-Type: application/json" \
     -d '{"question": "Calculate the takeoff weight limit at 10000 ft altitude and 30C temperature"}'
```

Manual override to force text mode:
```bash
curl -X POST "http://localhost:8000/query" \
     -H "Content-Type: application/json" \
     -d '{"question": "What is the weight limit?", "use_images": false}'
```

## Configuration

Key settings in `config.toml`:

- **Model Selection**: Gemini model for generation and embeddings (gemini-2.5-pro-preview-03-25)
- **Chunking**: chunk_size (1700), chunk_overlap (360)
- **Retrieval**: top_k_results (2), similarity_threshold (0.7)
- **Generation**: temperature (0.1), max_tokens (2048)
- **Context Detection**: image_keywords list for automatic context mode detection
- **Prompts**: Separate prompts for text_prompt and image_prompt with specialized instructions

## Evaluation

Run the evaluation script to test against the sample questions:
```
python evaluate.py
```

Results are saved in the `evaluation_results/` directory with metrics including retrieval accuracy and page-level precision.

## Technical Approach

### Challenges and Solutions

**Challenge 1: Page Attribution Accuracy**

The primary evaluation metric is retrieval accuracy - returning only relevant pages without noise.

Solution: Implemented a multi-level approach:
- Semantic chunking with overlap to preserve context across page boundaries
- Configurable similarity thresholds to filter low-confidence results
- Page-level aggregation that tracks which pages contributed to the answer
- Optimized top_k and threshold values through systematic evaluation

**Challenge 2: Handling Visual Content**

Many questions about performance data, limits, and diagrams require reading tables and charts. Text extraction alone cannot capture the spatial relationships in tables or the visual elements in diagrams.

Solution - Multimodal RAG with Intelligent Context Detection:

**Architecture:**
- During initialization, extract and save full-resolution page images alongside text chunks
- Store image paths in vector database metadata linked to each chunk
- Implement `should_use_images()` function in generation service for automatic detection

**Context Detection Logic:**
```
Question contains keywords → Use IMAGE mode → Load page images → Multimodal generation
Question is procedural     → Use TEXT mode  → Use text chunks → Text-only generation
```

**Keyword-Based Classification:**
The system maintains a configurable list of keywords (stored in config.toml) that indicate visual content requirements:
- Performance calculations: weight, altitude, temperature, limit, calculate
- Visual elements: diagram, pattern, chart, graph, layout, panel
- Specific operations: flaps, runway, takeoff, landing

**Dual Prompt System:**
- Text Prompt: Emphasizes careful reading of IF/THEN conditions, roles (PF/PNF), and procedures
- Image Prompt: Provides explicit instructions for reading tables (rows, columns, multipliers) and diagrams (legends, symbols)

**Fallback Mechanism:**
If images are requested but unavailable, the system automatically falls back to text-only mode, ensuring robustness

**Impact:**
This approach dramatically improves accuracy for performance data questions, which often involve complex tables with multiple dimensions (altitude, temperature, weight, flap settings). The model can directly interpret the visual layout rather than relying on imperfect text extraction.

**Challenge 3: Answer Grounding**

Ensuring responses are factual and directly supported by the manual.

Solution:
- Low temperature (0.1) for deterministic, factual responses
- Strict prompts that enforce manual terminology and forbid speculation
- Context-only answering with explicit instructions to state when information is missing
- Attention to conditional language (IF/WHEN/THEN) and roles (PF/PNF)

## Dependencies

Core libraries:
- fastapi: REST API framework
- google-generativeai: Gemini models for embedding and multimodal generation
- qdrant-client: Vector database for semantic search
- PyMuPDF: PDF processing with high-quality image extraction
- Pillow: Image loading and processing for multimodal context
- pydantic: Request/response validation
- tenacity: Retry logic for API calls

See `requirements.txt` for complete list.

## License

This project was developed as part of a technical assessment. All rights retained by the developer.
