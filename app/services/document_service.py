import asyncio
from typing import List, Optional, BinaryIO
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from datetime import datetime
import uuid
import json
import aio_pika
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings
from langchain_ollama import OllamaEmbeddings
from langchain_postgres import PGVector
import logging
from app.config import get_settings
from app.models import DocumentStatus

logger = logging.getLogger(__name__)
settings = get_settings()

class DocumentService:
    def __init__(self):
        # Initialize embeddings based on provider
        if settings.LLM_PROVIDER == "ollama":
            # Use Ollama embeddings (free, local)
            self.embeddings = OllamaEmbeddings(
                model=settings.EMBEDDING_MODEL,
                base_url=settings.OLLAMA_BASE_URL
            )
            logger.info(f"Using Ollama embeddings: {settings.EMBEDDING_MODEL}")
        else:
            # Use OpenAI embeddings (requires API key)
            self.embeddings = OpenAIEmbeddings(
                model=settings.EMBEDDING_MODEL,
                openai_api_key=settings.OPENAI_API_KEY
            )
            logger.info(f"Using OpenAI embeddings: {settings.EMBEDDING_MODEL}")
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP,
            length_function=len,
            separators=["\n\n", "\n", ". ", " ", ""]
        )
        self.vector_store: Optional[PGVector] = None
        self.rabbitmq_connection: Optional[aio_pika.Connection] = None
        self.rabbitmq_channel: Optional[aio_pika.Channel] = None
    
    async def initialize(self):
        """Initialize vector store and message queue"""
        try:
            # Initialize PGVector
            self.vector_store = PGVector(
                embeddings=self.embeddings,
                connection=settings.database_url,
                collection_name="documents",
                use_jsonb=True
            )
            
            # Initialize RabbitMQ
            self.rabbitmq_connection = await aio_pika.connect_robust(
                settings.RABBITMQ_URL
            )
            self.rabbitmq_channel = await self.rabbitmq_connection.channel()
            await self.rabbitmq_channel.declare_queue(
                "document_processing",
                durable=True
            )
            
            logger.info("Document service initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize document service: {str(e)}")
            raise
    
    async def upload_document(
        self,
        file: BinaryIO,
        file_name: str,
        metadata: dict
    ) -> str:
        """Upload document and queue for processing"""
        try:
            document_id = str(uuid.uuid4())
            
            # Store file temporarily
            file_path = f"/tmp/{document_id}_{file_name}"
            with open(file_path, "wb") as f:
                # Read file contents (file is a SpooledTemporaryFile, not async)
                file.seek(0)  # Reset to beginning
                f.write(file.read())
            
            # Queue processing job
            message = {
                "document_id": document_id,
                "file_path": file_path,
                "file_name": file_name,
                "metadata": metadata,
                "uploaded_at": datetime.utcnow().isoformat()
            }
            
            await self.rabbitmq_channel.default_exchange.publish(
                aio_pika.Message(
                    body=json.dumps(message).encode(),
                    delivery_mode=aio_pika.DeliveryMode.PERSISTENT
                ),
                routing_key="document_processing"
            )
            
            logger.info(f"Document {document_id} queued for processing")
            return document_id
            
        except Exception as e:
            logger.error(f"Document upload failed: {str(e)}")
            raise
    
    async def process_document(
        self,
        document_id: str,
        file_path: str,
        file_name: str,
        metadata: dict
    ):
        """Process document: load, split, embed, store"""
        try:
            logger.info(f"Processing document {document_id}")
            
            # Load document using PyPDF (compatible with any path)
            loader = PyPDFLoader(file_path)
            documents = await asyncio.to_thread(loader.load)
            
            # Add metadata
            for doc in documents:
                doc.metadata.update({
                    "document_id": document_id,
                    "file_name": file_name,
                    **metadata
                })
            
            # Split into chunks
            chunks = self.text_splitter.split_documents(documents)
            total_chunks = len(chunks)
            logger.info(f"Document {document_id} split into {total_chunks} chunks")
            
            # Process in batches to avoid timeout (Ollama is slow)
            batch_size = 10  # Process 10 chunks at a time
            for i in range(0, total_chunks, batch_size):
                batch = chunks[i:i + batch_size]
                batch_num = (i // batch_size) + 1
                total_batches = (total_chunks + batch_size - 1) // batch_size
                
                logger.info(f"Processing batch {batch_num}/{total_batches} ({len(batch)} chunks)")
                
                # Store batch in vector database (using sync method in a thread)
                await asyncio.to_thread(self.vector_store.add_documents, batch)
                
                logger.info(f"Batch {batch_num}/{total_batches} completed")
            
            logger.info(f"All {total_chunks} chunks processed and stored")
            
            # Update status in database
            # (Implement your database update logic here)
            
            logger.info(f"Document {document_id} processed successfully")
            
        except Exception as e:
            logger.error(f"Document processing failed for {document_id}: {str(e)}")
            # Update status to failed
            raise
    
    async def delete_document(self, document_id: str) -> bool:
        """Delete document and its embeddings"""
        try:
            # Delete from vector store
            await self.vector_store.adelete(
                filter={"document_id": document_id}
            )
            
            # Delete from database
            # (Implement your database delete logic here)
            
            logger.info(f"Document {document_id} deleted successfully")
            return True
            
        except Exception as e:
            logger.error(f"Document deletion failed: {str(e)}")
            return False

document_service = DocumentService()
