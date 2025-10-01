"""
Test script for LangChain-based clients
"""

import sys
import os
import logging

# Add the server directory to the path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from core.client_manager import client_manager
from config.config import ClientType

# Setup logging
logging.basicConfig(level=logging.INFO)

def test_openai_client():
    """Test OpenAI client"""
    print("Testing OpenAI client...")
    try:
        client = client_manager.get_client(ClientType.OPENAI)
        if client:
            print(f"✓ OpenAI client created successfully")
            print(f"✓ Available models: {client.get_available_models()}")
            print(f"✓ Is ready: {client.is_ready()}")
            
            # Test message
            response = client.send_message("Hello, this is a test message", "test_session")
            print(f"✓ Test response: {response[:100]}...")
            
        else:
            print("✗ Failed to create OpenAI client")
    except Exception as e:
        print(f"✗ Error testing OpenAI client: {e}")

def test_gemini_client():
    """Test Gemini client"""
    print("\nTesting Gemini client...")
    try:
        client = client_manager.get_client(ClientType.GEMINI)
        if client:
            print(f"✓ Gemini client created successfully")
            print(f"✓ Available models: {client.get_available_models()}")
            print(f"✓ Is ready: {client.is_ready()}")
            
            # Test message
            response = client.send_message("Hello, this is a test message", "test_session")
            print(f"✓ Test response: {response[:100]}...")
            
        else:
            print("✗ Failed to create Gemini client")
    except Exception as e:
        print(f"✗ Error testing Gemini client: {e}")

if __name__ == "__main__":
    print("Testing LangChain-based clients...")
    test_openai_client()
    test_gemini_client()
    print("\nTest completed!")