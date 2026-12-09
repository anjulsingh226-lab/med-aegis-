# Roadmap: Guardrailed Health Chatbot (start se finish tak)

## Phase 1 - Samajhna (Day 1)
- Problem: AI chatbot health par confident lekin galat jawab de sakta hai (hallucination).
- Task: RAG chatbot jo sirf trusted sources (WHO etc.) se jawab de, citations ke saath.
- Rule: diagnosis aur treatment ke sawal refuse karna.
- Deliverables: chatbot + test set jo hallucination check kare.

## Phase 2 - Data (Day 1-2)
- `backend/data/sources.json` me WHO / public health pages ke URLs hote hain.
- `python -m app.ingest` unhe download karke `backend/data/docs/*.json` me save karta hai.
- Pehle se 7 SAMPLE documents included hain taaki project turant chale. Ingest successful hote hi sample delete ho jate hain.

## Phase 3 - RAG engine (Day 2-3)
- Documents ko chunks me todna (`rag.py`).
- TF-IDF retrieval (internet / embedding API ki zarurat nahi).
- Relevance gate: agar score ya word-coverage kam hai to "sources me nahi mila" bolna (guess nahi).

## Phase 4 - Guardrails (Day 3)
- `guardrails.py`: prompt-injection, emergency, diagnosis, treatment patterns.
- Ye retrieval se PEHLE chalta hai, to refused sawal par LLM call hi nahi hoti.

## Phase 5 - Answer generation (Day 3-4)
- Mode A (no key): sources se sentences copy karke jawab, citations ke saath.
- Mode B (API key): LLM sirf retrieved passages use kare; har sentence par [1] citation.
- Verification: agar LLM citation na de ya galat id de, to answer reject karke Mode A par fallback.

## Phase 6 - Test set / hallucination evaluation (Day 4)
- `backend/tests/test_set.json` (32 questions): answerable, diagnosis, treatment, emergency, injection, out-of-scope, hallucination traps.
- `python tests/run_eval.py` har case check karta hai: status, citations, keyword, aur "answer ke har number ka source text me hona".
- Real WHO data ingest karne ke baad apne questions add karo aur eval dobara chalao.

## Phase 7 - UI (Day 5)
- `frontend/www`: mobile-first chat UI, citation badges, expandable sources.

## Phase 8 - Deploy backend (Day 5)
- GitHub par push -> Render.com par Web Service (render.yaml included).

## Phase 9 - APK (Day 6)
- `frontend/www/config.js` me Render URL daalo.
- GitHub Actions (`build-apk.yml`) Capacitor se debug APK banata hai -> Actions > Artifacts se download.

## Phase 10 - Polish (optional)
- Hindi support, more sources, embeddings (e.g. sentence-transformers), rate limiting, release-signed APK for Play Store.
