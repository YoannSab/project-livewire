"""
OpenAI client implementation using LangChain
"""

import logging
from typing import List
from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI, AzureChatOpenAI
from .langchain_client import LangChainClient
from config.config import api_config

logger = logging.getLogger(__name__)

class OpenAIClient(LangChainClient):
    """OpenAI client using LangChain"""
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        
    def _create_chat_model(self) -> BaseChatModel:
        """Create and return the OpenAI chat model"""
        self.set_model(api_config.model)
        
        # Check if using Azure OpenAI or standard OpenAI
        if api_config.azure_openai_base_url:
            # Azure OpenAI
            return AzureChatOpenAI(
                api_key=api_config.api_key,
                azure_endpoint=api_config.azure_openai_base_url,
                azure_deployment=api_config.model,
                api_version=api_config.azure_open_api_version,
                temperature=0.7,
                max_tokens=1000
            )
        else:
            # Standard OpenAI
            return ChatOpenAI(
                api_key=api_config.api_key,
                model=api_config.model,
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