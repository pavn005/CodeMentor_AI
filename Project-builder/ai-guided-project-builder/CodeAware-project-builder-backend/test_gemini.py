import os
import google.generativeai as genai

api_key = os.getenv("GOOGLE_API_KEY")
genai.configure(api_key=api_key)

print("Listing models...")
try:
    model = genai.GenerativeModel("gemini-2.0-flash")
    # The original code was listing models.
    # If the intent is to just instantiate "gemini-pro",
    # the following lines from the original loop are not applicable
    # and 'm' would be undefined.
    # if 'generateContent' in m.supported_generation_methods:
    #     print(f"- {m.name}")
    print(f"Successfully instantiated model: {model.model_name}")
except Exception as e:
    print(f"Error instantiating model: {e}")
