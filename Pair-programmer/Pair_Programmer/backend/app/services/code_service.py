import os

import google.generativeai as genai
from dotenv import load_dotenv
import logging
import json
from typing import Dict, Any, List
import re
import asyncio
import time

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

# Initialize client as None
is_initialized = False

def initialize_gemini():
    global is_initialized
    try:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            # Fallback for transition
            api_key = os.getenv("OPENAI_API_KEY")
            
        if not api_key:
            raise ValueError("GEMINI_API_KEY environment variable is not set")
        
        genai.configure(api_key=api_key)
        is_initialized = True
        logger.info("Gemini API initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize Gemini API: {str(e)}")
        raise

# Initialize Gemini on module import
try:
    initialize_gemini()
except Exception as e:
    logger.error(f"Failed to initialize Gemini API during startup: {str(e)}")

async def generate_code(task_description: str, language: str, use_boilerplate: bool = False) -> Dict[str, Any]:
    """
    Generate code for the task, either complete implementation or boilerplate.
    """
    if not is_initialized:
        try:
            initialize_gemini()
        except Exception as e:
            raise Exception("Failed to initialize Gemini API. Please check your API key.")

    try:
        prompt = f"""Generate {language} code for the following task:
        Task: {task_description}
        
        Requirements:
        1. Generate {'boilerplate code with TODO comments' if use_boilerplate else 'complete, working implementation'}
        2. Include necessary imports and dependencies
        3. Add clear comments explaining the code
        4. Follow best practices for {language}
        5. Return the code in the following JSON format:
        {{
            "code": "The complete code as a string",
            "dependencies": ["list", "of", "required", "packages"],
            "setup_instructions": "Instructions for setting up and running the code"
        }}
        
        Important: 
        - Return ONLY the JSON object, no other text, markdown formatting, or backticks
        - The 'code' field must be a string containing the complete code
        - Make sure the JSON is properly formatted and valid
        - For Python, include all necessary imports
        - For JavaScript, include any required npm packages
        - For other languages, include their respective package managers
        - If generating boilerplate code:
          * Add TODO comments for each major step
          * Include basic structure and imports
          * Add comments explaining what needs to be implemented
          * Make sure the code is runnable even if incomplete"""

        # Implement retry logic with exponential backoff and error parsing
        max_retries = 2
        base_delay = 2
        
        for attempt in range(max_retries):
            try:
                model = genai.GenerativeModel('gemini-2.0-flash-exp')
                response = await model.generate_content_async(
                    prompt,
                    generation_config={"response_mime_type": "application/json"}
                )
                break
            except Exception as e:
                error_str = str(e)
                if "429" in error_str or "ResourceExhausted" in error_str:
                    if attempt < max_retries - 1:
                        wait_time = base_delay * (2 ** attempt)
                        
                        # Try to parse "retry in X seconds"
                        retry_match = re.search(r'retry in\s+(\d+\.?\d*)s', error_str)
                        if retry_match:
                            try:
                                suggested_delay = float(retry_match.group(1))
                                wait_time = max(wait_time, suggested_delay + 1)
                            except ValueError:
                                pass
                                
                        logger.warning(f"Rate limit hit. Retrying in {wait_time:.2f} seconds... (Attempt {attempt + 1}/{max_retries})")
                        await asyncio.sleep(wait_time)
                        continue
                logger.error(f"Gemini API error: {str(e)}")
                raise e
        
        if not response or not response.text:
            raise ValueError("No response from AI model")
        
        # Clean the response text to ensure it's valid JSON
        response_text = response.text.strip().replace('```json', '').replace('```', '').strip()
        
        # Parse the JSON response
        try:
            content = json.loads(response_text)
            if not isinstance(content, dict):
                raise ValueError("Response is not a dictionary")
            if "code" not in content:
                # Fallback for some models wrapping it differently
                if "scaffolding" in content:
                    content["code"] = content["scaffolding"]
                else:
                    raise ValueError("Response missing 'code' field")

            if "dependencies" not in content:
                content["dependencies"] = []
            if "setup_instructions" not in content:
                content["setup_instructions"] = "No specific setup instructions provided."
            
            # Ensure types
            content["code"] = str(content["code"])
            content["dependencies"] = list(content["dependencies"]) if isinstance(content["dependencies"], list) else []
            content["setup_instructions"] = str(content["setup_instructions"])
            
            # Add hints for boilerplate code
            if use_boilerplate:
                content["hints"] = [
                    "Complete the TODO comments in the code",
                    "Add necessary error handling",
                    "Test your implementation with different inputs",
                    "Make sure to handle edge cases",
                    "Add proper documentation for your functions"
                ]
            
            return content
        except json.JSONDecodeError as e:
            logger.error(f"Error parsing code JSON: {str(e)}")
            logger.error(f"Raw response: {response_text}")
            raise ValueError("Failed to parse code: Invalid JSON format")
        except ValueError as e:
            logger.error(f"Error validating code format: {str(e)}")
            raise ValueError(f"Failed to parse code: {str(e)}")
    
    except Exception as e:
        logger.error(f"Error generating code: {str(e)}")
        raise Exception(f"Failed to generate code: {str(e)}")

