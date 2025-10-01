"""
OpenAI client implementation for model-agnostic architecture
"""

import logging
import os
from typing import Dict, List
from .abstract_client import AbstractClient
from config.config import api_config
from openai import OpenAI

logger = logging.getLogger(__name__)

class OpenAIClient(AbstractClient):
    """OpenAI client for ChatGPT API"""
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        
    def initialize(self) -> None:
        """Initialize the OpenAI client"""
        try:
            self.client = OpenAI(api_key=api_config.api_key, base_url=api_config.base_url)

            # Set default model
            model_name = api_config.model
            self.set_model(model_name)
            self.is_initialized = True
            
            logger.info(f"OpenAI client initialized successfully with model: {model_name}")
            
        except Exception as e:
            logger.error(f"Error initializing OpenAI client: {str(e)}")
            raise
    
    def create_chat_session(self, session_id: str) -> List[Dict[str, str]]:
        """Create a new chat session for a given session ID"""
        if not self.is_ready():
            raise RuntimeError("OpenAI client not initialized")
        
        # Initialize with system message
        conversation = [{"role": "system", "content": self.system_instructions}]
        
        self.chat_sessions[session_id] = conversation
        logger.info(f"Created new chat session for session_id: {session_id}")
        return conversation
    
    def get_chat_session(self, session_id: str) -> List[Dict[str, str]]:
        """Get existing chat session or create new one"""
        if session_id not in self.chat_sessions:
            return self.create_chat_session(session_id)
        return self.chat_sessions[session_id]
    
    def _load_system_instructions(self) -> str:
        """Load system instructions from file"""
        try:
            with open('config/system-instructions.txt', 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            logger.warning(f"Failed to load system instructions: {e}")
            return "You are a helpful AI assistant."
    
    def send_message(self, message: str, session_id: str = None) -> str:
        """Send a message to OpenAI and get response"""
        try:
            if not self.is_ready():
                raise RuntimeError("OpenAI client not initialized")
            
            if session_id is None:
                session_id = "default"
            
            conversation = self.get_chat_session(session_id)
            
            # Add user message to conversation
            conversation.append({"role": "user", "content": message})
            
            logger.info(f"Sending message to OpenAI (session: {session_id}): {message[:100]}...")
            
            # Make API call
            response = self.client.chat.completions.create(
                model=self.model,
                messages=conversation,
                max_tokens=1000,
                temperature=0.7
            )
            
            if response.choices and response.choices[0].message:
                assistant_message = response.choices[0].message.content
                
                # Add assistant response to conversation
                conversation.append({"role": "assistant", "content": assistant_message})
                
                logger.info(f"Received response from OpenAI (session: {session_id}): {assistant_message[:100]}...")
                return assistant_message
            else:
                logger.warning("Empty response from OpenAI")
                return "Je n'ai pas pu générer une réponse. Pouvez-vous reformuler votre question ?"
                
        except Exception as e:
            logger.error(f"Error sending message to OpenAI: {e}")
            return f"Erreur lors de la communication avec l'IA : {str(e)}"
    
    def reset_conversation(self, session_id: str) -> None:
        """Reset the conversation for a specific session"""
        if session_id in self.chat_sessions:
            del self.chat_sessions[session_id]
        
        # Create new session
        self.create_chat_session(session_id)
        logger.info(f"Chat session reset for session_id: {session_id}")
    
    async def validate_connection(self) -> bool:
        """Validate if the client connection is working"""
        try:
            if not self.is_ready():
                return False
            
            # Simple test message
            test_session = "validation_test"
            response = await self.send_message("Hello", test_session)
            
            # Clean up test session
            if test_session in self.chat_sessions:
                del self.chat_sessions[test_session]
            
            return bool(response and not response.startswith("Erreur"))
        except Exception as e:
            logger.error(f"Connection validation failed: {e}")
            return False
    
    def get_available_models(self) -> List[str]:
        """Get list of available models for this client"""
        return [
            'gpt-4o',
            'gpt-4o-mini',
            'gpt-4-turbo',
            'gpt-4',
            'gpt-3.5-turbo'
        ]