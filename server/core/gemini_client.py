"""
Gemini client initialization and connection management for standard API
"""

import logging
import os
from typing import Dict, Any, Optional
from google import genai
from google.genai import types
from google.genai.chats import Chat
from config.config import api_config, ConfigurationError
from .abstract_client import AbstractClient


logger = logging.getLogger(__name__)

class GeminiClient(AbstractClient):
    """Gemini client for standard text API"""
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        
    def initialize(self) -> None:
        """Initialize the Gemini client and model"""
        try:
            if api_config.use_vertex:
                # Vertex AI configuration
                self.client = genai.Client(
                    vertexai=True,
                    project=api_config.gcp_project_id,
                    location=api_config.gcp_location
                )
                logger.info(f"Initializing Vertex AI client with model: {api_config.model}")
            else:
                # Development endpoint configuration
                self.client = genai.Client(api_key=api_config.api_key)
                logger.info(f"Initializing development client with model: {api_config.model}")

            self.set_model(api_config.model)
            self.is_initialized = True
            logger.info("Gemini client initialized successfully")
            
        except ConfigurationError as e:
            logger.error(f"Configuration error while creating Gemini client: {str(e)}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error while creating Gemini client: {str(e)}")
            raise
    
    def create_chat_session(self, session_id: str) -> Chat:
        """Create a new chat session for a given session ID"""
        if not self.is_ready():
            raise RuntimeError("Gemini client not initialized")

        history = [types.Content(role="user", parts=[types.Part(text=self.system_instructions)])]
        chat_session = self.client.chats.create(model=self.model, history=history)
        self.chat_sessions[session_id] = chat_session
        logger.info(f"Created new chat session for session_id: {session_id}")
        return chat_session
    
    def send_message(self, message, session_id = None):
        if session_id is None:
            raise ValueError("session_id must be provided to send a message")
        chat_session: Chat = self.get_chat_session(session_id)
        response = chat_session.send_message(message)
        response_text = response.text if response and hasattr(response, 'text') else "No response text"
        logger.info(f"Received response from Gemini: {response_text}")
        return response_text

    def get_available_models(self) -> list[str]:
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