import requests
import wikipedia
from typing import List

# Very small RAG helper: fetch short context from Wikipedia pages for a topic.
# For production, replace with embeddings + FAISS/Chroma + more careful prompts.

class SimpleRAG:
    def __init__(self):
        pass

    def get_contexts(self, topic: str, top_k: int=3) -> List[str]:
        try:
            # wikipedia.summary may raise exceptions for ambiguous topics
            s = wikipedia.search(topic, results=top_k)
            contexts = []
            for title in s[:top_k]:
                try:
                    summary = wikipedia.summary(title, sentences=2)
                    contexts.append(summary)
                except Exception:
                    continue
            return contexts
        except Exception:
            return []
