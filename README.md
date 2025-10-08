# BookRAG - Local Document Q&A System

A production-ready Retrieval-Augmented Generation (RAG) system for querying PDF documents using local AI models. Built with FastAPI, PostgreSQL with pgvector, and Ollama for completely private, API-key-free operation.

## Features

- **Local AI Models**: Uses Ollama (llama3.2:3b) - no cloud, no API keys, complete privacy
- **Vector Search**: PostgreSQL with pgvector extension for efficient similarity search
- **Async Processing**: Background document ingestion with RabbitMQ
- **Caching**: Redis integration for faster response times
- **REST API**: Clean FastAPI interface with automatic documentation
- **Docker Support**: Easy deployment with docker-compose

## Architecture

```
User Query → FastAPI → Vector Search (PostgreSQL) → LLM (Ollama) → Response
                ↓
             Redis Cache
                
PDF Upload → RabbitMQ Queue → Background Worker → Embeddings → PostgreSQL
```

## Prerequisites

- Python 3.9+
- Docker and Docker Compose

## Quick Start

### 1. Clone and Setup

```bash
git clone https://github.com/dhushyanth-h-m/BookRAG/
cd BookRag
```

### 2. Create Environment File

```bash
cp env_template.txt .env
```

### 3. Start Services

```bash
# Start Docker services (PostgreSQL, Redis, RabbitMQ, Ollama)
docker compose up -d

# Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate 

# Install dependencies
pip install -r requirements.txt
```

### 4. Start the API Server

```bash
python3 -m app.main
```

The API will be available at:
- API: http://localhost:8000
- API Docs: http://localhost:8000/docs
- Health Check: http://localhost:8000/health

### 5. Start the Document Processing Worker

In a new terminal:

```bash
source venv/bin/activate
export PYTHONPATH="$PWD"
python3 workers/ingestion_worker.py
```

## Usage

### Upload a Document

```bash
curl -X POST "http://localhost:8000/documents" \
  -F "file=@/path/to/your/document.pdf"
```

### Query Your Documents

```bash
curl -X POST "http://localhost:8000/query" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What is this document about?",
    "top_k": 3
  }'
```

### Using the Helper Script

```bash
chmod +x ask.sh
./ask.sh "Your question here"
```

## API Endpoints

### POST /documents
Upload a PDF document for processing.

**Parameters:**
- `file`: PDF file (multipart/form-data)

**Response:**
```json
{
  "document_id": "uuid",
  "filename": "document.pdf",
  "status": "queued",
  "message": "Document queued for processing"
}
```

### POST /query
Query your documents using natural language.

**Request Body:**
```json
{
  "query": "Your question here",
  "top_k": 3,
  "session_id": "optional-session-id"
}
```

**Response:**
```json
{
  "answer": "AI-generated answer",
  "citations": [
    {
      "chunk_text": "Relevant text chunk",
      "page_number": 42,
      "relevance_score": 0.95
    }
  ],
  "processing_time_ms": 1234,
  "session_id": "session-id",
  "model_used": "llama3.2:3b"
}
```

### GET /health
Check system health and status.

### GET /documents
List all uploaded documents.

### DELETE /documents/{document_id}
Delete a document and its embeddings.


## Project Structure

```
BookRag/
├── app/
│   ├── main.py              # FastAPI application
│   ├── config.py            # Configuration management
│   ├── models.py            # Data models
│   ├── dependencies.py      # Dependency injection
│   ├── middleware.py        # Custom middleware
│   └── services/
│       ├── document_service.py    # Document management
│       ├── rag_service.py         # RAG pipeline
│       ├── cache_service.py       # Redis caching
│       └── monitoring_service.py  # System monitoring
├── workers/
│   └── ingestion_worker.py  # Background document processor
├── tests/
│   └── test_rag.py          # Unit tests
├── docker-compose.yml       # Docker services configuration
├── Dockerfile               # Container image
├── requirements.txt         # Python dependencies
├── .env                     # Environment variables (create from env_template.txt)
├── setup.sh                 # Setup script
├── start.sh                 # Start script
└── ask.sh                   # Query helper script
```

## How It Works

### Document Processing Pipeline

1. **Upload**: PDF is uploaded via API
2. **Queue**: Document is added to RabbitMQ queue
3. **Extract**: Worker extracts text from PDF
4. **Chunk**: Text is split into manageable chunks (1000 chars with 200 overlap)
5. **Embed**: Each chunk is converted to vector embeddings using Ollama
6. **Store**: Embeddings are stored in PostgreSQL with pgvector

### Query Pipeline

1. **Embed Query**: User's question is converted to vector embedding
2. **Search**: Find most similar document chunks using cosine similarity
3. **Context**: Retrieved chunks are assembled into context
4. **Generate**: LLM generates answer based on context
5. **Cache**: Response is cached in Redis for faster future queries
6. **Return**: Answer with citations is returned to user

## Performance Notes

- **First query**: Slower due to model loading (~2-3 minutes)
- **Subsequent queries**: Much faster with warm models (~30-60 seconds)
- **Document processing**: ~10-30 minutes for 500-page book
- **Embedding speed**: ~2-3 seconds per chunk with Ollama

## Troubleshooting

### Port Already in Use
```bash
lsof -ti :8000 | xargs kill -9
```

### Docker Services Not Running
```bash
docker compose ps
docker compose up -d
```

### Check Ollama Status
```bash
curl http://localhost:11434/
```

### View Logs
```bash
# API logs
tail -f app.log

# Worker logs
tail -f worker.log

# Docker logs
docker compose logs -f ollama
```

## Development

### Running Tests
```bash
pytest tests/
```

### Code Style
```bash
# Format code
black app/ workers/

# Lint
flake8 app/ workers/
```

## Tech Stack

- **API Framework**: FastAPI
- **Vector Database**: PostgreSQL + pgvector
- **Embeddings**: Ollama (nomic-embed-text)
- **LLM**: Ollama (llama3.2:3b)
- **Message Queue**: RabbitMQ
- **Caching**: Redis
- **Containerization**: Docker
- **Text Processing**: LangChain

## License

MIT License - See LICENSE file for details

---

**Built with privacy in mind - Everything runs locally, no cloud services required.**

