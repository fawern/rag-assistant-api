# API Reference

Complete API documentation for the Boeing 737 Manual RAG Service.

## Base URL

```
http://localhost:8000
```

## Authentication

No authentication required. The API uses the Gemini API key configured in the server's environment variables.

## Endpoints

### 1. Query the Manual

Ask questions about the Boeing 737 Manual and receive answers with page citations.

**Endpoint:** `POST /query`

**Request Body:**

| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| question | string | Yes | - | The question to ask (1-1000 characters) |
| use_images | boolean | No | null | Context mode: true (images), false (text), null (auto-detect) |

**Response:**

| Field | Type | Description |
|-------|------|-------------|
| answer | string | Generated answer based on the manual |
| pages | array[int] | Page numbers that support the answer |
| page_scores | object | Similarity scores for each page (page_number: score) |
| used_images | boolean | Whether images were used for generation |
| context_type | string | Context type used: "IMAGE" or "TEXT" |

**Example Request (Auto-detect context):**

```json
{
  "question": "What is the maximum operating altitude for the Boeing 737?",
  "use_images": null
}
```

**Example Response:**

```json
{
  "answer": "The maximum operating altitude for the Boeing 737 is 41,000 feet.",
  "pages": [15, 23],
  "page_scores": {
    "15": 0.85,
    "23": 0.82
  },
  "used_images": false,
  "context_type": "TEXT"
}
```

**Example Request (Force image context):**

```json
{
  "question": "What is the takeoff weight limit at 5000 ft altitude?",
  "use_images": true
}
```

**Example Response:**

```json
{
  "answer": "At 5000 ft pressure altitude with standard temperature, the maximum takeoff weight is 79,010 kg.",
  "pages": [67],
  "page_scores": {
    "67": 0.91
  },
  "used_images": true,
  "context_type": "IMAGE"
}
```

### 2. Health Check

Check the service status and database information.

**Endpoint:** `GET /health`

**Response:**

| Field | Type | Description |
|-------|------|-------------|
| status | string | Service status: "healthy" or "unhealthy" |
| message | string | Status message |
| collection_info | object | Vector database information |

**Example Response:**

```json
{
  "status": "healthy",
  "message": "All services operational",
  "collection_info": {
    "name": "boeing_737_manual",
    "vectors_count": 450,
    "points_count": 450,
    "status": "green"
  }
}
```

### 3. Root

Get basic service information.

**Endpoint:** `GET /`

**Example Response:**

```json
{
  "service": "Boeing 737 Manual RAG API",
  "version": "1.0.0",
  "endpoints": {
    "query": "/query - POST - Ask questions about the Boeing 737 Manual",
    "health": "/health - GET - Check service health",
    "docs": "/docs - GET - Interactive API documentation"
  }
}
```

### 4. Interactive Documentation

Access auto-generated Swagger UI for testing the API.

**Endpoint:** `GET /docs`

Opens an interactive web interface where you can test all endpoints directly in your browser.

## Code Examples

### cURL

**Query with auto-detection:**

```bash
curl -X POST "http://localhost:8000/query" \
     -H "Content-Type: application/json" \
     -d '{
       "question": "What are the electrical system components?",
       "use_images": null
     }'
```

**Query with forced text context:**

```bash
curl -X POST "http://localhost:8000/query" \
     -H "Content-Type: application/json" \
     -d '{
       "question": "How do I configure the autopilot?",
       "use_images": false
     }'
```

**Health check:**

```bash
curl -X GET "http://localhost:8000/health"
```

### Python

**Using requests library:**

```python
import requests

url = "http://localhost:8000/query"
payload = {
    "question": "What is the maximum takeoff weight?",
    "use_images": None 
}

response = requests.post(url, json=payload)
data = response.json()

print(f"Answer: {data['answer']}")
print(f"Pages: {data['pages']}")
print(f"Context: {data['context_type']}")
```

**Complete example with error handling:**

```python
import requests

def query_manual(question, use_images=None):
    url = "http://localhost:8000/query"
    
    try:
        response = requests.post(
            url,
            json={"question": question, "use_images": use_images},
            timeout=30
        )
        response.raise_for_status()
        return response.json()
    
    except requests.exceptions.Timeout:
        print("Request timed out")
        return None
    except requests.exceptions.RequestException as e:
        print(f"Error: {e}")
        return None

result = query_manual("What is the engine thrust rating?")
if result:
    print(f"Answer: {result['answer']}")
    print(f"Source pages: {', '.join(map(str, result['pages']))}")
```

### JavaScript (Node.js)

**Using fetch:**

```javascript
const fetch = require('node-fetch');

async function queryManual(question, useImages = null) {
    const url = 'http://localhost:8000/query';
    
    try {
        const response = await fetch(url, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                question: question,
                use_images: useImages
            })
        });
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        const data = await response.json();
        return data;
    } catch (error) {
        console.error('Error querying manual:', error);
        return null;
    }
}

queryManual('What is the fuel capacity?')
    .then(result => {
        if (result) {
            console.log('Answer:', result.answer);
            console.log('Pages:', result.pages);
            console.log('Context:', result.context_type);
        }
    });
```

### JavaScript (Browser)

```javascript
async function queryManual(question) {
    const response = await fetch('http://localhost:8000/query', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({
            question: question,
            use_images: null
        })
    });
    
    const data = await response.json();
    return data;
}

queryManual('What is the maximum landing weight?')
    .then(data => {
        console.log('Answer:', data.answer);
        console.log('Source Pages:', data.pages);
    })
    .catch(error => console.error('Error:', error));
```

## Error Handling

### HTTP Status Codes

| Status Code | Description |
|-------------|-------------|
| 200 | Success |
| 422 | Validation Error (invalid request format) |
| 500 | Internal Server Error |
| 503 | Service Unavailable (services not initialized) |

### Error Response Format

```json
{
  "detail": "Error message describing what went wrong"
}
```

### Common Error Scenarios

**1. Service not initialized:**

```json
{
  "detail": "Services not initialized. Please ensure the system is fully started."
}
```

**2. Invalid request (missing question):**

```json
{
  "detail": [
    {
      "loc": ["body", "question"],
      "msg": "field required",
      "type": "value_error.missing"
    }
  ]
}
```

**3. Question too long:**

```json
{
  "detail": [
    {
      "loc": ["body", "question"],
      "msg": "ensure this value has at most 1000 characters",
      "type": "value_error.any_str.max_length"
    }
  ]
}
```

## Context Detection

The API automatically detects whether to use text or image context based on keywords in your question.

**Image context is used for questions containing:**
- Performance data: weight, altitude, temperature, limit, field length
- Calculations: calculate, calculating, performance
- Visual elements: diagram, pattern, chart, graph, layout, panel
- Operations: flaps, runway, takeoff, landing

**Text context is used for:**
- Procedural questions: "How do I...", "What steps..."
- Definitions: "What is...", "What does... mean"
- System descriptions: "What are the components..."

**Override auto-detection:**
- Set `use_images: true` to force image context
- Set `use_images: false` to force text context
- Set `use_images: null` for automatic detection (recommended)

## Page References

All responses include page numbers from the original PDF (1-based indexing). Use these to verify the information in the source manual.

The `page_scores` field provides similarity scores (0-1 range) indicating how relevant each page is to your question. Higher scores mean higher relevance.

## Rate Limiting

Currently, no rate limiting is implemented. For production use, consider implementing rate limiting based on your requirements.

## Support

For issues or questions:
- Check the interactive documentation at `/docs`
- Review the logs in `rag_service.log`
- Ensure the vector database is initialized with `python initialize_db.py`

