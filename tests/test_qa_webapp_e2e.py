"""
End-to-End Tests for QA WebApp
Protects working functionality: outcall initiation, APIM routing, backend connectivity
"""

import pytest
import requests
import time
from typing import Dict, Any


@pytest.mark.e2e
class TestQAWebAppE2E:
    """End-to-end tests for QA WebApp functionality"""
    
    # Base URLs - these should match our working configuration
    APIM_BASE_URL = "https://streamllm-apim.azure-api.net"
    QA_WEBAPP_URL = f"{APIM_BASE_URL}/qa"
    
    @pytest.fixture(scope="class")
    def session(self):
        """Create a session for all tests"""
        session = requests.Session()
        session.headers.update({
            'User-Agent': 'QA-WebApp-Test/1.0'
        })
        return session
    
    def test_qa_webapp_accessible(self, session):
        """Test that QA webapp is accessible through APIM"""
        response = session.get(self.QA_WEBAPP_URL)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        assert "doctype html" in response.text.lower(), "Should return HTML content"
        assert "ElevenLabs Live Call Testing" in response.text, "Should show the main interface"
    
    def test_backend_connectivity(self, session):
        """Test that backend is accessible and responding"""
        # Get current LoadBalancer IP from Kubernetes (if accessible)
        # For now, test through APIM
        response = session.get(f"{self.QA_WEBAPP_URL}/")
        assert response.status_code == 200, "Backend should be accessible through APIM"
    
    def test_outcall_api_endpoint(self, session):
        """Test that outcall API endpoint is working"""
        test_payload = {
            "phoneNumber": "+447470367649",  # Test number
            "agentId": "test-agent"
        }
        
        response = session.post(
            f"{self.QA_WEBAPP_URL}/api/calls/outbound",
            json=test_payload,
            headers={'Content-Type': 'application/json'}
        )
        
        assert response.status_code == 201, f"Expected 201, got {response.status_code}"
        
        data = response.json()
        assert "callId" in data, "Response should contain callId"
        assert "status" in data, "Response should contain status"
        assert data["status"] == "INITIATED", "Call should be initiated"
        
        return data["callId"]  # Return for status testing
    
    def test_call_status_endpoint(self, session):
        """Test that call status endpoint is working"""
        # First create a call
        call_id = self.test_outcall_api_endpoint(session)
        
        # Then check its status
        response = session.get(f"{self.QA_WEBAPP_URL}/api/calls/{call_id}/status")
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        
        data = response.json()
        assert "callId" in data, "Status response should contain callId"
        assert "status" in data, "Status response should contain status"
    
    def test_webhook_endpoint_accessible(self, session):
        """Test that webhook endpoint is accessible"""
        response = session.post(
            f"{self.APIM_BASE_URL}/webhooks/elevenlabs",
            json={"test": "data"},
            headers={'Content-Type': 'application/json'}
        )
        
        # Should reject invalid requests (missing signature)
        assert response.status_code in [400, 401, 403], f"Expected 4xx error, got {response.status_code}"
        assert "signature" in response.text.lower() or "unauthorized" in response.text.lower(), "Should reject invalid requests"
    
    def test_frontend_javascript_integrity(self, session):
        """Test that frontend JavaScript is properly configured"""
        response = session.get(self.QA_WEBAPP_URL)
        html_content = response.text
        
        # Check that frontend is using HTTPS APIM endpoints (not hardcoded IPs)
        assert "https://streamllm-apim.azure-api.net" in html_content, "Frontend should use HTTPS APIM endpoints"
        assert "http://74.162" not in html_content, "Frontend should not use hardcoded IPs"
        assert "http://20.233" not in html_content, "Frontend should not use old hardcoded IPs"
    
    def test_apim_routing_stability(self, session):
        """Test that APIM routing remains stable across multiple requests"""
        # Make multiple requests to ensure routing is stable
        for i in range(3):
            response = session.get(self.QA_WEBAPP_URL)
            assert response.status_code == 200, f"Request {i+1} failed with status {response.status_code}"
            time.sleep(1)  # Small delay between requests
    
    def test_error_handling(self, session):
        """Test that error handling works properly"""
        # Test invalid phone number
        invalid_payload = {
            "phoneNumber": "invalid-phone",
            "agentId": "test-agent"
        }
        
        response = session.post(
            f"{self.QA_WEBAPP_URL}/api/calls/outbound",
            json=invalid_payload,
            headers={'Content-Type': 'application/json'}
        )
        
        # Should reject invalid phone numbers
        assert response.status_code == 422, f"Expected 422 for invalid phone, got {response.status_code}"
    
    def test_websocket_connection_info(self, session):
        """Test that WebSocket connection information is present"""
        response = session.get(self.QA_WEBAPP_URL)
        html_content = response.text
        
        # Check that WebSocket initialization is present
        assert "WebSocket initializing" in html_content, "WebSocket initialization should be present"
        assert "initWebSocket" in html_content, "WebSocket initialization function should be present"


@pytest.mark.e2e
class TestInfrastructureHealth:
    """Tests for infrastructure health and stability"""
    
    def test_apim_service_health(self):
        """Test that APIM service is healthy"""
        # This would require Azure CLI access
        # For now, test through public endpoints
        response = requests.get("https://streamllm-apim.azure-api.net/qa/")
        assert response.status_code == 200, "APIM service should be healthy"
    
    def test_kubernetes_deployment_health(self):
        """Test that Kubernetes deployment is healthy"""
        # This would require kubectl access
        # For now, test through public endpoints
        response = requests.get("https://streamllm-apim.azure-api.net/qa/")
        assert response.status_code == 200, "Kubernetes deployment should be healthy"


if __name__ == "__main__":
    # Run tests if executed directly
    pytest.main([__file__, "-v"])
