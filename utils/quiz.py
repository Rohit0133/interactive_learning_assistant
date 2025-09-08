import random
import json
import re
from typing import Dict, List, Any, Tuple

# Utility helpers
def _normalize_text(s: str) -> str:
    if s is None:
        return ""
    return re.sub(r'\s+', ' ', s.strip()).lower()

def _ensure_options(mcq: Dict[str, Any], llm=None, q_index: int = 0) -> List[str]:
    """
    Ensure an MCQ has a usable 'options' list.
    If absent, try to ask the LLM (if available) to create 3 plausible distractors.
    Otherwise create safe fallback distractors.
    Returns a list of option strings (length >= 2).
    """
    options = mcq.get("options")
    answer = mcq.get("answer", "")
    if options and isinstance(options, list) and len(options) >= 2:
        # normalize all to strings
        return [str(o) for o in options]
    # Try LLM to generate distractors if available
    if llm is not None and hasattr(llm, "_chat_completion") and getattr(llm, "mode", "mock") != "mock":
        # Prompt the LLM to produce 3 incorrect options in JSON format
        prompt = [
            {"role": "system", "content": "You are a helpful assistant that generates plausible incorrect multiple-choice options."},
            {"role": "user", "content": json.dumps({
                "question": mcq.get("question", ""),
                "correct_answer": answer,
                "num_distractors": 3
            })}
        ]
        try:
            raw = llm._chat_completion(prompt, max_tokens=256)
            # Try to parse JSON out of raw text: accept either ['d1','d2',...] or {"options":[...]}
            parsed = None
            try:
                parsed = json.loads(raw)
            except Exception:
                # try to extract first JSON array inside text
                m = re.search(r'(\[.*\])', raw, re.S)
                if m:
                    parsed = json.loads(m.group(1))
            if isinstance(parsed, dict) and parsed.get("options"):
                options = parsed["options"]
            elif isinstance(parsed, list):
                options = parsed
        except Exception:
            options = None

    # Fallback: construct safe distractors algorithmically
    if not options or not isinstance(options, list) or len(options) < 2:
        base = str(answer).strip() or f"Correct statement about the topic"
        # Create three generic distractors that sound plausible but are generic
        distractors = [
            f"Not correct: common misconception about the topic",
            f"False statement often confused with the correct idea",
            f"Incorrect detail regarding the topic"
        ]
        # Ensure we don't duplicate the answer
        options = [base] + distractors
    # Ensure all are strings and unique-preserve order
    seen = set()
    out = []
    for o in options:
        s = str(o).strip()
        if s not in seen:
            seen.add(s)
            out.append(s)
    # If only one option after dedupe, add placeholders
    while len(out) < 2:
        out.append("None of the above")
    return out

# ----------------- Quiz Generation -----------------
def generate_quiz(topic: str, difficulty: str = "Medium", llm=None, num_questions: int = 6) -> dict:
    """
    Generate a quiz for a given topic.
    - If llm provided and in non-mock mode, delegate generation to LLM then normalize output.
    - Otherwise use a deterministic mock generator (diverse question types).
    Returns: {"questions": [ {type, question, options?, answer, extra?}, ... ]}
    """
    # If LLM is present, prefer it and normalize its output
    if llm is not None and getattr(llm, "mode", "mock") != "mock":
        raw = llm.generate_quiz(topic, difficulty, num_questions)
        # Accept either {"questions": [...]} or list
        qlist = None
        if isinstance(raw, dict) and raw.get("questions") is not None:
            qlist = raw["questions"]
        elif isinstance(raw, list):
            qlist = raw
        else:
            # fallback
            qlist = []
        normalized = []
        seen_texts = set()
        for i, q in enumerate(qlist):
            if not isinstance(q, dict):
                continue
            qtype = q.get("type", "mcq")
            qtext = q.get("question", f"Question about {topic}")
            # avoid duplicates
            if qtext in seen_texts:
                qtext = f"{qtext} (variation {i+1})"
            seen_texts.add(qtext)
            entry = {"type": qtype, "question": qtext}
            # ensure answer
            entry["answer"] = q.get("answer", "")
            if qtype == "mcq":
                entry["options"] = _ensure_options(q, llm=llm, q_index=i)
                # shuffle options but keep answer text intact
                random.shuffle(entry["options"])
            else:
                # fill/code: keep answer as-is
                entry["options"] = q.get("options", None)
            normalized.append(entry)
        # If LLM returned too few, pad with mock
        if len(normalized) < num_questions:
            extra = _mock_generate(topic, difficulty, num_questions - len(normalized))
            normalized.extend(extra["questions"])
        return {"questions": normalized[:num_questions]}

    # Otherwise, produce a mock quiz (deterministic per topic)
    return _mock_generate(topic, difficulty, num_questions)

