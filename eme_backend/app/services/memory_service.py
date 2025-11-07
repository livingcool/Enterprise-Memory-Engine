# File: app/services/memory_service.py

from app.db.supabase_client import supabase
from sentence_transformers import SentenceTransformer
from app.core.config import settings

# Load model once on startup
print("[MemoryAgent]: Loading embedding model...")
embed_model = SentenceTransformer(settings.EMBEDDING_MODEL_NAME, device="cpu")
print("[MemoryAgent]: Embedding model loaded.")

def embed_and_store(media_file_id: str, transcript_data: dict, analysis_data: dict):
    """
    Chunks, embeds, and stores transcript + analysis in Supabase (pgvector).
    """
    print(f"[MemoryAgent]: Processing {media_file_id}")
    
    chunks_to_embed = []
    
    # 1. Create chunks from transcript segments
    for segment in transcript_data.get("segments", []):
        chunks_to_embed.append({
            "media_file_id": media_file_id,
            "content": segment.get('text'), # Safer .get()
            "type": "transcript_chunk",
            "metadata": {"start": segment.get('start'), "end": segment.get('end')}
        })
        
    # 2. Create chunks from analysis
    for decision in analysis_data.get("decisions", []):
        chunks_to_embed.append({
            "media_file_id": media_file_id,
            # --- THIS IS THE FIX ---
            "content": f"Decision: {decision.get('decision')} (Reason: {decision.get('reasoning', 'N/A')})",
            "type": "decision",
            "metadata": {}
        })

    # 3. Add chunks for actions and risks
    for item in analysis_data.get("action_items", []):
        chunks_to_embed.append({
            "media_file_id": media_file_id,
            # --- THIS IS THE FIX ---
            "content": f"Action Item: {item.get('task')} (Owner: {item.get('owner', 'Unknown')})",
            "type": "action_item",
            "metadata": {}
        })
        
    print(f"[MemoryAgent]: Created {len(chunks_to_embed)} chunks.")
    
    if not chunks_to_embed:
        print("[MemoryAgent]: No chunks to embed. Skipping.")
        return {"status": "success", "chunks_added": 0}

    # 4. Generate embeddings
    contents = [chunk['content'] for chunk in chunks_to_embed]
    embeddings = embed_model.encode(contents)
    
    print(f"[MemoryAgent]: Generated {len(embeddings)} embeddings.")
    
    # 5. Prepare data for Supabase
    records_to_insert = []
    for i, chunk in enumerate(chunks_to_embed):
        records_to_insert.append({
            "media_file_id": chunk['media_file_id'],
            "content": chunk['content'],
            "metadata": chunk['metadata'],
            "type": chunk['type'],
            "embedding": embeddings[i].tolist() # Convert numpy array to list
        })

    # 6. Insert into 'knowledge_chunks' (vector table)
    try:
        data, count = supabase.table('knowledge_chunks').insert(records_to_insert).execute()
        print(f"[MemoryAgent]: Successfully inserted {len(data)} chunks into Supabase.")
        
    except Exception as e:
        print(f"[MemoryAgent]: ERROR inserting vector chunks - {e}")
        raise e
        
    # 7. Insert into structured tables
    try:
        # --- THIS IS THE FIX (Making this part safer) ---
        if analysis_data.get("decisions"):
            decisions_to_insert = [
                {
                    "media_file_id": media_file_id,
                    "decision": d.get('decision'),
                    "reasoning": d.get('reasoning')
                }
                for d in analysis_data['decisions'] if d.get('decision')
            ]
            if decisions_to_insert:
                supabase.table('decisions').insert(decisions_to_insert).execute()

        if analysis_data.get("action_items"):
            actions_to_insert = [
                {
                    "media_file_id": media_file_id,
                    "task": a.get('task'),
                    "owner": a.get('owner', 'Unknown')
                }
                for a in analysis_data['action_items'] if a.get('task')
            ]
            if actions_to_insert:
                supabase.table('action_items').insert(actions_to_insert).execute()
        
        print(f"[MemoryAgent]: Saved structured data to tables.")
    except Exception as e:
        print(f"[MemoryAgent]: ERROR saving structured data - {e}")

    return {"status": "success", "chunks_added": len(records_to_insert)}