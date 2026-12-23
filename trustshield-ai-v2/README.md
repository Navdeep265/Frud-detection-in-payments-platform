# TrustShield AI

**Explainable payment-scam risk screening, before a user decides to pay.**

TrustShield AI is a fintech hackathon prototype: a Next.js interface and a Python FastAPI backend that screen suspicious payment messages and screenshots. It combines a small fraud-pattern knowledge base, explainable heuristics, and optional AI analysis. The result includes a risk score, likely scam category, supporting indicators, and a suggested verification step.

> This is a demonstration, not a production fraud-detection service or a guarantee that a transaction is safe. Do not submit real credentials, bank details, or sensitive customer messages.

## What the project demonstrates

- **Text and image inputs** — paste a payment message or upload a screenshot; the image route attempts OpenAI Vision extraction, then local Tesseract OCR.
- **Retrieval-assisted analysis** — relevant patterns are retrieved from a curated, five-category JSON knowledge base. ChromaDB vector retrieval is optional; keyword matching is the default fallback.
- **Optional LLM classification** — when configured, OpenAI receives the message and retrieved context and returns structured risk-analysis fields.
- **Resilient heuristic fallback** — a deterministic weighted risk engine works without an API key and explains which indicators contributed to its score.
- **Explainable results** — score (0–100), risk band, likely scam type, reasons, matched patterns, and recommended action.
- **Integration hooks** — optional Supabase report insertion and Firebase anonymous client sign-in. The MVP does not enforce Firebase authentication at the backend.

## Architecture

```mermaid
flowchart LR
    A[Message or screenshot] --> B[Next.js UI]
    B --> C[FastAPI]
    C --> D{Image input?}
    D -->|Yes| E[Vision or Tesseract OCR]
    D -->|No| F[Text]
    E --> F
    F --> G[Pattern retrieval]
    G --> H{OpenAI configured and succeeds?}
    H -->|Yes| I[LLM classification]
    H -->|No| J[Weighted rule engine]
    I --> K[Structured risk result]
    J --> K
    K --> B
    K -. Optional .-> L[Supabase report hook]
```

| Layer | Implementation |
|---|---|
| Frontend | Next.js, React, Tailwind CSS |
| API | FastAPI, Pydantic |
| Image text extraction | Optional OpenAI Vision; Tesseract fallback |
| Retrieval | JSON knowledge base, keyword matching; optional ChromaDB |
| AI | Optional OpenAI chat completions, default model `gpt-4o-mini` |
| Risk scoring | Weighted Python rules, bounded score |
| Integrations | Optional Supabase and Firebase hooks |

## Run locally

### 1. Backend

Python 3.11+ recommended. From the repository root:

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
# Copy .env.example to .env only if you want to configure optional services.
uvicorn app.main:app --reload
```

The API is available at http://localhost:8000 and interactive API documentation at http://localhost:8000/docs.

Text screening works without an OpenAI API key. To enable optional vector retrieval, install `chromadb` in the backend environment; its embedding/model setup may require downloads. To enable local OCR, install the Tesseract executable on your system (the Python package alone is not enough).

### 2. Frontend

In another terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open http://localhost:3000. The interface defaults to the local API endpoint.

### 3. Optional configuration

Copy the relevant `.env.example` to a local environment file and fill in only the services you intend to use. Never commit real keys.

| Setting | Purpose |
|---|---|
| `OPENAI_API_KEY` | Enables optional LLM and Vision calls |
| `OPENAI_MODEL` | Model name (default: gpt-4o-mini) |
| `ALLOWED_ORIGINS` | Comma-separated frontend origins; set to your local or trusted deployed frontend |
| `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` | Optional report insertion; requires a compatible `fraud_reports` table |
| `NEXT_PUBLIC_API_BASE_URL` | Frontend API address |
| `NEXT_PUBLIC_FIREBASE_*` | Optional Firebase client sign-in configuration |

Supabase and Firebase hooks are optional integrations, not complete production authentication or persistence setups.

## API examples

| Method | Route | Purpose |
|---|---|---|
| GET | `/` | Health and active retrieval mode |
| POST | `/analyze` | JSON message risk analysis |
| POST | `/analyze-image` | Multipart screenshot analysis |

```bash
curl -X POST http://localhost:8000/analyze \
  -H 'Content-Type: application/json' \
  -d '{"message":"Your bank KYC will expire today. Pay ₹10 to reactivate your account or your account will be blocked.","amount":10,"receiver":"Unknown Agent"}'
```

With optional AI services disabled, this synthetic example produces a **High Risk** result, **100/100** heuristic score and KYC phishing pattern. The score expresses rule-based signals, not a calibrated probability of fraud.

### Demo illustration

![Illustrative TrustShield AI hackathon demo](docs/demo_output.png)

## Run offline smoke tests

From the backend directory, install the test dependency and run the smoke tests:

```bash
pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

The tests exercise the health endpoint, a high-risk synthetic payment message, a lower-risk ordinary message, an intermediate-risk message, and request validation. They do not call OpenAI or Supabase.

## Scope and next steps

This is an MVP, originally developed as a hackathon project. Before exposing the API publicly, add verified authentication, rate and upload limits, validated model output, safe handling of failed OCR, privacy and retention controls, restricted CORS, and security review of dependencies. Evaluate against a representative, labeled dataset before making any effectiveness claims. A low-risk result is never proof that a payment is safe.
