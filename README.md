# Homework Difficulty & Time Estimator MCP Server

## 📌 Description
This MCP server lets you upload a homework PDF, then:
1. Extracts text from it.
2. Classifies it as Easy, Medium, or Hard.
3. Estimates completion time.
4. Gives a quick tip for working on it.

---

## 🚀 Running Locally
```bash
# 1. Create a virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the server
uvicorn main:app --reload
