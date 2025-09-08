import os
import json
import re
import unicodedata
from typing import List, Dict, Optional

OPENAI_KEY = os.environ.get("OPENAI_API_KEY")
HUGGINGFACE_TOKEN = os.environ.get("HUGGINGFACE_API_TOKEN")
USE_OPENAI = bool(OPENAI_KEY)

if USE_OPENAI:
    try:
        import openai
        openai.api_key = OPENAI_KEY
    except Exception:
        USE_OPENAI = False


class LLMClient:
    def __init__(self):
        # mode: "openai" | "hf" | "mock"
        self.mode = "mock"
        if USE_OPENAI:
            self.mode = "openai"
        elif HUGGINGFACE_TOKEN:
            self.mode = "hf"

    # -------------------- Helpers --------------------
    def _clean_response(self, text: str) -> str:
        """
        Normalize LLM output:
        - convert escaped newlines to real newlines
        - remove stray backslashes and control chars
        - collapse multiple blank lines
        - strip leading/trailing whitespace
        - ensure headings are on their own lines
        """
        if text is None:
            return ""

        # if the model sometimes returns JSON wrapped in text, try to strip leading/trailing garbage:
        # but we mostly treat everything as plaintext markdown-style.

        # Convert common escaped sequences to their actual char
        text = text.replace("\\n", "\n").replace("\\t", "    ").replace("\\r", "\r")
        # Remove stray escape-backslashes left in the string
        text = text.replace("\\", "")

        # Remove zero-width characters
        text = re.sub(r'[\u200B-\u200D\uFEFF]', '', text)

        # Normalize unicode to NFKC (keeps readability) and ensure no weird whitespace
        text = unicodedata.normalize("NFKC", text)

        # Convert CRLF to LF
        text = text.replace("\r\n", "\n").replace("\r", "\n")

        # Remove repeated blank lines — keep at most one blank line
        text = re.sub(r'\n\s*\n+', '\n\n', text)

        # Trim whitespace
        text = text.strip()

        return text

    def _chat_completion(self, messages: List[Dict], max_tokens: int = 512) -> str:
        """
        Wrapper over OpenAI ChatCompletion. Falls back to mock when not available.
        """
        if self.mode == "openai":
            try:
                resp = openai.ChatCompletion.create(
                    model="gpt-4o-mini",
                    messages=messages,
                    max_tokens=max_tokens,
                    temperature=0.2,
                )
                content = resp["choices"][0]["message"]["content"]
                return self._clean_response(content)
            except Exception as e:
                # fallback to mock if OpenAI call fails
                print("OpenAI call failed:", e)
                return self._mock_response(messages)
        # HF or mock: return mock variant
        return self._mock_response(messages)

    def _embed_text(self, texts: List[str]) -> List[List[float]]:
        if self.mode == "openai":
            resp = openai.Embedding.create(input=texts, model="text-embedding-3-small")
            return [d["embedding"] for d in resp["data"]]
        # Deterministic mock embeddings (small)
        import hashlib
        embs = []
        for t in texts:
            h = hashlib.sha256(t.encode()).digest()
            # create small float vector deterministically
            vec = [((b % 100) / 100.0) for b in h[:64]]
            embs.append(vec)
        return embs

    # -------------------- Public generation APIs --------------------
    def generate_preclass(self, topic: str, contexts: Optional[List[str]] = None) -> str:
        """
        Produce a pre-class document (Markdown-like). Sections:
        - Prerequisites
        - Foundational concepts
        - Learning goals
        - Key terminologies
        - Suggested pre-readings
        """
        if self.mode != "mock":
            system = (
                "You are an experienced college instructor and curriculum writer. "
                "Produce a structured pre-class document for a single topic. "
                "OUTPUT FORMAT: Plain Markdown text with clear headings and bullet lists. "
                "REQUIRED sections (in this order): "
                "Prerequisites, Foundational concepts, Learning goals, Key terminologies, Suggested pre-readings. "
                "Be concise and actionable. Use 2-6 bullets per list. Avoid extraneous commentary."
            )
            user = (
                f"Topic: {topic}\n\n"
                f"Context passages (if any):\n{('\\n---\\n'.join(contexts) if contexts else 'None')}\n\n"
                "Produce the pre-class content now."
            )
            prompt = [{"role": "system", "content": system}, {"role": "user", "content": user}]
            raw = self._chat_completion(prompt, max_tokens=600)
            return self._clean_response(raw)

        # mock fallback (well-structured)
        return self._mock_preclass(topic)

    def generate_postclass(self, topic: str, length: str = "Medium", contexts: Optional[List[str]] = None) -> str:
        """
        Produce a post-class document with explicit structure.
        Required sections (in this order):
        1) Summary (1 short paragraph)
        2) Key takeaways (3-8 bullets)
        3) Real-world examples (3 bullets)
        4) Revision notes (concise bullets)
        5) Practice problems (3 problems). After each problem include 'Answer:' with a short solution.
        6) Optional: Mind-map outline (text bullets showing nodes)
        7) Further reading (3 references or links if available)
        LENGTH control: "Short" (<=150-200 words total), "Medium" (~300-500 words), "Detailed" (600-900 words).
        Output MUST be plain Markdown text, with headings starting with '## ' or simple lines like 'Summary:'.
        """
        length = length.capitalize() if length else "Medium"
        if self.mode != "mock":
            system = (
                "You are an expert summarizer and college instructor. "
                "Generate a post-class revision document in plain Markdown. "
                "It must include the following sections in this order: "
                "Summary, Key takeaways, Real-world examples, Revision notes, Practice problems (with short Answers), Mind-map (optional), Further reading. "
                "Each section must be clearly labeled with a heading (e.g., '## Summary'). "
                "Respect the requested length: Short, Medium, or Detailed. "
                "Be pedagogical: include 2-4 short practice problems with answers (1-3 sentence solution each). "
                "Do not include code fences unless the topic is programming and the question explicitly needs it."
            )
            user = (
                f"Topic: {topic}\n"
                f"Length: {length}\n\n"
                f"Context passages (if any):\n{('\\n---\\n'.join(contexts) if contexts else 'None')}\n\n"
                "Produce the post-class document now in Markdown."
            )
            prompt = [{"role": "system", "content": system}, {"role": "user", "content": user}]
            raw = self._chat_completion(prompt, max_tokens=1200)
            return self._clean_response(raw)

        return self._mock_postclass(topic, length)

    def generate_quiz(self, topic: str, difficulty: str = "Medium", num_questions: int = 5) -> dict:
        """
        Delegate to the LLM to generate a JSON-like list of questions if possible.
        If LLM returns plain text, higher-level code will attempt to parse it.
        """
        if self.mode != "mock":
            system = (
                "You are an exam generator. Return a JSON array (ONLY JSON) of question objects. "
                "Each object must contain: type (mcq|fill|code), question (string), answer (string), options (array) if mcq. "
                "Example: [{\"type\":\"mcq\",\"question\":\"...\",\"options\":[\"A\",\"B\",\"C\"],\"answer\":\"A\"}, ...]"
            )
            user = json.dumps({"topic": topic, "difficulty": difficulty, "num_questions": num_questions})
            prompt = [{"role": "system", "content": system}, {"role": "user", "content": user}]
            raw = self._chat_completion(prompt, max_tokens=800)
            # try to parse JSON
            try:
                parsed = json.loads(raw)
                # Ensure it's a list
                if isinstance(parsed, list):
                    return {"questions": parsed}
            except Exception:
                # If parsing fails, return wrapped text for downstream fallback
                return {"questions": [{"type": "mcq", "question": f"Please ignore - model returned unparseable quiz. Raw: {raw}", "options": ["A", "B"], "answer": "A"}]}

        # mock
        return {
            "questions": [
                {"type": "mcq", "question": f"What is a key idea of {topic}?", "options": ["A", "B", "C", "D"], "answer": "A"}
                for _ in range(num_questions)
            ]
        }

    # -------------------- Mock generators (readable) --------------------
    def _mock_preclass(self, topic: str) -> str:
        return (
            f"Prerequisites: \n"
            f"- Basic programming knowledge (variables, loops) if relevant\n"
            f"- Basic math and logic reasoning\n\n"
            f"Foundational concepts: \n"
            f"- Core definition of {topic}\n"
            f"- Why {topic} matters (motivation)\n\n"
            f"Learning goals:\n"
            f"1. Understand the main idea of {topic}\n"
            f"2. Be able to apply basic operations or use-cases\n\n"
            f"Key terminologies:\n"
            f"- Term1: short definition\n"
            f"- Term2: short definition\n\n"
            f"Suggested pre-readings:\n"
            f"- Intro chapter or online article about {topic}\n"
        )

    def _mock_postclass(self, topic: str, length: str = "Medium") -> str:
        # Construct a richer mock post-class with headings and bullets
        base = []
        base.append("## Summary")
        base.append(f"A concise summary of {topic}. This paragraph explains the main idea and intuition behind {topic}.")
        base.append("")
        base.append("## Key takeaways")
        base.append("- Takeaway 1: short note")
        base.append("- Takeaway 2: short note")
        base.append("- Takeaway 3: short note")
        base.append("")
        base.append("## Real-world examples")
        base.append(f"- Example 1 showing {topic} in practice")
        base.append(f"- Example 2 showing {topic} in another context")
        base.append(f"- Example 3 with a quick explanation")
        base.append("")
        base.append("## Revision notes")
        base.append("- Quick bullet 1 for revision")
        base.append("- Quick bullet 2 for revision")
        base.append("")
        base.append("## Practice problems (with answers)")
        base.append("1. Problem: Write a short exercise or question.")
        base.append("   Answer: Short solution or hint.")
        base.append("2. Problem: Another exercise.")
        base.append("   Answer: Short solution.")
        base.append("3. Problem: A conceptual question.")
        base.append("   Answer: Short solution.")
        base.append("")
        base.append("## Mind-map (outline)")
        base.append("- Central node: " + topic)
        base.append("  - Subnode A")
        base.append("  - Subnode B")
        base.append("")
        base.append("## Further reading")
        base.append("- Link or reference 1")
        base.append("- Link or reference 2")
        result = "\n".join(base)
        # shorten or expand according to length
        if length.lower().startswith("short"):
            # keep only summary + 2 takeaways
            short = []
            for line in result.split("\n"):
                if line.startswith("## Summary") or line.startswith("## Key takeaways") or line.startswith("- "):
                    short.append(line)
            return self._clean_response("\n".join(short))
        elif length.lower().startswith("detailed"):
            # add an extra paragraph for detailed
            result += "\n\nDetailed walkthrough:\n- Step by step walkthrough of a core example.\n"
            return self._clean_response(result)
        else:
            return self._clean_response(result)

    def _mock_response(self, messages: List[Dict]) -> str:
        # return a simple cleaned echo for debugging
        last = messages[-1]["content"] if messages else "content"
        return self._clean_response("MOCK OUTPUT:\n" + last[:800])
