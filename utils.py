import re
import io
import os
import tempfile
from typing import Tuple, Optional

import fitz  # PyMuPDF
import pdfplumber
from pdf2image import convert_from_path
from PIL import Image
import pytesseract
import requests

# -------------------------
# 1) Text extraction helpers
# -------------------------
def extract_text_pymupdf(file_path: str) -> str:
    text = ""
    with fitz.open(file_path) as pdf:
        for page in pdf:
            text += page.get_text()
    return text.strip()

def extract_text_pdfplumber(file_path: str) -> str:
    text = ""
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"
    return text.strip()

def ocr_pdf(file_path: str, dpi: int = 200) -> str:
    """
    Convert PDF pages to images and OCR them using pytesseract.
    Returns concatenated text.
    """
    text = ""
    # convert all pages to images (requires poppler)
    images = convert_from_path(file_path, dpi=dpi)
    for img in images:
        text += pytesseract.image_to_string(img) + "\n"
    return text.strip()

def extract_text_from_pdf_with_fallback(file_path: str) -> Tuple[str, str]:
    """
    Tries multiple extraction methods. Returns (extracted_text, method_used)
    """
    # 1) PyMuPDF
    text = extract_text_pymupdf(file_path)
    if len(text) > 100:  # heuristics — if big enough, accept it
        return text, "pymupdf"

    # 2) pdfplumber
    text = extract_text_pdfplumber(file_path)
    if len(text) > 80:
        return text, "pdfplumber"

    # 3) OCR fallback
    text = ocr_pdf(file_path)
    return text, "ocr"

# -------------------------
# 2) detect explicit time mention in text
# -------------------------
TIME_PATTERNS = [
    r"(\b\d{1,3}\s*(?:hours|hour|hrs|hr)\b)",
    r"(\b\d{1,3}\s*(?:minutes|minute|mins|min)\b)",
    r"(\bapproximately\s*\d{1,3}\s*(?:hours|minutes|hrs|mins)\b)",
    r"(\bapprox\.?\s*\d{1,3}\s*(?:hours|minutes|hrs|mins)\b)",
    r"(\b\d{1,3}\s*-\s*\d{1,3}\s*(?:hours|minutes)\b)",
]

def find_explicit_time(text: str) -> Optional[str]:
    """Return the first matched human-friendly time expression from the text, else None."""
    if not text:
        return None
    for pat in TIME_PATTERNS:
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            return m.group(1)
    # also look for word forms like "2 to 3 hours"
    m = re.search(r"(\b\d{1,2}\s*(?:to|-)\s*\d{1,2}\s*(hours|minutes))", text, flags=re.IGNORECASE)
    if m:
        return m.group(1)
    return None

# -------------------------
# 3) simple keyword classifier (fallback)
# -------------------------
def classify_by_keywords(text: str):
    text_lower = (text or "").lower()

    easy_keywords = ["fill in the blanks", "define", "match the following", "choose the correct", "true or false", "mcq", "multiple choice"]
    medium_keywords = ["essay", "short note", "explain", "chapter questions", "worksheet", "short answer", "summary"]
    hard_keywords = ["research", "presentation", "experiment", "case study", "project", "thesis", "report", "research paper", "problem set", "solve the problems", "prove"]

    easy_count = sum(1 for k in easy_keywords if k in text_lower)
    medium_count = sum(1 for k in medium_keywords if k in text_lower)
    hard_count = sum(1 for k in hard_keywords if k in text_lower)

    if hard_count > max(medium_count, easy_count):
        return "Hard", "2-4 hours", "Break the work into scheduled parts and gather references first."
    if medium_count >= max(hard_count, easy_count):
        return "Medium", "30-90 minutes", "Create an outline and then write or solve one section at a time."
    return "Easy", "10-30 minutes", "Skim the questions and answer directly."

# -------------------------
# 4) AI integration (OpenRouter)
# -------------------------
def analyze_with_ai_openrouter(text: str, api_key: str, model: str = "gpt-4o-mini") -> dict:
    """
    Calls OpenRouter chat completions endpoint. Expects API key and model.
    Returns a dictionary with keys: difficulty, estimated_time, tip, raw_response.
    """
    url = "https://api.openrouter.ai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    system = (
        "You are an assistant that analyzes a homework assignment. "
        "Given the homework text, return a JSON object with keys: difficulty (Easy/Medium/Hard), "
        "estimated_time (human readable like '45 minutes' or '2-3 hours'), and tip (a short study tip). "
        "If the homework text already includes an explicit time estimate, prefer and return that exact phrase. "
        "Keep answers concise and only return plain JSON — do not add extra commentary."
    )

    user_prompt = f"Homework text:\n\n{text[:2000]}\n\nAnalyze and return the JSON object as described."

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user_prompt}
        ],
        "temperature": 0.2,
        "max_tokens": 300,
    }

    resp = requests.post(url, headers=headers, json=payload, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    # openrouter returns choices similar to openai; adapt defensively
    try:
        content = data["choices"][0]["message"]["content"]
    except Exception:
        content = str(data)
    # Try to parse JSON from content
    import json
    try:
        parsed = json.loads(content)
    except Exception:
        # If not valid JSON, return raw text
        parsed = {"difficulty": None, "estimated_time": None, "tip": content, "raw": data}
    return parsed
