# ElevenLabs Webhook Configuration Guide

## 🎯 **Quick Setup**

### **Option 1: Use Pre-configured Template (Recommended)**

1. **Copy the template**: Use `docs/elevenlabs-webhook-simple.json`
2. **Paste into ElevenLabs**: Go to your ElevenLabs dashboard → Webhooks → Import
3. **Verify settings**: Check the configuration matches below

### **Option 2: Manual Configuration**

## 📋 **Webhook Configuration**

### **Basic Settings**
```json
{
  "type": "webhook",
  "name": "StreamLLM Transcript Webhook",
  "description": "Real-time conversation analysis webhook for StreamLLM"
}
```

### **API Schema Configuration**
```json
{
  "api_schema": {
    "url": "https://streamllm-apim-7lt4g42yylppm.azure-api.net/webhooks/elevenlabs",
    "method": "POST"
  }
}
```

### **Request Body Schema**
Configure ElevenLabs to send this data structure:

```json
{
  "session_id": "{{conversation_id}}",
  "timestamp": "{{current_timestamp}}", 
  "sender": "{{speaker_type}}",
  "text": "{{transcript}}",
  "metadata": {
    "confidence": "{{confidence}}",
    "language": "en",
    "call_id": "{{call_id}}",
    "duration_seconds": "{{duration}}"
  }
}
```

### **Required Headers**
```json
{
  "request_headers": [
    {
      "name": "Content-Type",
      "value": "application/json"
    },
    {
      "name": "x-elevenlabs-signature",
      "value": "webhook-secret-d2211b59ae580c8e865adfb026df5be5"
    }
  ]
}
```

### **Timeout and Settings**
```json
{
  "response_timeout_secs": 20,
  "disable_interruptions": false,
  "force_pre_tool_speech": "auto"
}
```

## 🔧 **ElevenLabs Variable Mapping**

Map these ElevenLabs variables to our expected fields:

| Our Field | ElevenLabs Variable | Description |
|-----------|-------------------|-------------|
| `session_id` | `{{conversation_id}}` | Unique call identifier |
| `timestamp` | `{{current_timestamp}}` | Current UTC timestamp |
| `sender` | `{{speaker_type}}` | "customer" or "agent" |
| `text` | `{{transcript}}` | Speech transcript text |
| `metadata.confidence` | `{{confidence}}` | Recognition confidence |
| `metadata.call_id` | `{{call_id}}` | ElevenLabs call ID |
| `metadata.duration_seconds` | `{{duration}}` | Segment duration |

## 🧪 **Testing Your Configuration**

### **1. Verify Webhook Endpoint**
```bash
curl -X POST https://streamllm-apim-7lt4g42yylppm.azure-api.net/webhooks/elevenlabs \
  -H "Content-Type: application/json" \
  -H "x-elevenlabs-signature: test-signature" \
  -d '{
    "session_id": "test-123",
    "timestamp": "2025-08-25T12:00:00Z",
    "sender": "customer", 
    "text": "Test message",
    "metadata": {"confidence": 0.95}
  }'
```

**Expected Response**: `401 Unauthorized - {"detail":"Missing signature"}`  
✅ This confirms the endpoint is working (401 is expected due to signature validation)

### **2. Test from ElevenLabs Dashboard**
1. **Go to**: ElevenLabs Dashboard → Webhooks
2. **Find your webhook**: "StreamLLM Transcript Webhook"
3. **Click "Test"**: Send a test payload
4. **Check response**: Should receive 200 OK or 401 (signature issue)

### **3. Test During Live Call**
1. **Start a call** through ElevenLabs
2. **Monitor our endpoint**: Check logs for incoming webhooks
3. **Verify data**: Ensure transcript data is being received

## 🔒 **Security Configuration**

### **Webhook Signature (HMAC-SHA256)**
- **Secret**: `webhook-secret-d2211b59ae580c8e865adfb026df5be5`
- **Header**: `x-elevenlabs-signature`
- **Algorithm**: HMAC-SHA256 of raw request body

### **ElevenLabs Signature Setup**
If ElevenLabs supports automatic signature generation:
```json
{
  "name": "x-elevenlabs-signature",
  "value": "{{hmac_sha256(request_body, 'webhook-secret-d2211b59ae580c8e865adfb026df5be5')}}"
}
```

If manual configuration is needed:
```json
{
  "name": "x-elevenlabs-signature", 
  "value": "webhook-secret-d2211b59ae580c8e865adfb026df5be5"
}
```

## 📊 **Expected Data Flow**

### **1. Call Initiation**
```
ElevenLabs → Conversation Started → conversation_id generated
```

### **2. Real-time Transcripts**
```
Customer speaks → ElevenLabs transcribes → Webhook sent to StreamLLM
Agent responds → ElevenLabs transcribes → Webhook sent to StreamLLM  
```

### **3. Data Processing**
```
StreamLLM receives webhook → Validates signature → Processes transcript → 
Real-time analysis → Strategic insights → UI updates
```

## 🚨 **Troubleshooting**

### **Common Issues**

**1. 401 Unauthorized Response**
- ✅ **Expected**: If signature validation is working
- ❌ **Problem**: If webhook secret is wrong

**2. 400 Bad Request**
- **Cause**: Invalid JSON or missing required fields
- **Fix**: Check request body schema matches our requirements

**3. 404 Not Found**
- **Cause**: Wrong webhook URL
- **Fix**: Ensure URL is exactly: `https://streamllm-apim-7lt4g42yylppm.azure-api.net/webhooks/elevenlabs`

**4. Timeout Errors**
- **Cause**: Response timeout too low
- **Fix**: Set `response_timeout_secs` to 20 or higher

### **Debug Steps**
1. **Check webhook URL**: Copy exactly from this document
2. **Verify headers**: Content-Type and signature header
3. **Test manually**: Use curl command above
4. **Check ElevenLabs logs**: Look for webhook responses
5. **Monitor our logs**: Check for incoming requests

## 📝 **Configuration Files**

Use these pre-configured templates:

- **Full Schema**: `docs/elevenlabs-webhook-template.json`
- **Simple Config**: `docs/elevenlabs-webhook-simple.json`

## 🎯 **Success Criteria**

Your webhook is working correctly when:

1. ✅ **ElevenLabs shows 200 OK** responses in webhook logs
2. ✅ **StreamLLM receives transcripts** in real-time
3. ✅ **UI updates** show live conversation
4. ✅ **AI analysis** generates strategic insights
5. ✅ **Both customer and agent** speech is captured

## 📞 **Support**

If you encounter issues:
1. **Check this guide** for troubleshooting steps
2. **Test webhook manually** using curl commands
3. **Verify configuration** matches the templates
4. **Check ElevenLabs documentation** for their webhook format

---

**🎉 Once configured, you'll have real-time conversation intelligence powered by AI!**