async def analyze_code(code: str, task_description: str, language: str, has_errors: bool = False) -> str:
    """
    Analyze the user's code and provide feedback.
    """
    if not is_initialized:
        try:
            initialize_gemini()
        except Exception as e:
            raise Exception("Failed to initialize Gemini API. Please check your API key.")

    try:
        # Use different prompts based on whether the code has errors
        if has_errors:
            prompt = f"""Analyze the following {language} code for the task:
            
            Task: {task_description}
            
            Code:
            ```{language}
            {code}
            ```
            
            Important instructions:
            1. The code has errors or isn't working correctly
            2. DO NOT directly solve the problem - your goal is to coach, not solve
            3. DO NOT provide code snippets or direct solutions
            4. DO NOT tell the user exactly what's wrong (no line numbers or exact error messages)
            5. DO provide abstract hints that guide them to discover the issue themselves
            6. Focus on conceptual understanding, not specific syntax fixes
            7. Give 2-3 graduated hints that become progressively more specific
            8. Use a supportive, encouraging tone
            9. Keep your response CONCISE - use short paragraphs and bullet points
            10. DO NOT reveal the complete solution or approach
            
            Format your response as a clear, concise list of hints that progressively guide the user.
            """
        else:
            prompt = f"""Analyze the following {language} code for the task:
            
            Task: {task_description}
            
            Code:
            ```{language}
            {code}
            ```
            
            Important instructions:
            1. First, determine if the code is correct and complete for the given task
            2. If code is CORRECT:
               a. Start with a brief success message
               b. Analyze the time and space complexity
               c. Suggest 1-2 alternative approaches that might be more efficient or elegant
            3. If code seems INCOMPLETE or INCORRECT:
               a. DO NOT provide direct corrections or solutions
               b. Provide 2-3 abstract hints that guide the user to discover issues themselves
               c. Be supportive and encouraging
            4. Keep your response CONCISE - use short paragraphs and bullet points
            5. DO NOT provide complete code rewrites or direct solutions in any case
            6. DO NOT include any code snippets or specific syntax fixes
            7. Use plain text only - no special formatting, markdown, or characters that might cause rendering issues
            
            Format your response as clear, concise sections with bullet points where appropriate.
            """

        # Implement retry logic with exponential backoff and error parsing
        max_retries = 2
        base_delay = 2
        
        for attempt in range(max_retries):
            try:
                model = genai.GenerativeModel('gemini-2.0-flash-exp')
                response = await model.generate_content_async(prompt)
                break
            except Exception as e:
                error_str = str(e)
                if "429" in error_str or "ResourceExhausted" in error_str:
                    if attempt < max_retries - 1:
                        wait_time = base_delay * (2 ** attempt)
                        
                        # Try to parse "retry in X seconds"
                        retry_match = re.search(r'retry in\s+(\d+\.?\d*)s', error_str)
                        if retry_match:
                            try:
                                suggested_delay = float(retry_match.group(1))
                                wait_time = max(wait_time, suggested_delay + 1)
                            except ValueError:
                                pass
                                
                        logger.warning(f"Rate limit hit. Retrying in {wait_time:.2f} seconds... (Attempt {attempt + 1}/{max_retries})")
                        await asyncio.sleep(wait_time)
                        continue
                logger.error(f"Gemini API error: {str(e)}")
                raise e
        
        if not response or not response.text:
            raise ValueError("No response from AI model")
        
        # Clean the response to avoid potential React rendering issues
        clean_response = response.text.strip()
        
        # Additional safety measures to prevent rendering issues
        clean_response = clean_response.replace("<", "&lt;").replace(">", "&gt;")
        
        return clean_response
    
    except Exception as e:
        logger.error(f"Error analyzing code: {str(e)}")
        return f"Unable to analyze code: {str(e)}"