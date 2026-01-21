import os
import google.generativeai as genai
import traceback

api_key = os.getenv("GOOGLE_API_KEY")
genai.configure(api_key=api_key)

print("Testing gemini-2.0-flash generation...")
try:
    model = genai.GenerativeModel("gemini-2.0-flash")
    print("Model instantiated.")
    
    print("Attempting generation with JSON mime type...")
    response = model.generate_content(
        "Return a JSON object with key 'hello' and value 'world'",
        generation_config={
            "response_mime_type": "application/json",
            "temperature": 0.2
        }
    )
    print(f"Success! Response: {response.text}")
except Exception as e:
    print(f"Error during JSON generation: {e}")
    # traceback.print_exc()

    print("Attempting generation WITHOUT JSON mime type...")
    try:
        response = model.generate_content(
            "Return a JSON object with key 'hello' and value 'world'",
            generation_config={
                "temperature": 0.2
            }
        )
        print(f"Success without mime type! Response: {response.text}")
    except Exception as e2:
        print(f"Error without mime type: {e2}")
