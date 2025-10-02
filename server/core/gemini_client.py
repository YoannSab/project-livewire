"""
Gemini client implementation using LangChain with tool calling support
"""

import logging
from typing import List
from langchain_core.language_models import BaseChatModel
from .langchain_client import LangChainClient
from config.config import ApiConfig

logger = logging.getLogger(__name__)

class GeminiClient(LangChainClient):
    """Gemini client using LangChain with tool calling support"""
    
    def __init__(self, **kwargs):
        # Set default tools for Gemini if not specified       
        super().__init__(**kwargs)
        
    def _create_chat_model(self) -> BaseChatModel:
        """Create and return the Gemini chat model"""
        self.set_model(ApiConfig.MODEL)
        
        if ApiConfig.USE_VERTEX:
            # Vertex AI configuration - use ChatVertexAI
            from langchain_google_vertexai import ChatVertexAI
            return ChatVertexAI(
                model=ApiConfig.MODEL,
                project=ApiConfig.GCP_PROJECT_ID,
                location=ApiConfig.GCP_LOCATION,
                temperature=0.7,
                max_tokens=1000
            )
        else:
            # use ChatGoogleGenerativeAI
            from langchain_google_genai import ChatGoogleGenerativeAI
            return ChatGoogleGenerativeAI(
                model=ApiConfig.MODEL,
                google_api_key=ApiConfig.API_KEY,
                temperature=0.7,
                max_tokens=1000
            )
    
    def get_available_models(self) -> List[str]:
        """Get list of available models for this client"""
        if ApiConfig.USE_VERTEX:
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