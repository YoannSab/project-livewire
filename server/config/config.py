"""
Configuration for Vertex AI Gemini Multimodal Live Proxy Server
"""

import os
import logging
from typing import Optional
from dotenv import load_dotenv
from enum import Enum

logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

class ClientType(Enum):
    GEMINI = "gemini"
    OPENAI = "openai"

class ConfigurationError(Exception):
    """Custom exception for configuration errors"""
    pass

class ApiConfig:
    """Configuration for API access"""
    
    # Client configuration
    CLIENT_TYPE: ClientType = ClientType(os.getenv('AI_CLIENT_TYPE', 'gemini').lower())
    
    # Vertex AI / GCP configuration
    USE_VERTEX: bool = os.getenv('USE_VERTEX', 'false').lower() == 'true'
    GCP_PROJECT_ID: Optional[str] = os.getenv('GCP_PROJECT_ID')
    GCP_LOCATION: Optional[str] = os.getenv('GCP_LOCATION', 'us-central1')
    
    # Gemini configuration
    GEMINI_API_KEY: Optional[str] = os.getenv('GEMINI_API_KEY')
    GEMINI_MODEL: Optional[str] = os.getenv('GEMINI_MODEL')
    
    # OpenAI configuration
    OPENAI_API_KEY: Optional[str] = os.getenv('OPENAI_API_KEY')
    AZURE_OPENAI_BASE_URL: Optional[str] = os.getenv('AZURE_OPENAI_BASE_URL')
    AZURE_OPEN_API_VERSION: Optional[str] = os.getenv('AZURE_OPENAI_API_VERSION')
    OPENAI_MODEL: Optional[str] = os.getenv('OPENAI_MODEL')
    
    # Instructions file
    INSTRUCTIONS_FILE: Optional[str] = os.getenv('INSTRUCTIONS_FILE')
    
    # Model Armor configuration
    MODEL_ARMOR_ENABLED: bool = os.getenv('MODEL_ARMOR_ENABLED', 'false').lower() == 'true'
    MODEL_ARMOR_LOCATION: Optional[str] = os.getenv('MODEL_ARMOR_LOCATION')
    MODEL_ARMOR_TEMPLATE_ID: Optional[str] = os.getenv('MODEL_ARMOR_TEMPLATE_ID')
    
    # Streaming configuration
    STREAMING_ENABLED: bool = os.getenv('STREAMING_ENABLED', 'false').lower() == 'true'
    
    # Computed properties
    MODEL: Optional[str] = GEMINI_MODEL if CLIENT_TYPE == ClientType.GEMINI else OPENAI_MODEL
    API_KEY: Optional[str] = GEMINI_API_KEY if CLIENT_TYPE == ClientType.GEMINI else OPENAI_API_KEY

    @staticmethod
    def validate() -> None:
        """Validate configuration"""
        if ApiConfig.CLIENT_TYPE == ClientType.GEMINI:
            if ApiConfig.USE_VERTEX and (not ApiConfig.GCP_PROJECT_ID or not ApiConfig.GCP_LOCATION):
                raise ConfigurationError("GCP_PROJECT_ID and GCP_LOCATION must be set when using Vertex AI")
            if not ApiConfig.USE_VERTEX and not ApiConfig.GEMINI_API_KEY:
                raise ConfigurationError("API_KEY must be set for Gemini client when not using Vertex AI")
        elif ApiConfig.CLIENT_TYPE == ClientType.OPENAI:
            if not ApiConfig.OPENAI_API_KEY:
                raise ConfigurationError("API_KEY must be set for OpenAI client")
            if ApiConfig.AZURE_OPENAI_BASE_URL and not ApiConfig.AZURE_OPEN_API_VERSION:
                raise ConfigurationError("AZURE_OPENAI_API_VERSION must be set when using AZURE_OPENAI_BASE_URL")
        else:
            raise ConfigurationError(f"Unsupported client type: {ApiConfig.CLIENT_TYPE}")
        if ApiConfig.MODEL_ARMOR_ENABLED and (not ApiConfig.MODEL_ARMOR_LOCATION or not ApiConfig.MODEL_ARMOR_TEMPLATE_ID):
            raise ConfigurationError("MODEL_ARMOR_LOCATION and MODEL_ARMOR_TEMPLATE_ID must be set if MODEL_ARMOR_ENABLED is true")

        if ApiConfig.STREAMING_ENABLED and ApiConfig.MODEL_ARMOR_ENABLED:
            raise ConfigurationError("STREAMING_ENABLED cannot be true when MODEL_ARMOR_ENABLED is true")

class ToolConfig:
    """Configuration for tools"""
    
    TOOL_ENABLED: bool = os.getenv('TOOL_ENABLED', 'false').lower() == 'true'
    BRAVE_SEARCH_API_KEY: Optional[str] = os.getenv('BRAVE_SEARCH_API_KEY')

    @staticmethod
    def validate() -> None:
        """Validate tool configuration"""
        if ToolConfig.TOOL_ENABLED and not ToolConfig.BRAVE_SEARCH_API_KEY:
            raise ConfigurationError("BRAVE_SEARCH_API_KEY must be set if TOOL_ENABLED is true")

# Validate configurations
ApiConfig.validate()
ToolConfig.validate()