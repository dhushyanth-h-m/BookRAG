from fastapi import FastAPI, HTTPException, Depends, File, UploadFile, Header, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from contextlib import asynccontextmanager
from prometheus_fastapi_instrumentator import Instrumentator
import logging
import time
import json
import os
import uuid
from typing import Optional
from datetime import datetime
import sentry_sdk

from app.config import get_settings
from app.models import *
from app.services.document_service import document_service
from app.services.rag_service import rag_service
from app.services.cache_service import cache_service

# Initialize settings
settings = get_settings()

# Configure logging
logging.basicConfig(
    level=settings.LOG_LEVEL,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize Sentry for error tracking
if settings.SENTRY_DSN:
    sentry_sdk.init(
        dsn=settings.SENTRY_DSN,
        environment=settings.ENVIRONMENT,
        traces_sample_rate=1.0 if settings.DEBUG else 0.1
    )

# Lifespan context manager
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events"""
    # Startup
    logger.info("Starting up application...")
    try:
        await cache_service.connect()
        await document_service.initialize()
        await rag_service.initialize(document_service.vector_store)
        logger.info("Application started successfully")
    except Exception as e:
        logger.error(f"Startup failed: {str(e)}")
        raise
    
    yield
    
    # Shutdown
    logger.info("Shutting down application...")
    await cache_service.disconnect()
    logger.info("Application shutdown complete")

# Create FastAPI app
app = FastAPI(
    title=settings.API_TITLE,
    version=settings.API_VERSION,
    debug=settings.DEBUG,
    lifespan=lifespan
)

# Add middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Initialize metrics
if settings.ENABLE_METRICS:
    Instrumentator().instrument(app).expose(app)

# Security: API Key validation (simplified for local development)
async def verify_api_key(x_api_key: str = Header(default="local-dev-key")):
    """Verify API key from header - simplified for local development"""
    # In development mode, accept any key or use the default
    if settings.DEBUG:
        return x_api_key  # Accept any key in debug mode
    
    # In production, implement proper validation
    if x_api_key != "your-secret-api-key":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key"
        )
    return x_api_key

# Health check endpoint
@app.get("/health", response_model=HealthCheckResponse)
async def health_check():
    """Health check endpoint"""
    services_status = {
        "cache": "healthy" if cache_service.redis_client else "unhealthy",
        "vector_store": "healthy" if document_service.vector_store else "unhealthy",
        "llm": "healthy"
    }
    
    return HealthCheckResponse(
        status="healthy" if all(s == "healthy" for s in services_status.values()) else "degraded",
        version=settings.API_VERSION,
        timestamp=datetime.utcnow(),
        services=services_status
    )

# Query endpoint
@app.post("/query", response_model=QueryResponse)
async def query_documents(
    request: QueryRequest,
    api_key: str = Depends(verify_api_key)
):
    """Query the RAG system"""
    try:
        session_id = request.session_id or str(uuid.uuid4())
        
        response = await rag_service.query(
            query=request.query,
            session_id=session_id,
            filters=request.filters,
            top_k=request.top_k or settings.TOP_K_RETRIEVAL
        )
        
        return response
        
    except Exception as e:
        logger.error(f"Query failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Query processing failed: {str(e)}"
        )

# Upload document endpoint
@app.post("/documents", response_model=DocumentUploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    metadata: Optional[str] = None,
    api_key: str = Depends(verify_api_key)
):
    """Upload a document for processing"""
    try:
        # Validate file type
        file_ext = os.path.splitext(file.filename)[1].lower()
        if file_ext not in settings.ALLOWED_FILE_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File type {file_ext} not allowed"
            )
        
        # Validate file size
        file.file.seek(0, 2)
        file_size = file.file.tell()
        file.file.seek(0)
        
        if file_size > settings.MAX_FILE_SIZE_MB * 1024 * 1024:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"File size exceeds {settings.MAX_FILE_SIZE_MB}MB limit"
            )
        
        # Parse metadata
        metadata_dict = json.loads(metadata) if metadata else {}
        
        # Upload document
        document_id = await document_service.upload_document(
            file=file.file,
            file_name=file.filename,
            metadata=metadata_dict
        )
        
        return DocumentUploadResponse(
            document_id=document_id,
            status=DocumentStatus.PENDING,
            message="Document queued for processing",
            estimated_processing_time_seconds=60
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Document upload failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Upload failed: {str(e)}"
        )

# Delete document endpoint
@app.delete("/documents/{document_id}")
async def delete_document(
    document_id: str,
    api_key: str = Depends(verify_api_key)
):
    """Delete a document and its embeddings"""
    try:
        success = await document_service.delete_document(document_id)
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found"
            )
        
        # Clear related cache
        await cache_service.clear_pattern(f"*{document_id}*")
        
        return {"message": "Document deleted successfully", "document_id": document_id}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Document deletion failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Deletion failed: {str(e)}"
        )

# Clear session endpoint
@app.delete("/sessions/{session_id}")
async def clear_session(
    session_id: str,
    api_key: str = Depends(verify_api_key)
):
    """Clear conversation history for a session"""
    await rag_service.clear_session(session_id)
    return {"message": "Session cleared successfully", "session_id": session_id}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,
        workers=4 if not settings.DEBUG else 1
    )
