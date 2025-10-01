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

class ApiConfig():
    """Configuration for API access"""

    def __init__(self):
        self.client_type: Optional[ClientType] = ClientType(os.getenv('AI_CLIENT_TYPE', 'gemini').lower())
        
        self.use_vertex: bool = os.getenv('USE_VERTEX', 'false').lower() == 'true'
        self.gcp_project_id: Optional[str] = os.getenv('GCP_PROJECT_ID')
        self.gcp_location: Optional[str] = os.getenv('GCP_LOCATION', 'us-central1')
        self.gemini_api_key: Optional[str] = os.getenv('GEMINI_API_KEY')
        self.gemini_model: Optional[str] = os.getenv('GEMINI_MODEL')

        self.openai_api_key: Optional[str] = os.getenv('OPENAI_API_KEY')
        self.azure_openai_base_url: Optional[str] = os.getenv('AZURE_OPENAI_BASE_URL')
        self.azure_open_api_version: Optional[str] = os.getenv('AZURE_OPENAI_API_VERSION')
        self.openai_model: Optional[str] = os.getenv('OPENAI_MODEL')

        self.instructions_file: Optional[str] = os.getenv('INSTRUCTIONS_FILE')

        self.model_armor_enabled: bool = os.getenv('MODEL_ARMOR_ENABLED', 'false').lower() == 'true'
        self.model_armor_location: Optional[str] = os.getenv('MODEL_ARMOR_LOCATION')
        self.model_armor_template_id: Optional[str] = os.getenv('MODEL_ARMOR_TEMPLATE_ID')

        self.model = self.gemini_model if self.client_type == ClientType.GEMINI else self.openai_model
        self.api_key = self.gemini_api_key if self.client_type == ClientType.GEMINI else self.openai_api_key

    def validate(self) -> None:
        """Validate configuration"""
        if self.client_type == ClientType.GEMINI:
            if self.use_vertex and (not self.gcp_project_id or not self.gcp_location):
                raise ConfigurationError("GCP_PROJECT_ID and GCP_LOCATION must be set when using Vertex AI")
            if not self.use_vertex and not self.gemini_api_key:
                raise ConfigurationError("API_KEY must be set for Gemini client when not using Vertex AI")
        elif self.client_type == ClientType.OPENAI:
            if not self.openai_api_key:
                raise ConfigurationError("API_KEY must be set for OpenAI client")
            if self.azure_openai_base_url and not self.azure_open_api_version:
                raise ConfigurationError("AZURE_OPENAI_API_VERSION must be set when using AZURE_OPENAI_BASE_URL")
        else:
            raise ConfigurationError(f"Unsupported client type: {self.client_type}")
        if self.model_armor_enabled and (not self.model_armor_location or not self.model_armor_template_id):
            raise ConfigurationError("MODEL_ARMOR_LOCATION and MODEL_ARMOR_TEMPLATE_ID must be set if MODEL_ARMOR_ENABLED is true")

api_config = ApiConfig()
api_config.validate()