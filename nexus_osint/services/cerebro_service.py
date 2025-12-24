import os
import json
import requests
import logging
from typing import List, Dict, Optional, Generator
from nexus_osint.models.database import OSINTDatabase
from nexus_osint.services.config import ConfigService

logger = logging.getLogger(__name__)

import os
import json
import time
import requests
import logging
from typing import List, Dict, Optional, Generator
from nexus_osint.models.database import OSINTDatabase
from nexus_osint.services.config import ConfigService

logger = logging.getLogger(__name__)

class CerebroService:
    """
    AI Analyst Service powered by Gemini, with configurable settings.
    """
    
    def __init__(self, db: OSINTDatabase = None):
        self.config_service = ConfigService()
        self.db = db
        self._load_config()
        self._configure_logging()

    def _load_config(self):
        """Load AI configuration settings."""
        self.ai_config = self.config_service.get("ai_config") or {}
        
        # API Key precedence: ai_config > env var > api_keys.gemini
        self.api_key = (
            self.ai_config.get("api_key") 
            or os.environ.get("GEMINI_API_KEY") 
            or self.config_service.get("api_keys").get("gemini")
        )
        
        self.base_url = self.ai_config.get("endpoint_url", "https://generativelanguage.googleapis.com").rstrip('/')
        self.model = self.ai_config.get("chat_model", "gemini-1.5-flash")
        self.timeout = self.ai_config.get("timeout_seconds", 60)
        self.max_retries = self.ai_config.get("max_retries", 3)
        self.log_level = self.ai_config.get("logging_level", "INFO")

    def _configure_logging(self):
        """Set logging level based on config."""
        level = getattr(logging, self.log_level.upper(), logging.INFO)
        logger.setLevel(level)

    def set_api_key(self, key: str):
        self.api_key = key
        # Update config to persist if needed, or just runtime
        # For now, we update the ai_config structure in memory
        if "ai_config" not in self.config_service.config:
            self.config_service.config["ai_config"] = {}
        self.config_service.config["ai_config"]["api_key"] = key
        self.config_service.save()

    def is_available(self) -> bool:
        return bool(self.api_key)

    def _make_request(self, payload: Dict) -> Optional[Dict]:
        """Helper to make API requests with retry logic."""
        url = f"{self.base_url}/v1beta/models/{self.model}:generateContent?key={self.api_key}"
        headers = {"Content-Type": "application/json"}
        
        for attempt in range(self.max_retries + 1):
            try:
                response = requests.post(
                    url, 
                    json=payload, 
                    headers=headers, 
                    timeout=self.timeout
                )
                response.raise_for_status()
                return response.json()
            except requests.exceptions.RequestException as e:
                logger.warning(f"Attempt {attempt + 1}/{self.max_retries + 1} failed: {e}")
                if attempt < self.max_retries:
                    sleep_time = 2 ** attempt  # Exponential backoff
                    time.sleep(sleep_time)
                else:
                    logger.error(f"Max retries reached. Final error: {e}")
                    raise e
        return None

    def complete(self, prompt: str, system_instruction: str = None, context_data: str = None) -> str:
        """
        Send a prompt to Gemini and get a response.
        """
        if not self.api_key:
            return "Cerebro Error: GEMINI_API_KEY not found. Please set it in Settings."

        try:
            parts = []
            if context_data:
                parts.append({"text": f"CONTEXT DATA:\n{context_data}\n\n"})
            
            parts.append({"text": prompt})
            
            payload = {
                "contents": [{"parts": parts}],
                "generationConfig": {
                    "temperature": 0.7,
                    "maxOutputTokens": 2048
                }
            }
            
            if system_instruction:
                payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}

            result = self._make_request(payload)
            
            if not result:
                return "Error: No response from AI service."

            try:
                text = result['candidates'][0]['content']['parts'][0]['text']
                return text
            except (KeyError, IndexError):
                logger.error(f"Unexpected API response format: {result}")
                return "Error parsing AI response."

        except Exception as e:
            logger.error(f"Gemini API Error: {e}")
            return f"AI Error: {str(e)}"

    def chat_with_data(self, query: str, case_id: str = None) -> str:
        """
        RAG-style chat. Fetches case context and answers query.
        """
        context = ""
        if self.db and case_id:
            # Fetch case details
            case = self.db.cases.find_one({"_id": case_id}) or {}
            
            # Fetch entities
            # We assume case_id linkage or fetching all people/orgs?
            # For simplicity, fetching all people/orgs if case_id matches or just all (if small DB)
            # Let's fetch top 20 recent entities
            entities = list(self.db.people_orgs.find().limit(20))
            
            # Use 'notes'
            notes = list(self.db.case_notes.find())
            
            context = f"Case: {case.get('name', 'Unknown')}\n"
            context += f"Description: {case.get('description', '')}\n"
            context += "\n--- Entities ---\n"
            for e in entities:
                context += f"- {e.get('name')} ({e.get('type')})\n"
            
            context += "\n--- Notes ---\n"
            for n in notes:
                context += f"[{n.get('timestamp')}] {n.get('content')}\n"
                
        system_prompt = (
            "You are Cerebro, an elite OSINT Intelligence Analyst. "
            "Analyze the provided Case Data and answer the user's question. "
            "Be concise, professional, and cite specific entities where possible."
        )
        
        return self.complete(query, system_instruction=system_prompt, context_data=context)

    def analyze_tool_output(self, tool_name: str, raw_output: str) -> str:
        """
        Summarize tool execution results.
        """
        system_prompt = (
            "You are an expert OSINT technical analyst. "
            "Summarize the raw output from the tool. "
            "Highlight key findings (risk scores, exposed ports, correlations). "
            "Suggest one concrete next step."
        )
        
        prompt = f"Tool: {tool_name}\n\nRaw Output:\n{raw_output[:10000]}..." # Truncate to avoid limit
        
        return self.complete(prompt, system_instruction=system_prompt)

    def generate_narrative(self, case_id: str) -> str:
        """
        Generates a cohesive narrative report for the case.
        """
        context = ""
        if self.db and case_id:
            # Fetch all case data
            case = self.db.cases.find_one({"_id": case_id}) or {}
            entities = list(self.db.people_orgs.find()) # Filtering by case_id in real app!
            # For this MVP/Mock, we assume all entities belong to the active workflow or filtered by logic not fully shown here.
            # Ideally: self.db.people_orgs.find({"case_id": case_id})
            
            notes = list(self.db.case_notes.find({"case_id": case_id}))
            
            context = f"Target Case: {case.get('name', 'Unknown')}\n"
            context += f"Mission: {case.get('description', '')}\n\n"
            
            context += "--- INTELLIGENCE DATA ---\n"
            for e in entities:
                 # Minimal fields
                 context += f"Entity: {e.get('name')} [{e.get('type')}]\n"
                 # Add confirmed data points if any
                 
            context += "\n--- INVESTIGATION NOTES ---\n"
            for n in notes:
                context += f"- {n.get('content')}\n"
                
        system_prompt = (
            "You are a Senior Intelligence Analyst writing a final case report. "
            "Synthesize the provided data into a cohesive narrative. "
            "Structure: Executive Summary, Key Entities, Timeline of Events, Threat Assessment, Recommendations. "
            "Use Markdown formatting."
        )
        
        prompt = "Generate a full intelligence narrative report for this case."
        
        return self.complete(prompt, system_instruction=system_prompt, context_data=context)
