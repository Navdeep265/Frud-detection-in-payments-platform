'use client'

import { useState } from 'react'
import { anonymousLogin } from '../lib/firebase'

type AnalyzeResult = {
  risk_level: string
  risk_score: number
  scam_type: string
  explanation: string[]
  recommended_action: string
  retrieved_patterns: any[]
  ai_mode: string
  extracted_text?: string
}

const sample = 'Your bank KYC will expire today. Pay ₹10 to reactivate your account or your account will be blocked.'
const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || 'http://localhost:8000'

export default function Home() {
  const [message, setMessage] = useState(sample)
  const [amount, setAmount] = useState('10')
  const [receiver, setReceiver] = useState('Unknown Agent')
  const [file, setFile] = useState<File | null>(null)
  const [result, setResult] = useState<AnalyzeResult | null>(null)
  const [loading, setLoading] = useState(false)
  const [userId, setUserId] = useState<string | null>(null)

  async function login() {
    const user = await anonymousLogin()
    setUserId(user?.uid || 'demo-user')
  }

  async function analyzeText() {
    setLoading(true)
    setResult(null)
    const res = await fetch(`${API_BASE}/analyze`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message, amount: Number(amount), receiver, user_id: userId }),
    })
    setResult(await res.json())
    setLoading(false)
  }

  async function analyzeImage() {
    if (!file) return
    setLoading(true)
    setResult(null)
    const form = new FormData()
    form.append('file', file)
    form.append('amount', amount)
    form.append('receiver', receiver)
    if (userId) form.append('user_id', userId)
    const res = await fetch(`${API_BASE}/analyze-image`, { method: 'POST', body: form })
    setResult(await res.json())
    setLoading(false)
  }

  const badge = result?.risk_level?.includes('High') ? 'bg-red-500' : result?.risk_level?.includes('Suspicious') ? 'bg-yellow-500 text-black' : 'bg-emerald-500'

  return (
    <main className="min-h-screen px-6 py-8">
      <section className="mx-auto max-w-6xl">
        <div className="mb-8 rounded-3xl bg-white/10 p-8 shadow-2xl ring-1 ring-white/10">
          <p className="mb-2 text-sm uppercase tracking-[0.3em] text-cyan-300">AI-First Fintech Hackathon</p>
          <h1 className="text-4xl font-bold md:text-6xl">TrustShield AI</h1>
          <p className="mt-4 max-w-3xl text-lg text-slate-300">
            Real-time scam and fraud co-pilot for digital payments. Paste a suspicious payment message or upload a screenshot and get an explainable AI risk decision before money is transferred.
          </p>
          <div className="mt-5 flex flex-wrap gap-3 text-sm">
            <span className="rounded-full bg-cyan-400/20 px-4 py-2 text-cyan-200">FastAPI</span>
            <span className="rounded-full bg-cyan-400/20 px-4 py-2 text-cyan-200">OpenAI Vision/LLM</span>
            <span className="rounded-full bg-cyan-400/20 px-4 py-2 text-cyan-200">ChromaDB RAG</span>
            <span className="rounded-full bg-cyan-400/20 px-4 py-2 text-cyan-200">Supabase Ready</span>
            <span className="rounded-full bg-cyan-400/20 px-4 py-2 text-cyan-200">Firebase Auth Ready</span>
          </div>
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <div className="rounded-3xl bg-white p-6 text-slate-900 shadow-2xl">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-2xl font-bold">Analyze Payment Risk</h2>
              <button onClick={login} className="rounded-xl bg-slate-900 px-4 py-2 text-sm font-semibold text-white">
                {userId ? 'Logged In' : 'Demo Login'}
              </button>
            </div>

            <label className="text-sm font-semibold">Suspicious message</label>
            <textarea value={message} onChange={(e) => setMessage(e.target.value)} rows={7} className="mt-2 w-full rounded-2xl border-slate-300" />

            <div className="mt-4 grid grid-cols-2 gap-4">
              <div>
                <label className="text-sm font-semibold">Amount</label>
                <input value={amount} onChange={(e) => setAmount(e.target.value)} className="mt-2 w-full rounded-2xl border-slate-300" />
              </div>
              <div>
                <label className="text-sm font-semibold">Receiver</label>
                <input value={receiver} onChange={(e) => setReceiver(e.target.value)} className="mt-2 w-full rounded-2xl border-slate-300" />
              </div>
            </div>

            <button onClick={analyzeText} disabled={loading} className="mt-5 w-full rounded-2xl bg-cyan-600 px-5 py-3 font-bold text-white hover:bg-cyan-700">
              {loading ? 'Analyzing...' : 'Analyze Text Message'}
            </button>

            <div className="my-6 border-t" />
            <label className="text-sm font-semibold">Upload screenshot for OCR/Vision analysis</label>
            <input type="file" accept="image/*" onChange={(e) => setFile(e.target.files?.[0] || null)} className="mt-2 w-full rounded-2xl border border-slate-300 p-3" />
            <button onClick={analyzeImage} disabled={!file || loading} className="mt-4 w-full rounded-2xl bg-slate-900 px-5 py-3 font-bold text-white disabled:opacity-40">
              Analyze Screenshot
            </button>
          </div>

          <div className="rounded-3xl bg-slate-950 p-6 shadow-2xl ring-1 ring-white/10">
            <h2 className="text-2xl font-bold">AI Risk Result</h2>
            {!result && <p className="mt-4 text-slate-400">Run an analysis to see risk level, scam type, AI explanation, RAG matches, and recommended action.</p>}
            {result && (
              <div className="mt-5 space-y-5">
                <div className="flex items-center justify-between rounded-2xl bg-white/10 p-5">
                  <div>
                    <p className="text-sm text-slate-400">Risk Level</p>
                    <p className="mt-1 text-2xl font-bold">{result.risk_level}</p>
                  </div>
                  <span className={`rounded-full px-5 py-3 text-xl font-black ${badge}`}>{result.risk_score}/100</span>
                </div>
                <div className="rounded-2xl bg-white/10 p-5">
                  <p className="text-sm text-slate-400">Scam Type</p>
                  <p className="mt-1 text-xl font-semibold">{result.scam_type}</p>
                </div>
                <div className="rounded-2xl bg-white/10 p-5">
                  <p className="text-sm text-slate-400">Why risky</p>
                  <ul className="mt-3 list-disc space-y-2 pl-5 text-slate-200">
                    {result.explanation?.map((item, i) => <li key={i}>{item}</li>)}
                  </ul>
                </div>
                <div className="rounded-2xl bg-cyan-400/20 p-5 text-cyan-100">
                  <p className="text-sm opacity-80">Recommended Action</p>
                  <p className="mt-1 font-semibold">{result.recommended_action}</p>
                </div>
                <div className="rounded-2xl bg-white/10 p-5 text-sm text-slate-300">
                  <p><b>AI Mode:</b> {result.ai_mode}</p>
                  <p className="mt-2"><b>RAG matches:</b> {result.retrieved_patterns?.map((p) => p.scam_type).join(', ') || 'None'}</p>
                  {result.extracted_text && <p className="mt-2"><b>Extracted Text:</b> {result.extracted_text}</p>}
                </div>
              </div>
            )}
          </div>
        </div>
      </section>
    </main>
  )
}
