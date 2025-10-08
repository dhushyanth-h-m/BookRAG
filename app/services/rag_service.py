import time
import asyncio
from typing import List, Dict, Any, Optional
from langchain_openai import ChatOpenAI
from langchain_ollama import ChatOllama
from langchain.chains import ConversationalRetrievalChain
from langchain.memory import ConversationBufferWindowMemory
from langchain.prompts import PromptTemplate
from langchain_postgres import PGVector
import logging
from app.config import get_settings
from app.models import QueryResponse, Citation
from app.services.cache_service import cache_service

logger = logging.getLogger(__name__)
settings = get_settings()

class RAGService:
    def __init__(self):
        # Initialize LLM based on provider setting
        if settings.LLM_PROVIDER == "ollama":
            # Use Ollama for local models (free!)
            self.llm = ChatOllama(
                model=settings.MODEL_NAME,
                temperature=settings.TEMPERATURE,
                base_url=settings.OLLAMA_BASE_URL,
                num_predict=settings.MAX_TOKENS,
            )
            logger.info(f"Using Ollama model: {settings.MODEL_NAME}")
        else:
            # Use OpenAI (requires API key)
            self.llm = ChatOpenAI(
                model=settings.MODEL_NAME,
                temperature=settings.TEMPERATURE,
                max_tokens=settings.MAX_TOKENS,
                openai_api_key=settings.OPENAI_API_KEY
            )
            logger.info(f"Using OpenAI model: {settings.MODEL_NAME}")
        
        self.vector_store: Optional[PGVector] = None
        self.memory_store: Dict[str, ConversationBufferWindowMemory] = {}
        
        # Custom prompt template
        self.prompt_template = PromptTemplate(
            template="""You are a helpful AI assistant. Use the following context to answer the question.
If you cannot answer based on the context, say so clearly.

Context:
{context}

Question: {question}

Instructions:
1. Provide a clear, accurate answer
2. Cite specific sources when possible
3. If uncertain, express that clearly
4. Keep responses concise but complete

Answer:""",
            input_variables=["context", "question"]
        )
    
    async def initialize(self, vector_store: PGVector):
        """Initialize RAG service with vector store"""
        self.vector_store = vector_store
        logger.info("RAG service initialized")
    
    def _get_or_create_memory(self, session_id: str) -> ConversationBufferWindowMemory:
        """Get or create conversation memory for session"""
        if session_id not in self.memory_store:
            self.memory_store[session_id] = ConversationBufferWindowMemory(
                k=5,  # Keep last 5 exchanges
                memory_key="chat_history",
                return_messages=True,
                output_key="answer"
            )
        return self.memory_store[session_id]
    
    async def query(
        self,
        query: str,
        session_id: str,
        filters: Optional[Dict[str, Any]] = None,
        top_k: int = 5
    ) -> QueryResponse:
        """Execute RAG query with caching"""
        start_time = time.time()
        
        try:
            # Check cache
            cache_key = cache_service._generate_cache_key(
                "query",
                {"query": query, "filters": filters, "top_k": top_k}
            )
            cached_result = await cache_service.get(cache_key)
            
            if cached_result:
                logger.info(f"Returning cached result for query: {query[:50]}...")
                cached_result["processing_time_ms"] = (time.time() - start_time) * 1000
                return QueryResponse(**cached_result)
            
            # Retrieve relevant documents using sync similarity search
            docs_with_scores = await asyncio.to_thread(
                self.vector_store.similarity_search_with_score,
                query,
                k=top_k,
                filter=filters
            )
            
            # Log what we got back
            logger.info(f"Similarity search returned {len(docs_with_scores)} documents with scores")
            if docs_with_scores:
                for i, (doc, score) in enumerate(docs_with_scores[:3]):  # Log first 3
                    logger.info(f"  Doc {i+1}: score={score:.4f}, preview={doc.page_content[:100]}")
            
            # Filter by similarity threshold (lower distance = more similar)
            # For now, just take all results since pgvector returns distance (not similarity)
            docs = [doc for doc, score in docs_with_scores]
            
            if not docs:
                # No relevant documents found
                return QueryResponse(
                    answer="I couldn't find relevant information in the documents to answer your question.",
                    citations=[],
                    session_id=session_id,
                    processing_time_ms=(time.time() - start_time) * 1000,
                    model_used=settings.MODEL_NAME,
                    tokens_used=None
                )
            
            # Create context from retrieved documents
            context = "\n\n".join([f"[Document {i+1}]\n{doc.page_content}" for i, doc in enumerate(docs)])
            
            # Create prompt with context
            prompt = self.prompt_template.format(context=context, question=query)
            
            # Get answer from LLM
            response = await self.llm.ainvoke(prompt)
            answer_text = response.content if hasattr(response, 'content') else str(response)
            
            result = {
                "answer": answer_text,
                "source_documents": docs
            }
            
            # Format citations
            citations = [
                Citation(
                    document_id=doc.metadata.get("document_id", "unknown"),
                    document_name=doc.metadata.get("file_name", "unknown"),
                    page_number=doc.metadata.get("page", None),
                    chunk_text=doc.page_content[:200] + "...",
                    relevance_score=doc.metadata.get("score", 0.0)
                )
                for doc in result.get("source_documents", [])
            ]
            
            processing_time = (time.time() - start_time) * 1000
            
            response = QueryResponse(
                answer=result["answer"],
                citations=citations,
                session_id=session_id,
                processing_time_ms=processing_time,
                model_used=settings.MODEL_NAME,
                tokens_used=result.get("tokens_used")
            )
            
            # Cache result
            await cache_service.set(cache_key, response.dict(), ttl=settings.CACHE_TTL)
            
            logger.info(f"Query processed in {processing_time:.2f}ms")
            return response
            
        except Exception as e:
            logger.error(f"Query execution failed: {str(e)}")
            raise
    
    async def clear_session(self, session_id: str):
        """Clear conversation memory for session"""
        if session_id in self.memory_store:
            del self.memory_store[session_id]
            logger.info(f"Cleared memory for session: {session_id}")

rag_service = RAGService()
