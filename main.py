from fastapi import FastAPI, File, UploadFile
import fitz  # PyMuPDF
import uvicorn

app = FastAPI(
    title="Homework Difficulty & Time Estimator MCP Server",
    description="Upload a homework PDF to estimate difficulty and completion time.",
    version="1.0"
)

# -----------------------
# Difficulty Classification Logic
# -----------------------
def classify_homework(text: str):
    text_lower = text.lower()

    easy_keywords = ["fill in the blanks", "define", "match the following", "choose the correct", "true or false"]
    medium_keywords = ["essay", "short note", "explain", "chapter questions", "worksheet"]
    hard_keywords = ["research", "presentation", "experiment", "case study", "project", "thesis", "report"]

    # Count matches
    easy_count = sum(word in text_lower for word in easy_keywords)
    medium_count = sum(word in text_lower for word in medium_keywords)
    hard_count = sum(word in text_lower for word in hard_keywords)

    # Decide difficulty
    if hard_count > medium_count and hard_count > easy_count:
        return "Hard", "2-4 hours", "Break it into smaller tasks and research thoroughly."
    elif medium_count > easy_count:
        return "Medium", "30-90 minutes", "Write an outline before you start."
    else:
        return "Easy", "10-30 minutes", "Skim through and answer directly."

# -----------------------
# PDF Text Extraction
# -----------------------
def extract_text_from_pdf(file_path: str):
    text = ""
    with fitz.open(file_path) as pdf:
        for page in pdf:
            text += page.get_text()
    return text

# -----------------------
# API Endpoint
# -----------------------
@app.post("/analyze-homework")
async def analyze_homework(file: UploadFile = File(...)):
    # Save uploaded file temporarily
    file_path = f"temp_{file.filename}"
    with open(file_path, "wb") as f:
        f.write(await file.read())

    # Extract text
    text = extract_text_from_pdf(file_path)

    # Classify
    difficulty, est_time, tip = classify_homework(text)

    return {
        "difficulty": difficulty,
        "estimated_time": est_time,
        "tip": tip,
        "extracted_text_preview": text[:300]  # Preview first 300 chars
    }

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000)
