"""
Gemini client implementation using LangChain
"""

import logging
from typing import List
from langchain_core.language_models import BaseChatModel
from langchain_google_genai import ChatGoogleGenerativeAI
from .langchain_client import LangChainClient
from config.config import api_config

logger = logging.getLogger(__name__)

class GeminiClient(LangChainClient):
    """Gemini client using LangChain"""
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        
    def _create_chat_model(self) -> BaseChatModel:
        """Create and return the Gemini chat model"""
        self.set_model(api_config.model)
        
        if api_config.use_vertex:
            # Vertex AI configuration
            return ChatGoogleGenerativeAI(
                model=api_config.model,
                project=api_config.gcp_project_id,
                location=api_config.gcp_location,
                temperature=0.7,
                max_tokens=1000
            )
        else:
            # Development endpoint configuration
            return ChatGoogleGenerativeAI(
                model=api_config.model,
                google_api_key=api_config.api_key,
                temperature=0.7,
                max_tokens=1000
            )
    
    def get_available_models(self) -> List[str]:
        """Get list of available models for this client"""
        if api_config.use_vertex:
            return [
                'gemini-2.0-flash-exp',
                'gemini-1.5-pro',
                'gemini-1.5-flash'
            ]
        else:
            return [
                'gemini-2.0-flash-exp',
                'gemini-1.5-pro',
                'gemini-1.5-flash',
                'gemini-1.0-pro'
            ]