import hmac
import hashlib
from typing import Optional
from flask import request

class SignatureVerifier:
    """Verifies GitHub webhook signatures using HMAC-SHA256."""
    
    @staticmethod
    def verify_signature(payload: bytes, signature_header: str, secret: str) -> bool:
        """
        Verify the GitHub webhook signature.
        
        Args:
            payload: Raw request body as bytes
            signature_header: X-Hub-Signature-256 header value
            secret: GitHub webhook secret
            
        Returns:
            bool: True if signature is valid, False otherwise
        """
        if not secret:
            return False
        
        if not signature_header or not signature_header.startswith('sha256='):
            return False
        
        # Extract the signature from the header
        expected_signature = signature_header[7:]  # Remove 'sha256=' prefix
        
        # Calculate the expected signature
        calculated_signature = hmac.new(
            secret.encode('utf-8'),
            payload,
            hashlib.sha256
        ).hexdigest()
        
        # Use secure string comparison to prevent timing attacks
        return hmac.compare_digest(calculated_signature, expected_signature)
    
    @staticmethod
    def get_signature_from_request() -> Optional[str]:
        """
        Extract the signature from the current Flask request.
        
        Returns:
            str: Signature header value or None if not present
        """
        return request.headers.get('X-Hub-Signature-256')
    
    @staticmethod
    def verify_request(request_data: bytes, secret: str) -> bool:
        """
        Verify the current Flask request's signature.
        
        Args:
            request_data: Raw request body as bytes
            secret: GitHub webhook secret
            
        Returns:
            bool: True if signature is valid, False otherwise
        """
        signature_header = SignatureVerifier.get_signature_from_request()
        return SignatureVerifier.verify_signature(request_data, signature_header, secret)
