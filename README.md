Enterprise Memory Engine (EME)

This is a full-stack, AI-powered "second brain" for a company. It ingests video and audio (e.g., meetings, training), transcribes them (in any language), analyzes them to extract key decisions and actions, and stores this knowledge in a vector database. Users can then ask natural language questions and get AI-synthesized answers based on their company's complete history.

This document details the full installation, setup, code, and debugging process.

⚙️ Tech Stack
Backend: FastAPI (Python)

Background Jobs: Celery & Redis

Database: Supabase (PostgreSQL + pgvector)

File Storage: Supabase Storage

AI Models:

Host: Ollama

Transcription: faster-whisper (multilingual)

Embedding: BAAI/bge-small-en-v1.5 (384 dimensions)

Analysis & RAG: tinyllama (or gemma:2b)

Frontend: Next.js (React) & Tailwind CSS

🚀 Part 1: Backend Setup (eme_backend)
This section covers the setup of the Python backend, AI models, and database.

Step 1.1: Prerequisites
Before you begin, you must have the following installed:

Python 3.10+

Node.js (for the frontend)

Docker Desktop (for Redis)

Ollama

Commands (PowerShell):

PowerShell

# 1. Start the Redis server for Celery
docker run -d -p 6379:6379 --name eme-redis redis

# 2. Pull the AI models
ollama pull tinyllama
ollama pull BAAI/bge-small-en-v1.5
Step 1.2: Backend Project Structure
Commands (PowerShell):

PowerShell

# Create the main project folder
mkdir eme_backend
cd eme_backend

# Create the 'app' directory and all sub-directories
mkdir app
mkdir app\api
mkdir app\api\endpoints
mkdir app\core
mkdir app\db
mkdir app\schemas
mkdir app\services
mkdir app\tasks

# Create all the empty Python package files
New-Item app\__init__.py
New-Item app\api\__init__.py
New-Item app\api\endpoints\__init__.py
New-Item app\core\__init__.py
New-Item app\db\__init__.py
New-Item app\schemas\__init__.py
New-Item app\services\__init__.py
New-Item app\tasks\__init__.py

# Create all the empty code files
New-Item requirements.txt
New-Item .env
New-Item .gitignore
New-Item worker.ps1
New-Item app\main.py
New-Item app\api\api_router.py
New-Item app\api\endpoints\ingest.py
New-Item app\api\endpoints\query.py
New-Item app\core\config.py
New-Item app\db\supabase_client.py
New-Item app\schemas\media.py
New-Item app\schemas\query.py
New-Item app\services\transcription_service.py
New-Item app\services\analysis_service.py
New-Item app\services\memory_service.py
New-Item app\services\rag_service.py
New-Item app\tasks\celery_app.py
New-Item app\tasks\processing_tasks.py
Step 1.3: Python Dependencies
Command (PowerShell):

PowerShell

# 1. Create the virtual environment
python -m venv venv

# 2. Activate the virtual environment
.\venv\Scripts\Activate.ps1

# 3. Install all packages
pip install -r requirements.txt
Code (requirements.txt):

fastapi
uvicorn[standard]
pydantic
pydantic-settings
supabase
sentence-transformers
faster-whisper
ollama
python-dotenv
celery
redis
Step 1.4: Environment Configuration
Code (.env): Create this file in the eme_backend root. Fill it with your Supabase credentials.

# Supabase
SUPABASE_URL="https://YOUR_PROJECT_ID.supabase.co"
SUPABASE_SERVICE_KEY="YOUR_SERVICE_ROLE_KEY"

# Redis
REDIS_URL="redis://localhost:6379/0"

# Ollama
OLLAMA_HOST="http://localhost:11434"

# Models
EMBEDDING_MODEL_NAME="BAAI/bge-small-en-v1.5"
LLM_NAME="tinyllama"
Step 1.5: Supabase Database Setup
Go to the Supabase SQL Editor in your project and run this entire script.

Code (SQL):

SQL