def _mock_generate(topic: str, difficulty: str, num_questions: int) -> dict:
    """
    Deterministic mock quiz generator. Produces MCQs, fill-in, and code questions.
    Not perfect domain-specific, but good for UI testing.
    """
    rnd = random.Random()
    rnd.seed(hash(topic.lower()) & 0xffffffff)  # reproducible per topic
    qlist = []
    # difficulty affects distribution and complexity
    for i in range(num_questions):
        # decide type based on difficulty and position
        if difficulty.lower().startswith("easy"):
            p = rnd.random()
            if p < 0.7:
                qtype = "mcq"
            elif p < 0.9:
                qtype = "fill"
            else:
                qtype = "code"
        elif difficulty.lower().startswith("hard"):
            p = rnd.random()
            if p < 0.4:
                qtype = "mcq"
            elif p < 0.7:
                qtype = "code"
            else:
                qtype = "fill"
        else:
            p = rnd.random()
            if p < 0.6:
                qtype = "mcq"
            elif p < 0.85:
                qtype = "fill"
            else:
                qtype = "code"

        if qtype == "mcq":
            question = f"Which statement about **{topic}** is CORRECT?"
            correct = f"A core fact about {topic}"
            opts = [correct,
                    f"An incorrect but plausible statement about {topic}",
                    f"A common misconception related to {topic}",
                    f"An unrelated statement that seems plausible"]
            rnd.shuffle(opts)
            qlist.append({"type": "mcq", "question": question, "options": opts, "answer": correct})
        elif qtype == "fill":
            question = f"Fill in the blank: The main idea of {topic} is _______."
            answer = f"A core idea of {topic}"
            qlist.append({"type": "fill", "question": question, "answer": answer})
        else:  # code
            # small deterministic python snippet that is safe to reason about
            idx = i + 1
            question = (
                f"Given the Python code below, what does it print?\n\n"
                f"```python\n"
                f"arr = [1, 2, 3, {idx}]\n"
                f"print(sum(arr))\n"
                f"```\n"
            )
            answer = str(sum([1, 2, 3, idx]))
            qlist.append({"type": "code", "question": question, "answer": answer})
    return {"questions": qlist}

# ----------------- Quiz Evaluation -----------------
def evaluate_quiz(quiz: dict, user_answers: Dict[int, str], llm=None) -> Tuple[int, List[str]]:
    """
    Evaluate a quiz produced by generate_quiz.
    - quiz: {"questions":[...]}
    - user_answers: mapping question_index -> answer_text (as supplied from the UI)
    Returns: (score, feedback_list)
    """
    questions = quiz.get("questions", [])
    score = 0
    feedback = []
    for idx, q in enumerate(questions):
        qtype = q.get("type", "mcq")
        correct = q.get("answer", "")
        ua = user_answers.get(idx, "")
        ua_norm = _normalize_text(str(ua))
        # MCQ: user selected the full option text (Streamlit radio sends the option string).
        if qtype == "mcq":
            options = q.get("options") or []
            # Handle answers provided as letter (A/B/C) or as the option text
            correct_text = str(correct).strip()
            # If correct is a letter like 'A' and options exist, map to option
            if re.match(r'^[A-D]$', str(correct).strip(), re.I) and options:
                letter = str(correct).strip().upper()
                idx_letter = ord(letter) - ord('A')
                if 0 <= idx_letter < len(options):
                    correct_text = options[idx_letter]
            # Normalize both sides
            if _normalize_text(correct_text) == ua_norm:
                score += 1
                feedback.append("Correct.")
            else:
                # attempt fuzzy matching: if user's answer equals one of the options ignoring case
                matched = False
                for opt in options:
                    if _normalize_text(opt) == ua_norm:
                        matched = True
                        break
                if matched:
                    # compare matched opt with correct
                    if _normalize_text(correct_text) == ua_norm:
                        score += 1
                        feedback.append("Correct.")
                    else:
                        feedback.append(f"Incorrect. Correct answer: {correct_text}")
                else:
                    feedback.append(f"Incorrect. Correct answer: {correct_text}")
        elif qtype == "fill":
            # Accept if user's answer contains keywords from correct or equals
            cor = _normalize_text(str(correct))
            if not cor:
                feedback.append("No reference answer available; cannot grade automatically.")
                continue
            if cor in ua_norm or ua_norm in cor or _normalize_text(ua).split() == cor.split():
                score += 1
                feedback.append("Correct (match).")
            else:
                feedback.append(f"Incorrect. Expected something like: {correct}")
        elif qtype == "code":
            # Code questions: compare stripped outputs, numeric or string
            cor = str(correct).strip()
            if ua is None:
                ua = ""
            user_ans = str(ua).strip()
            if user_ans == cor:
                score += 1
                feedback.append("Correct.")
            else:
                feedback.append(f"Incorrect. Expected output: {cor}")
        else:
            # Fallback: simple equality
            if _normalize_text(str(correct)) == ua_norm:
                score += 1
                feedback.append("Correct.")
            else:
                feedback.append(f"Incorrect. Expected: {correct}")
    return score, feedback
