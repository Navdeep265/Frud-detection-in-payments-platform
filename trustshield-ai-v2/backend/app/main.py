import base64
import io
import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

load_dotenv()

APP_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = APP_ROOT / "data" / "fraud_patterns.json"

app = FastAPI(title="TrustShield AI", version="2.0.0")

allowed = os.getenv("ALLOWED_ORIGINS", "*").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed if allowed != [""] else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class AnalyzeRequest(BaseModel):
    message: str = Field(..., min_length=2)
    amount: Optional[float] = None
    receiver: Optional[str] = None
    user_id: Optional[str] = None

class AnalyzeResponse(BaseModel):
    risk_level: str
    risk_score: int
    scam_type: str
    explanation: List[str]
    recommended_action: str
    retrieved_patterns: List[Dict[str, Any]]
    ai_mode: str
    extracted_text: Optional[str] = None


def load_patterns() -> List[Dict[str, Any]]:
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def tokenize(text: str) -> set:
    return set(re.findall(r"[a-zA-Z0-9₹]+", text.lower()))


class FraudRetriever:
    """ChromaDB vector retrieval with keyword fallback for hackathon reliability."""

    def __init__(self) -> None:
        self.patterns = load_patterns()
        self.collection = None
        self.mode = "keyword fallback retrieval"
        self._setup_chroma()

    def _setup_chroma(self) -> None:
        try:
            import chromadb
            client = chromadb.Client()
            self.collection = client.get_or_create_collection("fraud_patterns")
            if self.collection.count() == 0:
                docs, ids, metas = [], [], []
                for p in self.patterns:
                    docs.append(" ".join([p["scam_type"], p["description"], " ".join(p["keywords"])]))
                    ids.append(p["id"])
                    metas.append({"scam_type": p["scam_type"]})
                self.collection.add(documents=docs, ids=ids, metadatas=metas)
            self.mode = "ChromaDB vector retrieval"
        except Exception:
            self.collection = None

    def retrieve(self, message: str, top_k: int = 3) -> List[Dict[str, Any]]:
        if self.collection is not None:
            try:
                result = self.collection.query(query_texts=[message], n_results=top_k)
                ids = result.get("ids", [[]])[0]
                by_id = {p["id"]: p for p in self.patterns}
                return [by_id[i] for i in ids if i in by_id]
            except Exception:
                pass
        tokens = tokenize(message)
        scored = []
        for pattern in self.patterns:
            score = 0
            for keyword in pattern["keywords"]:
                kw_tokens = tokenize(keyword)
                if kw_tokens and kw_tokens.issubset(tokens):
                    score += len(kw_tokens)
            scored.append((score, pattern))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [p for score, p in scored[:top_k] if score > 0]

retriever = FraudRetriever()


def rule_based_risk(message: str, amount: Optional[float], receiver: Optional[str], retrieved: List[Dict[str, Any]]) -> Dict[str, Any]:
    text = message.lower()
    red_flags = []
    score = 10
    rules = [
        (25, ["kyc", "blocked", "expire", "reactivate"], "KYC/account blocking language detected"),
        (20, ["urgent", "immediately", "today", "limited"], "Urgency pressure detected"),
        (20, ["pay", "send money", "transfer", "upi", "qr"], "Payment instruction detected"),
        (15, ["link", "click", "verify", "claim"], "External verification or claim language detected"),
        (25, ["guaranteed", "double", "profit", "crypto"], "Too-good-to-be-true financial promise detected"),
        (15, ["processing fee", "advance", "approved loan"], "Upfront fee pattern detected"),
        (10, ["upi pin", "otp", "password"], "Sensitive credential request detected"),
    ]
    for weight, words, reason in rules:
        if any(word in text for word in words):
            score += weight
            red_flags.append(reason)
    if amount is not None and amount <= 20 and any(w in text for w in ["kyc", "verify", "reactivate", "claim"]):
        score += 15
        red_flags.append("Small test payment request linked to verification/claim detected")
    if receiver and any(w in receiver.lower() for w in ["unknown", "personal", "agent"]):
        score += 10
        red_flags.append("Receiver looks unverified or personal")
    score = min(score, 100)
    if score >= 70:
        level = "High Risk"
    elif score >= 40:
        level = "Suspicious"
    else:
        level = "Safe / Low Risk"
        red_flags = red_flags or ["No strong scam indicators found"]
    scam_type = retrieved[0]["scam_type"] if retrieved else "Unknown / Low Confidence"
    action = retrieved[0]["recommended_action"] if retrieved else "Proceed only after verifying the receiver through official channels."
    return {
        "risk_level": level,
        "risk_score": score,
        "scam_type": scam_type,
        "explanation": red_flags[:6],
        "recommended_action": action,
        "retrieved_patterns": retrieved,
        "ai_mode": f"Rule engine + {retriever.mode}",
    }


