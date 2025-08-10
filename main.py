import os
import uuid
import tempfile
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse

from utils import (
    extract_text_from_pdf_with_fallback,
    find_explicit_time,
    classify_by_keywords,
    analyze_with_ai_openrouter,
)

app = FastAPI(title="Homework Difficulty & Time Estimator (with OCR + AI)")

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.post("/analyze-homework")
async def analyze_homework(file: UploadFile = File(...)):
    # Save upload to a temp file
    suffix = os.path.splitext(file.filename)[1] or ".pdf"
    temp_name = f"temp_{uuid.uuid4().hex}{suffix}"
    try:
        with open(temp_name, "wb") as f:
            f.write(await file.read())
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save file: {e}")

    try:
        text, method = extract_text_from_pdf_with_fallback(temp_name)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to extract text: {e}")

    # Look for explicit time mention in the text
    explicit_time = find_explicit_time(text)

    # If explicit time found, we prioritize it
    if explicit_time:
        # still determine difficulty by keywords or AI optionally
        difficulty, est_time_fallback, tip = classify_by_keywords(text)
        # but override the estimated time with the found phrase
        estimated_time = explicit_time
        result = {
            "difficulty": difficulty,
            "estimated_time": estimated_time,
            "tip": tip,
            "extracted_text_preview": text[:400],
            "extraction_method": method,
            "explicit_time_found": True,
        }
        # Clean up temp file
        try:
            os.remove(temp_name)
        except:
            pass
        return JSONResponse(content=result)

    # If user provided OPENROUTER_API_KEY in env, call AI for better analysis
    api_key = os.getenv("OPENROUTER_API_KEY")
    model = os.getenv("OPENROUTER_MODEL", "gpt-4o-mini")

    if api_key:
        try:
            ai_resp = analyze_with_ai_openrouter(text, api_key=api_key, model=model)
            # Normalize into fields (defensive)
            difficulty = ai_resp.get("difficulty") or ai_resp.get("level") or "Unknown"
            estimated_time = ai_resp.get("estimated_time") or ai_resp.get("time") or "Unknown"
            tip = ai_resp.get("tip") or ai_resp.get("advice") or ""
            result = {
                "difficulty": difficulty,
                "estimated_time": estimated_time,
                "tip": tip,
                "extracted_text_preview": text[:400],
                "extraction_method": method,
                "explicit_time_found": False,
                "ai_used": True,
                "ai_raw": ai_resp,
            }
            try:
                os.remove(temp_name)
            except:
                pass
            return JSONResponse(content=result)
        except Exception as e:
            # If AI call fails, fallback to keyword method
            pass

    # Fallback keyword classification
    difficulty, est_time_fallback, tip = classify_by_keywords(text)
    result = {
        "difficulty": difficulty,
        "estimated_time": est_time_fallback,
        "tip": tip,
        "extracted_text_preview": text[:400],
        "extraction_method": method,
        "explicit_time_found": False,
        "ai_used": False,
    }

    try:
        os.remove(temp_name)
    except:
        pass

    return JSONResponse(content=result)
