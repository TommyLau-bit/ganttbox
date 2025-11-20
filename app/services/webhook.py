"""
Webhook service for sending alert notifications to external endpoints.
"""
from __future__ import annotations
import httpx
from ..config import settings
from typing import Optional


async def send_webhook(payload: dict, url: Optional[str] = None) -> bool:
    """
    Send alert data to a webhook URL.
    
    Args:
        payload: Dictionary containing alert data
        url: Webhook URL (if None, uses WEBHOOK_URL from settings)
    
    Returns:
        True if successful, False otherwise
    """
    webhook_url = url or getattr(settings, 'webhook_url', None)
    if not webhook_url:
        return False
    
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(webhook_url, json=payload)
            response.raise_for_status()
            return True
    except Exception as e:
        print(f"Webhook error: {e}")
        return False

