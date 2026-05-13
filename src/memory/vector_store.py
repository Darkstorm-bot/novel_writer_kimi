import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer
import numpy as np
from typing import List, Dict, Optional, Any
import os
import structlog

logger = structlog.get_logger()

class VectorStore:
    """ChromaDB wrapper for semantic memory."""
    
    def __init__(self, 
                 persist_dir: str = "data/vector_db",
                 embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"):
        self.persist_dir = persist_dir
        self.embedding_model_name = embedding_model
        self._embedder: Optional[SentenceTransformer] = None
        
        os.makedirs(persist_dir, exist_ok=True)
        
        self.client = chromadb.PersistentClient(
            path=persist_dir,
            settings=Settings(
                anonymized_telemetry=False,
                allow_reset=True,
            )
        )
        
        logger.info("VectorStore initialized", 
                   persist_dir=persist_dir,
                   embedding_model=embedding_model)
    
    @property
    def embedder(self) -> SentenceTransformer:
        if self._embedder is None:
            self._embedder = SentenceTransformer(self.embedding_model_name)
        return self._embedder
    
    def _get_collection(self, project_id: str):
        """Get or create project collection."""
        return self.client.get_or_create_collection(
            name=f"project_{project_id}",
            metadata={"hnsw:space": "cosine"}
        )
    
    def add_documents(self, 
                     project_id: str,
                     documents: List[str],
                     ids: Optional[List[str]] = None,
                     metadatas: Optional[List[Dict]] = None) -> List[str]:
        """Add documents with auto-generated embeddings."""
        collection = self._get_collection(project_id)
        
        if ids is None:
            import uuid
            ids = [str(uuid.uuid4()) for _ in documents]
        
        # Generate embeddings
        embeddings = self.embedder.encode(documents, convert_to_list=True)
        
        collection.add(
            documents=documents,
            embeddings=embeddings,
            ids=ids,
            metadatas=metadatas or [{}] * len(documents)
        )
        
        logger.info(f"Added {len(documents)} documents", project=project_id)
        return ids
    
    def query(self, 
             project_id: str,
             query_text: str,
             n_results: int = 5,
             filter_metadata: Optional[Dict] = None) -> Dict[str, Any]:
        """Semantic search."""
        collection = self._get_collection(project_id)
        
        query_embedding = self.embedder.encode([query_text]).tolist()
        
        results = collection.query(
            query_embeddings=query_embedding,
            n_results=n_results,
            where=filter_metadata
        )
        
        return results
    
    def get_document(self, doc_id: str, project_id: str) -> Optional[str]:
        """Retrieve document by ID."""
        try:
            collection = self._get_collection(project_id)
            result = collection.get(ids=[doc_id])
            if result and result['documents']:
                return result['documents'][0]
        except Exception as e:
            logger.error("Failed to get document", error=str(e))
        return None
    
    def delete_project(self, project_id: str):
        """Delete entire project collection."""
        try:
            self.client.delete_collection(name=f"project_{project_id}")
            logger.info("Deleted project collection", project=project_id)
        except Exception as e:
            logger.error("Failed to delete collection", error=str(e))
    
    def chunk_text(self, text: str, chunk_size: int = 200, overlap: int = 50) -> List[str]:
        """Sentence-aware chunking."""
        sentences = text.replace('. ', '.|').replace('? ', '?|').replace('! ', '!|').split('|')
        chunks = []
        current_chunk = []
        current_len = 0
        
        for sent in sentences:
            sent = sent.strip()
            if not sent:
                continue
            sent_len = len(sent.split())
            
            if current_len + sent_len > chunk_size and current_chunk:
                chunks.append(' '.join(current_chunk))
                # Keep overlap
                overlap_sents = []
                overlap_len = 0
                for s in reversed(current_chunk):
                    if overlap_len + len(s.split()) > overlap:
                        break
                    overlap_sents.insert(0, s)
                    overlap_len += len(s.split())
                current_chunk = overlap_sents
                current_len = overlap_len
            
            current_chunk.append(sent)
            current_len += sent_len
        
        if current_chunk:
            chunks.append(' '.join(current_chunk))
        
        return chunks
