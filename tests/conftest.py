import os
# Must be set before any module that initialises LLM clients is imported
os.environ.setdefault("GOOGLE_API_KEY", "test-fake-key-not-real")
