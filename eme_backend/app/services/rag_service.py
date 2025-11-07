# File: app/services/rag_service.py

from app.db.supabase_client import supabase
from sentence_transformers import SentenceTransformer
from ollama import Client
from app.core.config import settings
from app.schemas.query import QueryRequest, QueryResponse, SourceNode

# Initialize models ONCE when the app starts
embed_model = SentenceTransformer(settings.EMBEDDING_MODEL_NAME, device="cpu")
ollama_client = Client(host=settings.OLLAMA_HOST)

class RAGService:
    def query(self, request: QueryRequest) -> QueryResponse:
        print(f"[RAGService]: Received query: {request.query_text}")
        
        # 1. Embed the query
        query_vector = embed_model.encode(request.query_text).tolist()

        # 2. Retrieve from Supabase (pgvector)
        try:
            response = supabase.rpc('match_chunks', {
                'query_embedding': query_vector,
                'match_threshold': 0.4, # Lowered threshold
                'match_count': 5
            }).execute()
            
            context_chunks = response.data
            
        except Exception as e:
            print(f"[RAGService]: Error retrieving from Supabase: {e}")
            return QueryResponse(answer="Error retrieving context.", sources=[])
            
        if not context_chunks:
            return QueryResponse(answer="I could not find any relevant information in the company memory.", sources=[])

        # 3. Build the prompt for Llama 3 (tinyllama)
        context_str = "\n\n".join(
            [f"Source (File ID: {chunk['media_file_id']}, Type: {chunk['type']})\nContent: {chunk['content']}" for chunk in context_chunks]
        )
        
        prompt = f"""
        You are an assistant for this company. Answer the user's question based ONLY on the following context.
        Cite your sources using the File ID. Be concise.
        
        Context:
        {context_str}
        
        Question:
        {request.query_text}
        
        Answer:
        """

        # 4. Synthesize with Llama 3
        try:
            llm_response = ollama_client.chat(
                model=settings.LLM_NAME,
                messages=[{'role': 'user', 'content': prompt}],
                # --- THIS IS THE FIX ---
                options={'num_gpu': 0} # Force to CPU
            )
            answer = llm_response['message']['content']
            
            sources = []
            for chunk in context_chunks:
                ts = chunk['metadata'].get('start') if chunk['metadata'] else None
                timestamp_str = str(ts) if ts is not None else None
                
                sources.append(
                    SourceNode(
                        file_name=chunk['media_file_id'],
                        timestamp=timestamp_str,
                        content_chunk=chunk['content']
                    )
                )
            
            return QueryResponse(answer=answer, sources=sources)
            
        except Exception as e:
            print(f"[RAGService]: Error calling Ollama: {e}")
            return QueryResponse(answer="Error synthesizing response.", sources=[])

rag_service = RAGService() # Create a single instance