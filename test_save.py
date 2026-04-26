import json
import urllib.request

url = "http://127.0.0.1:8766/api/ai-assistant/config"
data = json.dumps({
    "providers": {
        "custom": {
            "api_key": "sk-TEST-KEY-12345"
        }
    }
}).encode('utf-8')

req = urllib.request.Request(url, data=data, method="POST")
req.add_header("Content-Type", "application/json")
req.add_header("Cookie", "session=local_admin")

try:
    with urllib.request.urlopen(req) as resp:
        print("Response:", resp.read().decode('utf-8'))
except Exception as e:
    print("Error:", e)
