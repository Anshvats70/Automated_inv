"""
StockOne API Authentication and Client Module
Handles OAuth2 authentication and API calls to StockOne inventory system
"""
import os
import time
import logging
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
import requests
from requests.exceptions import RequestException
from dotenv import load_dotenv

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('stockone')

# Load environment variables
load_dotenv()


class StockOneClient:
    """StockOne API Client with OAuth2 authentication and token caching"""
    
    def __init__(self):
        self.base_url = "https://rzn1-be.stockone.com/"
        self.client_id = "l8UrLm76SyAa2DgIASfTGyCZcG3BUz2rMZvRvq4r"
        self.client_secret = "3W1XUiCAJrciirAMjuaTzbGZdKYHFH74q6f7s7CR5gCg9Ly6vdjnHXnITVy7qeDhnBz6QbaVgGV6H23x4esKGkkfwjyk7YiBhtNuBDDZFnv8ZyamHaWKRUEZGb1cXmFg"
        
        # Token caching
        self._access_token = None
        self._token_expires_at = None
        
        # Initialize token
        self._ensure_token()
    
    def _ensure_token(self):
        """Ensure we have a valid access token, refresh if needed"""
        if self._access_token is None or self._is_token_expired():
            self._access_token = self._get_auth_token()
            # Token valid for 600 minutes (10 hours)
            self._token_expires_at = datetime.now() + timedelta(minutes=600)
            logger.info(f"StockOne auth token acquired: {self._access_token[:20]}...")
        else:
            logger.info("Using cached StockOne token")
    
    def _is_token_expired(self) -> bool:
        """Check if the current token is expired"""
        if self._token_expires_at is None:
            return True
        # Add 5-minute buffer before expiration
        return datetime.now() >= (self._token_expires_at - timedelta(minutes=5))
    
    def _get_auth_token(self) -> str:
        """
        Get OAuth2 access token using client credentials flow
        
        Returns:
            str: Access token
        """
        try:
            url = f"{self.base_url}o/token/"
            headers = {
                'Content-Type': 'application/x-www-form-urlencoded'
            }
            data = {
                'client_id': self.client_id,
                'client_secret': self.client_secret,
                'grant_type': 'client_credentials'
            }
            
            logger.info(f"Requesting StockOne auth token from {url}")
            response = requests.post(url, headers=headers, data=data, timeout=30)
            response.raise_for_status()
            
            response_data = response.json()
            access_token = response_data['access_token']
            logger.info("StockOne auth token acquired successfully")
            
            return access_token
            
        except RequestException as e:
            logger.error(f"Failed to get StockOne auth token: {e}")
            raise
    
    def call_api(
        self, 
        method: str, 
        endpoint: str, 
        body: Optional[Dict] = None, 
        headers: Optional[Dict] = None,
        params: Optional[Dict] = None,
        is_form: bool = False
    ) -> Dict[str, Any]:
        """
        Make an API call to StockOne
        
        Args:
            method: HTTP method (GET, POST, PUT, DELETE)
            endpoint: API endpoint (without base URL)
            body: Request body (will be sent as JSON or form data)
            headers: Additional headers
            params: Query parameters
            is_form: If True, send body as form data instead of JSON
            
        Returns:
            Dict: Response data
        """
        try:
            # Ensure we have a valid token
            self._ensure_token()
            
            # Build full URL
            full_url = f"{self.base_url}{endpoint.lstrip('/')}"
            
            # Setup headers
            request_headers = {
                'Authorization': self._access_token,
            }
            
            # Add warehouse header if present in body or headers
            if body and 'warehouse' in body:
                request_headers['warehouse'] = str(body['warehouse'])
            if headers and 'warehouse' in headers:
                request_headers['warehouse'] = str(headers['warehouse'])
            
            # Merge additional headers
            if headers:
                request_headers.update(headers)
            
            # Setup request options
            request_options = {
                'headers': request_headers,
                'timeout': 300  # 5 minutes timeout
            }
            
            # Add body
            if body:
                if is_form:
                    request_options['data'] = body
                    request_headers['Content-Type'] = 'application/x-www-form-urlencoded'
                else:
                    request_options['json'] = body
                    request_headers['Content-Type'] = 'application/json'
            
            # Add query parameters
            if params:
                request_options['params'] = params
            
            logger.info(f"StockOne API request: {method} {full_url}")
            logger.debug(f"Request options: {request_options}")
            
            # Make request
            response = requests.request(method.upper(), full_url, **request_options)
            
            # Handle different status codes
            if response.status_code == 401:
                error_data = response.json() if response.content else {}
                error_msg = error_data.get('message', 'Unauthorized')
                logger.error(f"StockOne 401 error: {error_msg}")
                raise Exception(f"StockOne authentication failed: {error_msg}")
            
            elif response.status_code == 400:
                error_data = response.json() if response.content else {}
                error_msg = error_data.get('message', 'Bad Request')
                
                # Handle error arrays
                if 'error' in error_data and isinstance(error_data['error'], list):
                    errors = []
                    for item in error_data['error']:
                        if isinstance(item, dict):
                            sku = item.get('sku_code', '')
                            msg = item.get('message', '')
                            errors.append(f"SKU {sku}: {msg}" if sku else msg)
                    error_msg = '; '.join(errors)
                
                logger.error(f"StockOne 400 error: {error_msg}")
                raise Exception(f"StockOne bad request: {error_msg}")
            
            # Raise for other HTTP errors
            response.raise_for_status()
            
            logger.info(f"StockOne API response: {response.status_code}")
            
            # Return JSON response
            return response.json() if response.content else {}
            
        except RequestException as e:
            logger.error(f"StockOne API error: {e}")
            logger.error(f"Status code: {getattr(e.response, 'status_code', 'N/A')}")
            logger.error(f"Response body: {getattr(e.response, 'text', 'N/A')}")
            raise
    
    def async_call_api(
        self,
        method: str,
        endpoint: str,
        body: Optional[Dict] = None,
        headers: Optional[Dict] = None,
        params: Optional[Dict] = None,
        is_form: bool = False
    ):
        """
        Make an asynchronous API call (fire and forget)
        
        Args:
            method: HTTP method
            endpoint: API endpoint
            body: Request body
            headers: Additional headers
            params: Query parameters
            is_form: If True, send body as form data
        """
        try:
            # Note: For true async in production, consider using asyncio + aiohttp
            # This is a simplified version with a short timeout
            self._ensure_token()
            
            full_url = f"{self.base_url}{endpoint.lstrip('/')}"
            
            request_headers = {
                'Authorization': self._access_token,
            }
            
            if body and 'warehouse' in body:
                request_headers['warehouse'] = str(body['warehouse'])
            if headers and 'warehouse' in headers:
                request_headers['warehouse'] = str(headers['warehouse'])
            
            if headers:
                request_headers.update(headers)
            
            request_options = {
                'headers': request_headers,
                'timeout': 1  # Very short timeout for async calls
            }
            
            if body:
                if is_form:
                    request_options['data'] = body
                else:
                    request_options['json'] = body
            
            if params:
                request_options['params'] = params
            
            logger.info(f"StockOne async API request: {method} {full_url}")
            
            # Fire and forget - don't wait for response
            requests.request(method.upper(), full_url, **request_options)
            
        except Exception as e:
            logger.error(f"StockOne async API error (non-blocking): {e}")
            # Don't raise - this is fire and forget


# Convenience instance
stockone_client = StockOneClient()


if __name__ == "__main__":
    # Test authentication
    client = StockOneClient()
    print(f"✅ StockOne client initialized")
    print(f"Access token: {client._access_token[:30]}...")
    
    # Test API call (example)
    try:
        # This is just a test - replace with actual warehouse code
        test_response = client.call_api(
            'GET',
            'api/v1/inventory/inventory_callback/',
            params={'zone_type': 'Sellable', 'pagenum': 1, 'limit': 10},
            headers={'warehouse': 'YOUR_WAREHOUSE_CODE'}
        )
        print(f"✅ Test API call successful")
        print(f"Response keys: {test_response.keys()}")
    except Exception as e:
        print(f"⚠️ Test API call failed (expected if warehouse code is invalid): {e}")

