"""
OpenAI client implementation using LangChain
"""

import logging
from typing import List
from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI, AzureChatOpenAI
from .langchain_client import LangChainClient
from config.config import ApiConfig

logger = logging.getLogger(__name__)

class OpenAIClient(LangChainClient):
    """OpenAI client using LangChain"""
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        
    def _create_chat_model(self) -> BaseChatModel:
        """Create and return the OpenAI chat model"""
        self.set_model(ApiConfig.MODEL)
        
        # Check if using Azure OpenAI or standard OpenAI
        if ApiConfig.AZURE_OPENAI_BASE_URL:
            # Azure OpenAI
            return AzureChatOpenAI(
                api_key=ApiConfig.API_KEY,
                azure_endpoint=ApiConfig.AZURE_OPENAI_BASE_URL,
                azure_deployment=ApiConfig.MODEL,
                api_version=ApiConfig.AZURE_OPEN_API_VERSION,
                temperature=0.7,
                max_tokens=1000
            )
        else:
            # Standard OpenAI
            return ChatOpenAI(
                api_key=ApiConfig.API_KEY,
                model=ApiConfig.MODEL,
                temperature=0.7,
                max_tokens=1000
            )
    
    def get_available_models(self) -> List[str]:
        """Get list of available models for this client"""
        return [
            'gpt-4o',
            'gpt-4o-mini',
            'gpt-4-turbo',
            'gpt-4',
            'gpt-3.5-turbo'
        ]