-- 1. Enable the pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- 2. Create the table for 'media_files'
CREATE TABLE media_files (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES auth.users(id),
    file_name TEXT NOT NULL,
    storage_path TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING',
    job_id TEXT,
    error_message TEXT,
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now()
);

-- 3. Create the table for 'knowledge_chunks' (384 dimensions)
CREATE TABLE knowledge_chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    media_file_id UUID REFERENCES media_files(id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    type TEXT,
    metadata JSONB,
    embedding VECTOR(384) NOT NULL, -- CORRECT: 384 dimensions
    created_at TIMESTAMPTZ DEFAULT now()
);

-- 4. Create structured tables for extracted data
CREATE TABLE decisions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    media_file_id UUID REFERENCES media_files(id) ON DELETE CASCADE,
    decision TEXT NOT NULL,
    reasoning TEXT,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE action_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    media_file_id UUID REFERENCES media_files(id) ON DELETE CASCADE,
    task TEXT NOT NULL,
    owner TEXT,
    created_at TIMESTAMPTZ DEFAULT now()
);

-- 5. Create the vector search function (384 dimensions)
CREATE OR REPLACE FUNCTION match_chunks (
    query_embedding VECTOR(384),
    match_threshold FLOAT,
    match_count INT
)
RETURNS TABLE (
    id UUID,
    media_file_id UUID,
    content TEXT,
    type TEXT,
    metadata JSONB,
    similarity FLOAT
)
LANGUAGE sql STABLE
AS $$
SELECT
    knowledge_chunks.id,
    knowledge_chunks.media_file_id,
    knowledge_chunks.content,
    knowledge_chunks.type,
    knowledge_chunks.metadata,
    1 - (knowledge_chunks.embedding <=> query_embedding) AS similarity
FROM
    knowledge_chunks
WHERE
    1 - (knowledge_chunks.embedding <=> query_embedding) > match_threshold
ORDER BY
    similarity DESC
LIMIT
    match_count;
$$;

-- 6. Create indexes for faster search
CREATE INDEX ON knowledge_chunks
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);
Error We Fixed: expected 768 dimensions, not 384.

Cause: The initial script used VECTOR(768), but our model bge-small-en-v1.5 outputs 384 dimensions.

Solution: We dropped the old table/function and re-ran the script above with the correct VECTOR(384).

💻 Part 2: Backend Code (All Files)
This is the final, working code for every file in the eme_backend/app/ directory.

<details> <summary>Click to expand all backend code files</summary>

app/main.py

Python

from fastapi import FastAPI
from app.api.api_router import api_router
from app.core.config import settings
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="Enterprise Memory Engine (EME) API",
    description="The brain for Enterprise Knowledge Continuity."
)

# --- FIX: Add CORS middleware to allow frontend requests ---
origins = [
    "http://localhost:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api/v1")

@app.get("/")
def read_root():
    return {
        "message": "EME API is running.",
        "llm": settings.LLM_NAME,
        "embedding_model": settings.EMBEDDING_MODEL_NAME
    }
app/core/config.py

Python

from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    SUPABASE_URL: str
    SUPABASE_SERVICE_KEY: str
    REDIS_URL: str
    OLLAMA_HOST: str
    EMBEDDING_MODEL_NAME: str
    LLM_NAME: str

    class Config:
        env_file = ".env"

try:
    settings = Settings()
    print("Settings loaded successfully.")
except Exception as e:
    print(f"Error loading settings: {e}")
    exit(1)
app/db/supabase_client.py

Python

from supabase import create_client, Client
from app.core.config import settings

url: str = settings.SUPABASE_URL
key: str = settings.SUPABASE_SERVICE_KEY

try:
    supabase: Client = create_client(url, key)
    print("Supabase client initialized.")
except Exception as e:
    print(f"Error initializing Supabase client: {e}")
    supabase = None
app/api/api_router.py

Python

from fastapi import APIRouter
from app.api.endpoints import ingest, query

api_router = APIRouter()

api_router.include_router(ingest.router, prefix="/media", tags=["Media Ingestion"])
api_router.include_router(query.router, prefix="/knowledge", tags=["Knowledge Query"])
app/api/endpoints/ingest.py

Python

