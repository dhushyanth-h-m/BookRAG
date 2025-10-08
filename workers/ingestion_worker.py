"""
Document Ingestion Worker
Processes documents from RabbitMQ queue
"""
import asyncio
import json
import logging
from app.services.document_service import document_service
from app.config import get_settings
import aio_pika

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)
settings = get_settings()


async def process_message(message: aio_pika.IncomingMessage):
    """Process a document from the queue"""
    async with message.process():
        try:
            data = json.loads(message.body.decode())
            document_id = data['document_id']
            file_path = data['file_path']
            file_name = data['file_name']
            metadata = data['metadata']
            
            logger.info(f"Processing document {document_id}: {file_name}")
            
            # Process the document
            await document_service.process_document(
                document_id=document_id,
                file_path=file_path,
                file_name=file_name,
                metadata=metadata
            )
            
            logger.info(f"Successfully processed document {document_id}")
            
        except Exception as e:
            logger.error(f"Failed to process message: {str(e)}")
            raise


async def main():
    """Main worker loop"""
    logger.info("Starting document ingestion worker...")
    
    # Initialize document service
    await document_service.initialize()
    logger.info("Document service initialized")
    
    # Connect to RabbitMQ
    connection = await aio_pika.connect_robust(settings.RABBITMQ_URL)
    logger.info("Connected to RabbitMQ")
    
    async with connection:
        channel = await connection.channel()
        await channel.set_qos(prefetch_count=1)
        
        queue = await channel.declare_queue(
            "document_processing",
            durable=True
        )
        
        logger.info("Worker ready, waiting for documents...")
        
        async with queue.iterator() as queue_iter:
            async for message in queue_iter:
                await process_message(message)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Worker stopped by user")
    except Exception as e:
        logger.error(f"Worker failed: {str(e)}")
        raise
