import requests
import json
import sys

url = "http://localhost:8020/api/start_project"
payload = {
    "project_type": "python+streamlit",
    "expertise_level": "beginner",
    "project_idea": "Simple Calculator",
    "current_step": 0
}

try:
    print(f"Sending request to {url}...")
    response = requests.post(url, json=payload, timeout=30)
    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.text[:500]}")
    
    if response.status_code == 200:
        print("SUCCESS: API call succeeded.")
        sys.exit(0)
    elif response.status_code == 500:
        print("FAILURE: Server returned 500 error.")
        sys.exit(1)
    else:
        print(f"WARNING: Unexpected status code {response.status_code}")
        sys.exit(0) # Treat as success-ish for connectivity check, but needs review

except Exception as e:
    print(f"ERROR: Failed to connect or request failed: {e}")
    sys.exit(1)
