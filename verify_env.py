import os
import sys
from dotenv import load_dotenv, find_dotenv

print(f"Python Executable: {sys.executable}")
print(f"Current Working Directory: {os.getcwd()}")

dotenv_path = find_dotenv()
if not dotenv_path:
    print("WARNING: .env file NOT found!")
else:
    print(f".env file found at: {dotenv_path}")
    loaded = load_dotenv(dotenv_path)
    print(f"load_dotenv() returned: {loaded}")

api_key = os.getenv("OPENAI_API_KEY")
if api_key:
    print(f"SUCCESS: API Key loaded (starts with {api_key[:10]}...)")
else:
    print("ERROR: OPENAI_API_KEY env var is Missing or Empty")