from fastapi import APIRouter, HTTPException
from app.schemas.media import IngestRequest, IngestResponse
from app.tasks.processing_tasks import run_processing_pipeline

router = APIRouter() # <-- FIX: This line was missing

@router.post("/ingest", response_model=IngestResponse)
def start_ingestion(request: IngestRequest):
    try:
        task = run_processing_pipeline.delay(
            media_file_id=request.media_file_id, 
            storage_path=request.storage_path
        )
        
        return IngestResponse(
            message="Processing job accepted",
            job_id=str(task.id),
            file_id=request.media_file_id
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
app/api/endpoints/query.py

Python

from fastapi import APIRouter, Depends, HTTPException
from app.schemas.query import QueryRequest, QueryResponse
from app.services.rag_service import rag_service

router = APIRouter() # <-- FIX: This line was missing

@router.post("/query", response_model=QueryResponse)
def handle_query(request: QueryRequest):
    try:
        result = rag_service.query(request)
        return result
    
    except Exception as e:
        print(f"Error in /query endpoint: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")
app/tasks/celery_app.py

Python

from celery import Celery
from app.core.config import settings

celery_app = Celery(
    "tasks",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.tasks.processing_tasks"]
)

celery_app.conf.update(
    task_track_started=True,
    broker_connection_retry_on_startup=True
)
app/tasks/processing_tasks.py

Python

from app.tasks.celery_app import celery_app
from app.db.supabase_client import supabase
from app.services.transcription_service import transcribe_media
from app.services.analysis_service import analyze_transcript
from app.services.memory_service import embed_and_store

@celery_app.task(name="tasks.run_processing_pipeline", bind=True)
def run_processing_pipeline(self, media_file_id: str, storage_path: str):
    task_id = self.request.id
    print(f"[Job {task_id}]: STARTING pipeline for {media_file_id}")
    
    try:
        supabase.table("media_files").update(
            {"status": "TRANSCRIBING", "job_id": str(task_id)}
        ).eq("id", media_file_id).execute()
        
        transcript_data = transcribe_media(media_file_id, storage_path)
        
        supabase.table("media_files").update({"status": "ANALYZING"}).eq("id", media_file_id).execute()
        
        analysis_data = analyze_transcript(transcript_data['full_text'])
                
        embed_and_store(media_file_id, transcript_data, analysis_data)
        
        supabase.table("media_files").update({"status": "COMPLETED"}).eq("id", media_file_id).execute()
        
        print(f"[Job {task_id}]: COMPLETED pipeline for {media_file_id}")
        return {"status": "success", "file_id": media_file_id}

    except Exception as e:
        print(f"[Job {task_id}]: FAILED pipeline for {media_file_id}. Error: {e}")
        supabase.table("media_files").update(
            {"status": "FAILED", "error_message": str(e)}
        ).eq("id", media_file_id).execute()
        return {"status": "failed", "error": str(e)}
app/services/transcription_service.py

Python

import time
from app.db.supabase_client import supabase
import os
from faster_whisper import WhisperModel

print("[TranscriptionAgent]: Loading Whisper model 'small'...")
whisper_model = WhisperModel("small", device="cpu", compute_type="int8")
print("[TranscriptionAgent]: Whisper model loaded.")

def transcribe_media(media_file_id: str, storage_path: str) -> dict:
    print(f"[TranscriptionAgent]: Received job for {media_file_id} at {storage_path}")
    
    local_file_path = f"temp_video_{media_file_id}.mp4"
    try:
        with open(local_file_path, 'wb') as f:
            res = supabase.storage.from_("media").download(storage_path)
            f.write(res)
        print(f"[TranscriptionAgent]: File downloaded to {local_file_path}")
    except Exception as e:
        print(f"[TranscriptionAgent]: ERROR downloading file: {e}")
        raise e
    
    print("[TranscriptionAgent]: Transcribing (this may take a while)...")
    segments, info = whisper_model.transcribe(local_file_path, beam_size=5)
    
    full_text = ""
    segment_list = []
    for segment in segments:
        full_text += segment.text + " "
        segment_list.append({"start": segment.start, "end": segment.end, "text": segment.text})
    
    print(f"[TranscriptionAgent]: Transcription complete. Language: {info.language}")
    
    try:
        os.remove(local_file_path)
        print(f"[TranscriptionAgent]: Cleaned up temp file {local_file_path}")
    except Exception as e:
        print(f"[TranscriptionAgent]: ERROR cleaning up file: {e}")
    
    return {
        "full_text": full_text.strip(),
        "language": info.language,
        "segments": segment_list
    }
app/services/analysis_service.py

Python

import json
from ollama import Client
from app.core.config import settings

ollama_client = Client(host=settings.OLLAMA_HOST)

def analyze_transcript(transcript_text: str) -> dict:
    print(f"[AnalysisAgent]: Received transcript for analysis.")
    
    prompt = f"""
    You are an expert business analyst. Analyze the following meeting transcript.
    Extract key decisions, action_items, and risks.
    Return your answer in a single, valid JSON object. Do not add any text before or after the JSON.
    
    The JSON structure must be:
    {{
      "summary": "A 2-3 sentence summary of the meeting.",
      "decisions": [
        {{"decision": "What was decided?", "reasoning": "Why was it decided?"}}
      ],
      "action_items": [
        {{"task": "The specific task to be done", "owner": "Who is responsible? (use 'Unknown' if not mentioned)"}}
      ],
      "risks": [
        {{"risk": "The potential problem identified", "mitigation": "What is the plan to manage it?"}}
      ]
    }}
    
    Transcript:
    "{transcript_text}"
    
    JSON:
    """
    
    print("[AnalysisAgent]: Sending to Llama 3 for extraction...")
    
    try:
        response = ollama_client.chat(
            model=settings.LLM_NAME,
            messages=[{'role': 'user', 'content': prompt}],
            format='json',
            options={'num_gpu': 0} # <-- FIX: Force to CPU
        )
        
        analysis_json_string = response['message']['content']
        print("[AnalysisAgent]: Analysis complete.")
        
        return json.loads(analysis_json_string)

    except Exception as e:
        print(f"[AnalysisAgent]: ERROR - {e}")
        return {"error": str(e)}
app/services/memory_service.py

Python

from app.db.supabase_client import supabase
from sentence_transformers import SentenceTransformer
from app.core.config import settings

print("[MemoryAgent]: Loading embedding model...")
embed_model = SentenceTransformer(settings.EMBEDDING_MODEL_NAME, device="cpu")
print("[MemoryAgent]: Embedding model loaded.")

def embed_and_store(media_file_id: str, transcript_data: dict, analysis_data: dict):
    print(f"[MemoryAgent]: Processing {media_file_id}")
    
    chunks_to_embed = []
    
    for segment in transcript_data.get("segments", []):
        chunks_to_embed.append({
            "media_file_id": media_file_id,
            "content": segment.get('text'), # <-- FIX: Use .get()
            "type": "transcript_chunk",
            "metadata": {"start": segment.get('start'), "end": segment.get('end')}
        })
        
    for decision in analysis_data.get("decisions", []):
        chunks_to_embed.append({
            "media_file_id": media_file_id,
            "content": f"Decision: {decision.get('decision')} (Reason: {decision.get('reasoning', 'N/A')})", # <-- FIX: Use .get()
            "type": "decision",
            "metadata": {}
        })

    for item in analysis_data.get("action_items", []):
        chunks_to_embed.append({
            "media_file_id": media_file_id,
            "content": f"Action Item: {item.get('task')} (Owner: {item.get('owner', 'Unknown')})", # <-- FIX: Use .get()
            "type": "action_item",
            "metadata": {}
        })
        
    print(f"[MemoryAgent]: Created {len(chunks_to_embed)} chunks.")
    
    if not chunks_to_embed:
        print("[MemoryAgent]: No chunks to embed. Skipping.")
        return {"status": "success", "chunks_added": 0}

    contents = [chunk['content'] for chunk in chunks_to_embed]
    embeddings = embed_model.encode(contents)
    
    print(f"[MemoryAgent]: Generated {len(embeddings)} embeddings.")
    
    records_to_insert = []
    for i, chunk in enumerate(chunks_to_embed):
        records_to_insert.append({
            "media_file_id": chunk['media_file_id'],
            "content": chunk['content'],
            "metadata": chunk['metadata'],
            "type": chunk['type'],
            "embedding": embeddings[i].tolist()
        })

    try:
        data, count = supabase.table('knowledge_chunks').insert(records_to_insert).execute()
        print(f"[MemoryAgent]: Successfully inserted {len(data)} chunks into Supabase.") # <-- FIX: len(data) not len(data.data)
        
    except Exception as e:
        print(f"[MemoryAgent]: ERROR inserting vector chunks - {e}")
        raise e
        
    try:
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
app/services/rag_service.py

Python

from app.db.supabase_client import supabase
from sentence_transformers import SentenceTransformer
from ollama import Client
from app.core.config import settings
from app.schemas.query import QueryRequest, QueryResponse, SourceNode

embed_model = SentenceTransformer(settings.EMBEDDING_MODEL_NAME, device="cpu")
ollama_client = Client(host=settings.OLLAMA_HOST)

class RAGService:
    def query(self, request: QueryRequest) -> QueryResponse:
        print(f"[RAGService]: Received query: {request.query_text}")
        
        query_vector = embed_model.encode(request.query_text).tolist()

        try:
            response = supabase.rpc('match_chunks', {
                'query_embedding': query_vector,
                'match_threshold': 0.4, # <-- FIX: Lowered threshold
                'match_count': 5
            }).execute()
            
            context_chunks = response.data
            
        except Exception as e:
            print(f"[RAGService]: Error retrieving from Supabase: {e}")
            return QueryResponse(answer="Error retrieving context.", sources=[])
            
        if not context_chunks:
            return QueryResponse(answer="I could not find any relevant information in the company memory.", sources=[])

        context_str = "\n\n".join(
            [f"Source (File ID: {chunk['media_file_id']}, Type: {chunk['type']})\nContent: {chunk['content']}" for chunk in context_chunks]
        )
        
        prompt = f"""
        You are an assistant. Answer the user's question based ONLY on the following context.
        Cite your sources using the File ID. Be concise.
        
        Context:
        {context_str}
        
        Question:
        {request.query_text}
        
        Answer:
        """

        try:
            llm_response = ollama_client.chat(
                model=settings.LLM_NAME,
                messages=[{'role': 'user', 'content': prompt}],
                options={'num_gpu': 0} # <-- FIX: Force to CPU
            )
            answer = llm_response['message']['content']
            
            sources = []
            for chunk in context_chunks:
                ts = chunk['metadata'].get('start') if chunk['metadata'] else None
                timestamp_str = str(ts) if ts is not None else None # <-- FIX: Convert float to string
                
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

rag_service = RAGService()
</details>

🖥️ Part 3: Frontend Setup (eme_frontend)
This section covers the Next.js user interface.

Step 3.1: Project Setup
We created the frontend as a sub-folder (though a sibling folder is recommended).

Commands (PowerShell):

PowerShell

# We assume you are in the eme_backend folder
cd ..
npx create-next-app@latest eme-frontend
cd eme-frontend
npm install @supabase/supabase-js
Error We Fixed: npm error Missing script: "dev"

Cause: Running npm run dev from the eme_backend folder instead of eme_frontend.

Solution: cd ..\eme-frontend before running npm run dev.

Step 3.2: Environment Configuration
Code (eme-frontend/.env.local): Create this file in the eme-frontend root. Use your PUBLIC ANON KEY here.

NEXT_PUBLIC_SUPABASE_URL=https://YOUR_PROJECT_ID.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=YOUR_ANON_KEY
NEXT_PUBLIC_EME_API_URL=http://127.0.0.1:8000
Error We Fixed: Error: supabaseUrl is required

Cause: The .env.local file was missing or in the wrong directory.

Solution: Created the file in the eme-frontend root and restarted the dev server.

Step 3.3: Supabase Security Policies
The frontend was blocked by Supabase's default security. We had to create policies.

Go to Supabase Dashboard > Authentication > Policies:

On media_files table: Create a new INSERT policy named Allow public insert with the WITH CHECK expression as true.

Go to Storage > media bucket > Policies:

Create an INSERT policy named Allow public uploads with WITH CHECK as true.

Create a SELECT policy named Allow public reads with USING expression as true.

Errors We Fixed:

Storage Error: new row violates row-level security policy (on media_files): Fixed with the database RLS policy.

Storage Error: new row violates row-level security policy (on media bucket): Fixed with the Storage RLS policies.

Step 3.4: Frontend Code (Final)
This is the final, working code for the frontend, including all bug fixes.

Code (eme-frontend/app/page.tsx):

TypeScript

"use client";

import { useState } from "react";
import { createClient } from "@supabase/supabase-js";

// --- Types for our app state ---
type Source = {
  file_name: string;
  timestamp: string | null;
  content_chunk: string;
};

type QueryResponse = {
  answer: string;
  sources: Source[];
};

// --- Initialize Supabase Client (client-side) ---
const supabaseUrl = process.env.NEXT_PUBLIC_SUPABASE_URL!;
const supabaseAnonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!;
const supabase = createClient(supabaseUrl, supabaseAnonKey);

// --- Get our Backend API URL ---
const EME_API_URL = process.env.NEXT_PUBLIC_EME_API_URL!;

export default function Home() {
  const [file, setFile] = useState<File | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [isProcessing, setIsProcessing] = useState(false);
  const [query, setQuery] = useState("");
  const [isQuerying, setIsQuerying] = useState(false);
  const [lastResponse, setLastResponse] = useState<QueryResponse | null>(null);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) {
      setFile(e.target.files[0]);
    }
  };

  /**
   * Step 2: Handle the upload and ingestion process
   */
  const handleUploadAndIngest = async () => {
    if (!file) {
      alert("Please select a file first.");
      return;
    }

    setIsUploading(true);

    // --- FIX: Sanitize file name to remove special characters ---
    const extension = file.name.split('.').pop();
    const nameWithoutExtension = file.name.substring(0, file.name.lastIndexOf('.')) || file.name;

    const sanitizedName = nameWithoutExtension
      .replace(/\s+/g, '_')          // Replace spaces with underscores
      .replace(/[^\w_-]/g, '')      // Remove all non-word, non-underscore, non-hyphen chars
      .substring(0, 50);          // Truncate to 50 chars

    const fileName = `${crypto.randomUUID()}-${sanitizedName}.${extension}`;
    const storagePath = `${fileName}`; // Use the non-public path
    // --- End of fix ---

    const { data: uploadData, error: uploadError } = await supabase.storage
      .from("media")
      .upload(storagePath, file);

    if (uploadError) {
      alert(`Storage Error: ${uploadError.message}`);
      setIsUploading(false);
      return;
    }

    console.log("File uploaded to:", storagePath);
    setIsUploading(false);
    setIsProcessing(true);

    const { data: fileRecord, error: insertError } = await supabase
      .from("media_files")
      .insert({
        file_name: fileName,
        storage_path: storagePath,
        status: "PENDING",
      })
      .select("id")
      .single();

    if (insertError) {
      alert(`Database Error: ${insertError.message}`);
      setIsProcessing(false);
      return;
    }

    const mediaFileId = fileRecord.id;
    console.log("File record created, ID:", mediaFileId);

    try {
      const response = await fetch(`${EME_API_URL}/api/v1/media/ingest`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          media_file_id: mediaFileId,
          storage_path: storagePath, // Send the non-public path
        }),
      });

      if (!response.ok) {
        throw new Error("Backend API failed to start job.");
      }

      const result = await response.json();
      console.log("Job started:", result);
      alert(
        "File is now processing in the background. This may take several minutes. You can query it soon."
      );
    } catch (error) {
      console.error(error);
      alert(`API Error: ${error.message}`);
    }

    setIsProcessing(false);
    setFile(null);
  };

  /**
   * Step 3: Handle querying the knowledge base
   */
  const handleQuery = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query) return;

    setIsQuerying(true);
    setLastResponse(null);

    try {
      const response = await fetch(`${EME_API_URL}/api/v1/knowledge/query`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query_text: query }),
      });

      if (!response.ok) {
        throw new Error("Query failed.");
      }

      const result = (await response.json()) as QueryResponse;
      setLastResponse(result);
    } catch (error) {
      console.error(error);
      alert(`Query Error: ${error.message}`);
    }

    setIsQuerying(false);
    setQuery("");
  };

  return (
    <main className="flex min-h-screen flex-col items-center p-24 bg-gray-900 text-white">
      <h1 className="text-4xl font-bold mb-8">Enterprise Memory Engine</h1>

      <div className="w-full max-w-lg p-6 bg-gray-800 rounded-lg shadow-md mb-8">
        <h2 className="text-2xl font-semibold mb-4">1. Ingest New Memory</h2>
        <input
          type="file"
          onChange={handleFileChange}
          accept="video/*,audio/*"
          className="mb-4 block w-full text-sm text-gray-400
            file:mr-4 file:py-2 file:px-4
            file:rounded-full file:border-0
            file:text-sm file:font-semibold
            file:bg-blue-600 file:text-white
            hover:file:bg-blue-700"
        />
        <button
          onClick={handleUploadAndIngest}
          disabled={!file || isUploading || isProcessing}
          className="w-full px-4 py-2 bg-blue-600 rounded-lg font-bold hover:bg-blue-700 disabled:bg-gray-500"
        >
          {isUploading
            ? "Uploading..."
            : isProcessing
            ? "Starting Job..."
            : "Upload & Process"}
        </button>
      </div>

      <div className="w-full max-w-lg p-6 bg-gray-800 rounded-lg shadow-md">
        <h2 className="text-2xl font-semibold mb-4">2. Query Your Brain</h2>
        <form onSubmit={handleQuery}>
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ask anything about your company's knowledge..."
            className="w-full p-2 mb-4 bg-gray-700 rounded border border-gray-600 text-white"
          />
          <button
            type="submit"
            disabled={isQuerying}
            className="w-full px-4 py-2 bg-green-600 rounded-lg font-bold hover:bg-green-700 disabled:bg-gray-500"
          >
            {isQuerying ? "Asking..." : "Ask"}
          </button>
        </form>

        {lastResponse && (
          <div className="mt-6 p-4 bg-gray-900 rounded-lg">
            <h3 className="text-xl font-semibold mb-2">Answer:</h3>
            <p className="text-gray-300 whitespace-pre-wrap mb-4">
              {lastResponse.answer}
            </p>
            <h4 className="text-lg font-semibold mb-2">Sources:</h4>
            <div className="space-y-2">
              {lastResponse.sources.map((source, i) => (
                <div key={i} className="p-2 bg-gray-800 rounded">
                  <p className="text-sm text-gray-400">
                    From: {source.file_name} (
                    {source.timestamp ? `Timestamp: ${source.timestamp}` : ""})
                  </p> {/* <-- FIX: Corrected </RAGService> typo --> */}
                  <p className="text-sm text-gray-200">
                    "{source.content_chunk}"
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </main>
  );
}
Errors We Fixed:

Storage Error: Invalid key: The file name from the browser (e.g., Luffy's #shorts.mp4) had special characters. We added a sanitization function in handleUploadAndIngest to clean the file name before uploading.

Parsing ecmascript source code failed ... Expected '</', got 'jsx text' : This was a simple typo in my code, where </RAGService> was used instead of </p>.

🚦 Part 4: How to Run
Terminal 1: Start Redis (if not already running)

PowerShell

docker start eme-redis
Terminal 2: Start Backend API

PowerShell

cd eme_backend
.\venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 0.0.0.0
Terminal 3: Start Backend Worker

PowerShell

cd eme_backend
.\venv\Scripts\Activate.ps1
.\worker.ps1
Terminal 4: Start Frontend

PowerShell

cd eme_frontend
npm run dev
Open http://localhost:3000 in your browser.