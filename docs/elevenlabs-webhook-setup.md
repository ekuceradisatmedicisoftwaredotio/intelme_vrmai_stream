# ElevenLabs Webhook Setup Guide

## Overview
This document provides step-by-step instructions for configuring ElevenLabs to send real-time conversation data to our system via webhooks.

## Webhook Configuration

### Basic Information
- **Webhook URL**: `https://streamllm-apim-7lt4g42yylppm.azure-api.net/webhooks/elevenlabs`
- **Webhook Secret**: `webhook-secret-d2211b59ae580c8e865adfb026df5be5`
- **Method**: POST
- **Content-Type**: application/json
- **Signature Header**: x-elevenlabs-signature

### Required Properties

#### 1. session_id
- **Type**: string (required)
- **Description**: Unique identifier for the conversation/call session
- **Instructions**: Use the `conversation_id` returned when initiating an outbound call
- **Example**: `"conv_3801k3g1zxc3e1s9qbyzty3qecgx"`
- **Source**: This comes from the response when you call `client_instance.twilio.outbound_call()`

#### 2. timestamp
- **Type**: string (required)
- **Description**: ISO 8601 timestamp when the transcript was generated
- **Instructions**: Use current UTC time in ISO 8601 format
- **Format**: `YYYY-MM-DDTHH:MM:SSZ` (UTC timezone)
- **Example**: `"2025-08-25T07:50:00Z"`

#### 3. sender
- **Type**: string (required)
- **Description**: Who is speaking in the transcript
- **Values**: 
  - `"customer"` - The person being called
  - `"agent"` - Your AI agent
  - `"system"` - System messages
- **Instructions**: 
  - Use `"customer"` when the person being called speaks
  - Use `"agent"` when your AI agent responds
  - Use `"system"` for any system-generated messages

#### 4. text
- **Type**: string (required)
- **Description**: The actual transcript text of what was said
- **Instructions**: Send the complete transcript of the spoken words
- **Format**: Plain text, no HTML or special formatting
- **Example**: `"Hello, this is John calling from ABC Company"`

### Optional Properties

#### 5. metadata
- **Type**: object (optional)
- **Description**: Additional information about the transcript
- **Instructions**: Include any relevant context about the conversation
- **Structure**: JSON object with key-value pairs
- **Recommended Fields**:
  ```json
  {
    "confidence": 0.95,
    "language": "en",
    "call_id": "CA47897243a621fa32eb324bf8d75f7eaa",
    "duration_seconds": 15,
    "emotion": "neutral",
    "interruption": false,
    "volume_level": 0.8,
    "background_noise": "low"
  }
  ```

## Webhook Signature

### Security
All webhook requests must be signed using HMAC-SHA256 to ensure authenticity.

### Implementation
1. **Algorithm**: HMAC-SHA256
2. **Secret**: `webhook-secret-d2211b59ae580c8e865adfb026df5be5`
3. **Header Name**: `x-elevenlabs-signature`
4. **Process**: 
   - Take the raw request body
   - Sign it using HMAC-SHA256 with the secret
   - Send the hex digest in the signature header

### Example (Python)
```python
import hmac
import hashlib

def sign_webhook(body, secret):
    return hmac.new(
        secret.encode('utf-8'), 
        body, 
        hashlib.sha256
    ).hexdigest()

# Usage
body = '{"session_id":"test","text":"hello"}'
signature = sign_webhook(body, "webhook-secret-d2211b59ae580c8e865adfb026df5be5")
headers = {"x-elevenlabs-signature": signature}
```

## Sample Payloads

### Customer Speaking
```json
{
  "session_id": "conv_3801k3g1zxc3e1s9qbyzty3qecgx",
  "timestamp": "2025-08-25T07:50:00Z",
  "sender": "customer",
  "text": "Hello, this is John. I received your call about the project.",
  "metadata": {
    "confidence": 0.98,
    "language": "en",
    "call_id": "CA47897243a621fa32eb324bf8d75f7eaa",
    "duration_seconds": 8
  }
}
```

### Agent Responding
```json
{
  "session_id": "conv_3801k3g1zxc3e1s9qbyzty3qecgx",
  "timestamp": "2025-08-25T07:50:05Z",
  "sender": "agent",
  "text": "Hi John, thank you for answering. I'm calling to discuss the project timeline.",
  "metadata": {
    "confidence": 1.0,
    "language": "en",
    "call_id": "CA47897243a621fa32eb324bf8d75f7eaa",
    "duration_seconds": 12
  }
}
```

## Integration Flow

### 1. Initiate Outbound Call
```python
# This returns a conversation_id
outbound_call = client_instance.twilio.outbound_call(
    agent_id=agent.agent_id,
    agent_phone_number_id=phone_number_info.phone_number_id,
    to_number="+1234567890"
)

conversation_id = outbound_call.conversation_id
# Use this conversation_id in all webhook calls
```

### 2. Send Webhooks During Conversation
- Send a webhook for each transcript segment
- Use the same `session_id` (conversation_id) throughout the call
- Update `timestamp` for each new transcript
- Toggle `sender` between "customer" and "agent"
- Include relevant `metadata` for each segment

### 3. End of Conversation
- Send final webhook with any closing metadata
- Optionally include call summary information

## Error Handling

### Response Codes
- **200**: Success - webhook processed successfully
- **400**: Bad Request - invalid JSON or missing required fields
- **401**: Unauthorized - missing or invalid signature
- **500**: Internal Server Error - server processing error

### Retry Logic
- If webhook fails (4xx/5xx response), ElevenLabs should retry
- Recommended retry strategy: exponential backoff
- Maximum retries: 3-5 attempts

### Logging
- Log all webhook responses for debugging
- Monitor success/failure rates
- Alert on repeated failures

## Testing

### Test Webhook
```bash
curl -X POST https://streamllm-apim-7lt4g42yylppm.azure-api.net/webhooks/elevenlabs \
  -H "Content-Type: application/json" \
  -H "x-elevenlabs-signature: [calculated_signature]" \
  -d '{
    "session_id": "test-123",
    "timestamp": "2025-08-25T07:50:00Z",
    "sender": "customer",
    "text": "Test transcript",
    "metadata": {"confidence": 0.95}
  }'
```

### Expected Response
```json
{
  "ok": true,
  "window_closed": false,
  "result": null
}
```

## Support

If you encounter any issues with webhook configuration:
1. Check the webhook URL is accessible
2. Verify the signature is calculated correctly
3. Ensure all required fields are present
4. Check the response status and error messages
5. Contact our team with specific error details

## Security Notes

- Keep the webhook secret secure
- Never expose the secret in client-side code
- Using HTTPS in production (secure webhook endpoint)
- Rotate the secret periodically
- Monitor for unauthorized webhook attempts
