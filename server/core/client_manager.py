"""
Client manager
"""

import logging
from typing import Dict, Optional
from .langchain_client import LangChainClient
from config.config import ClientType

logger = logging.getLogger(__name__)

class ClientManager:
    """Singleton manager for AI clients - one client instance per type"""
    
    _instance = None
    _clients: Dict[str, LangChainClient] = {}
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def get_client(self, client_type: ClientType) -> Optional[LangChainClient]:
        """Get or create a client instance (singleton per type)"""
        
        if client_type in self._clients:
            return self._clients[client_type]
        
        # Create new client if it doesn't exist
        try:
            if client_type == ClientType.GEMINI:
                from .gemini_client import GeminiClient
                client = GeminiClient()
                client.initialize()
                self._clients[client_type] = client
                logger.info(f"Created singleton {client_type} client")
                return client

            elif client_type == ClientType.OPENAI:
                try:
                    from .openai_client import OpenAIClient
                    client = OpenAIClient()
                    client.initialize()
                    self._clients[client_type] = client
                    logger.info(f"Created singleton {client_type} client")
                    return client
                except ImportError:
                    logger.warning("OpenAI client requested but langchain-openai package not installed")
                    return None
            
            else:
                logger.error(f"Unknown client type: {client_type}")
                return None
                
        except Exception as e:
            logger.error(f"Failed to create {client_type} client: {e}")
            return None
    
    def get_available_clients(self) -> list[str]:
        """Get list of currently initialized clients"""
        return list(self._clients.keys())

# Global singleton instance
client_manager = ClientManager()