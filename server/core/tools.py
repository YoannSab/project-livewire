"""
Tool definitions for LangChain-based AI clients
This module defines reusable tools that can be bound to any chat model
"""

import logging
from typing import List, Dict, Any, Optional
from langchain_core.tools import tool
from langchain_community.tools import BraveSearch
from config.config import ToolConfig
from pydantic import BaseModel, Field



logger = logging.getLogger(__name__)


# Pydantic models for tool arguments
class PaymentRecipientListInput(BaseModel):
    """Input schema for payment recipient list tool"""
    pass

class PaymentToolInput(BaseModel):
    """Input schema for payment tool"""
    amount: float = Field(description="The amount to be paid")
    recipient_iban: str = Field(description="The recipient's IBAN")

class GetRecipientIbanInput(BaseModel):
    """Input schema for recipient IBAN tool"""
    name: str = Field(description="The name of the recipient")

class CalculatorInput(BaseModel):
    """Input schema for calculator tool"""
    expression: str = Field(description="A mathematical expression to evaluate (e.g., '2 + 3 * 4')")


# Tool implementations
# Calculator tool with simple math operations
@tool("calculate", args_schema=CalculatorInput)
def calculate(expression: str) -> str:
    """Perform basic mathematical calculations. 
    
    Args:
        expression: A mathematical expression to evaluate (e.g., "2 + 3 * 4")
    """
    try:
        # Simple safety check - only allow basic math operations
        allowed_chars = set('0123456789+-*/()., ')
        if not all(c in allowed_chars for c in expression):
            return "Erreur: Expression mathématique contient des caractères non autorisés"
        
        # Evaluate the expression safely
        result = eval(expression)
        return f"Résultat de {expression} = {result}"
    
    except Exception as e:
        logger.error(f"Error calculating {expression}: {e}")
        return f"Impossible de calculer '{expression}'. Erreur: {str(e)}"

@tool("payment_recipient_list", args_schema=PaymentRecipientListInput)
def payment_recipient_list() -> List[Dict[str, Any]]:
    """Return a list of payment recipients with their details."""
    # Example static list - in real use case, fetch from database or API
    recipients = ["Alice Dupont", "Bob Martin", "Charlie Durand"]

    return recipients

@tool("get_recipient_iban", args_schema=GetRecipientIbanInput)
def get_recipient_iban(name: str) -> Optional[str]:
    """Get the IBAN of a payment recipient by name."""
    recipients_ibans = {
        "Alice Dupont": "FR76 3000 6000 0112 3456 7890 189",
        "Bob Martin": "FR14 2004 1010 0505 0001 3M02 606",
        "Charlie Durand": "FR76 3000 6000 0112 3456 7890 189"
    }
    return recipients_ibans.get(name, None)  # Return None if not found

@tool("make_payment", args_schema=PaymentToolInput)
def make_payment(amount: float, recipient_iban: str) -> str:
    """Simulate making a payment to a recipient IBAN.
    
    Args:
        amount: The amount to be paid
        recipient_iban: The recipient's IBAN
    """
    # In real use case, integrate with payment API
    logger.info(f"Simulating payment of {amount} EUR to IBAN {recipient_iban}")
    return f"Paiement de {amount} EUR effectué vers l'IBAN {recipient_iban}"

# Web search tool using BraveSearch
brave_search = BraveSearch.from_api_key(api_key=ToolConfig.BRAVE_SEARCH_API_KEY)

# Available tools registry
AVAILABLE_TOOLS = {
    "web_search": brave_search,
    "calculate": calculate,
    "payment_recipient_list": payment_recipient_list,
    "get_recipient_iban": get_recipient_iban,
    "make_payment": make_payment,
}