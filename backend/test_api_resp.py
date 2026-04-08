import os
import asyncio
from google import genai
from dotenv import load_dotenv

async def check_api():
    load_dotenv('/Users/sandilya/Projects/PromptChess/backend/.env')
    api_key = os.environ.get("GEMINI_API_KEY")
    
    if not api_key:
        print("Error: GEMINI_API_KEY not found in .env")
        return

    client = genai.Client(api_key=api_key)
    
    print("--- Available Models ---")
    try:
        for m in client.models.list():
            print(f" - {m.name}")
    except Exception as e:
        print(f"Error listing models: {e}")

    for test_model in ["gemini-pro-latest", "gemini-flash-latest", "gemini-2.0-flash"]:
        print(f"\nTesting Gemini API with model: {test_model}...")
        
        try:
            response = client.models.generate_content(
                model=test_model,
                contents="Hello, just testing if you are responding for my chess app."
            )
            print(f"\n--- Success with {test_model}! ---")
            print("Response received:")
            print(response.text)
            break # Stop if we find a working model
        except Exception as e:
            print(f"\n--- API Test Failed for {test_model} ---")
            print(f"Error details: {e}")

if __name__ == "__main__":
    asyncio.run(check_api())
