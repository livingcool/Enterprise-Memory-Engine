# File: app/services/analysis_service.py

import json
from ollama import Client
from app.core.config import settings

ollama_client = Client(host=settings.OLLAMA_HOST)

def analyze_transcript(transcript_text: str) -> dict:
    """
    Uses Llama 3 to extract the "Golden JSON" from a transcript.
    """
    print(f"[AnalysisAgent]: Received transcript for analysis.")
    
    prompt = f"""
    You are an expert business analyst. Analyze the following meeting transcript.
    Extract key decisions, action items, and risks.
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
            format='json', # Request JSON output
            # --- THIS IS THE FIX ---
            options={'num_gpu': 0} # Force to CPU
        )
        
        analysis_json_string = response['message']['content']
        print("[AnalysisAgent]: Analysis complete.")
        
        return json.loads(analysis_json_string)

    except Exception as e:
        print(f"[AnalysisAgent]: ERROR - {e}")
        return {"error": str(e)}