async def llm_analysis(message: str, amount: Optional[float], receiver: Optional[str], retrieved: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None
    try:
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=api_key)
        model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        system = (
            "You are TrustShield AI, a fintech fraud risk analyst. "
            "Classify payment scam risk using retrieved fraud patterns and the user's message. "
            "Return strict JSON with keys: risk_level, risk_score, scam_type, explanation, recommended_action. "
            "risk_level must be one of Safe / Low Risk, Suspicious, High Risk. explanation must be a list."
        )
        payload = {"message": message, "amount": amount, "receiver": receiver, "retrieved_patterns": retrieved}
        response = await client.chat.completions.create(
            model=model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": json.dumps(payload)}],
            temperature=0.2,
            response_format={"type": "json_object"},
        )
        parsed = json.loads(response.choices[0].message.content or "{}")
        parsed["retrieved_patterns"] = retrieved
        parsed["ai_mode"] = f"OpenAI {model} + {retriever.mode}"
        return parsed
    except Exception:
        return None


async def extract_text_with_openai_vision(file_bytes: bytes, content_type: str) -> Optional[str]:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None
    try:
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=api_key)
        b64 = base64.b64encode(file_bytes).decode("utf-8")
        model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        response = await client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "Extract all readable text from this payment, SMS, WhatsApp, QR, or banking screenshot. Return only text."},
                {"role": "user", "content": [{"type": "image_url", "image_url": {"url": f"data:{content_type};base64,{b64}"}}]},
            ],
            temperature=0,
        )
        return response.choices[0].message.content
    except Exception:
        return None


def extract_text_with_tesseract(file_bytes: bytes) -> Optional[str]:
    try:
        from PIL import Image
        import pytesseract
        image = Image.open(io.BytesIO(file_bytes))
        text = pytesseract.image_to_string(image)
        return text.strip() or None
    except Exception:
        return None


def save_report_if_configured(request: AnalyzeRequest, result: Dict[str, Any]) -> None:
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        return
    try:
        from supabase import create_client
        supabase = create_client(url, key)
        supabase.table("fraud_reports").insert({
            "user_id": request.user_id,
            "message": request.message,
            "amount": request.amount,
            "receiver": request.receiver,
            "risk_level": result["risk_level"],
            "risk_score": result["risk_score"],
            "scam_type": result["scam_type"],
        }).execute()
    except Exception:
        return


@app.get("/")
def health() -> Dict[str, str]:
    return {"status": "ok", "app": "TrustShield AI", "retrieval": retriever.mode}


@app.post("/analyze", response_model=AnalyzeResponse)
async def analyze(request: AnalyzeRequest) -> Dict[str, Any]:
    retrieved = retriever.retrieve(request.message)
    result = await llm_analysis(request.message, request.amount, request.receiver, retrieved)
    if result is None:
        result = rule_based_risk(request.message, request.amount, request.receiver, retrieved)
    result["extracted_text"] = request.message
    save_report_if_configured(request, result)
    return result


@app.post("/analyze-image", response_model=AnalyzeResponse)
async def analyze_image(
    file: UploadFile = File(...),
    amount: Optional[float] = Form(None),
    receiver: Optional[str] = Form(None),
    user_id: Optional[str] = Form(None),
) -> Dict[str, Any]:
    file_bytes = await file.read()
    extracted = await extract_text_with_openai_vision(file_bytes, file.content_type or "image/png")
    if not extracted:
        extracted = extract_text_with_tesseract(file_bytes) or "No readable text extracted from image."
    req = AnalyzeRequest(message=extracted, amount=amount, receiver=receiver, user_id=user_id)
    retrieved = retriever.retrieve(extracted)
    result = await llm_analysis(extracted, amount, receiver, retrieved)
    if result is None:
        result = rule_based_risk(extracted, amount, receiver, retrieved)
    result["extracted_text"] = extracted
    save_report_if_configured(req, result)
    return result
