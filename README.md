# Guardrailed Health Chatbot

RAG chatbot jo general health-awareness sawalon ka jawab sirf trusted sources (WHO etc.) se deta hai, citations ke saath.
Diagnosis aur treatment ke sawal refuse karta hai. Hallucination check karne ke liye test set included hai.

```
health-chatbot/
  backend/    FastAPI + RAG + guardrails + tests
  frontend/   Chat UI (www/) + offline engine (kb.js, engine.js) + Capacitor config (APK)
  .github/workflows/build-apk.yml      APK auto-build
  .github/workflows/deploy-pages.yml   GitHub Pages auto-deploy
  render.yaml                       Render deploy config
  ROADMAP.md
```

## 0. GitHub Pages par web page deploy karna (sabse aasan)
Page bina server ke chalta hai (built-in offline engine, `frontend/www/kb.js` + `engine.js`).
1. Is poore folder ko GitHub repo me push karo (neeche step 5 ke commands).
2. Repo -> **Settings -> Pages -> Build and deployment -> Source: GitHub Actions** select karo.
3. **Actions** tab me "Deploy to GitHub Pages" khud chalega. 1-2 minute baad link milega: `https://<username>.github.io/<repo-name>/`
4. Optional: Render backend deploy karke `frontend/www/config.js` me uska URL daalo (LLM mode ke liye). Server down ho to page khud offline mode par chala jata hai.
5. Data badalne ke baad (`python -m app.ingest`) ye chalao: `cd backend && python export_kb.py`, phir commit + push.

## 1. Local par chalana (Python 3.10+)
```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Windows: copy .env.example .env
uvicorn app.main:app --reload
```
Browser me kholo: http://localhost:8000  (chat UI), http://localhost:8000/docs (API docs).

## 2. API key ka sawal
**Key ki zarurat nahi hai.** Default `LLM_PROVIDER=none` me app sources se sentences nikalkar jawab deta hai (citations ke saath), poori tarah free.

Zyada natural jawab chahiye to `backend/.env` me apni key daalo:
- OpenAI (ChatGPT API): `LLM_PROVIDER=openai` aur `OPENAI_API_KEY=...`  (https://platform.openai.com/api-keys), model default `gpt-4o-mini`
- Gemini (free tier): `LLM_PROVIDER=gemini` aur `GEMINI_API_KEY=...`  (https://aistudio.google.com/apikey)
- Claude: `LLM_PROVIDER=anthropic` aur `ANTHROPIC_API_KEY=...`  (https://console.anthropic.com)

Key kabhi bhi code, GitHub ya APK me mat daalo. Local me `.env` (gitignored), Render par Environment Variables me daalo.
LLM ka har sentence check hota hai: citation ho, numbers cited source me hon, aur zyadatar words source se match karein. Kuch bhi match na ho ya LLM fail ho to app khud extractive (sources-only) mode par fallback karta hai.

## 3. Real WHO data lana
```bash
cd backend
python -m app.ingest
```
`data/sources.json` me URLs add/remove kar sakte ho. Download ke baad `data/docs/*.json` ek baar khol ke check karo ki text sahi aaya.
Jo URL fail ho wo skip hota hai. Pehle se included 7 documents SAMPLE summaries hain (JSON me `"sample": true`); ingest successful hone par wo hat jate hain.

## 4. Hallucination test
```bash
cd backend
python tests/run_eval.py             # bina key ke
python tests/run_eval.py --with-llm  # .env wale LLM ke saath
```

## 5. GitHub par daalna
```bash
cd health-chatbot
git init
git add .
git commit -m "Guardrailed health chatbot"
git branch -M main
git remote add origin https://github.com/<your-username>/<repo-name>.git
git push -u origin main
```

## 6. Backend deploy (Render, free)
1. https://render.com par GitHub se login -> New -> Blueprint -> apna repo chuno (render.yaml apne aap padh lega).
2. Agar LLM chahiye: Environment me `LLM_PROVIDER` aur key set karo.
3. Deploy hone ke baad URL milega, e.g. `https://health-chatbot-api.onrender.com`. `/health` kholke check karo.
Free plan ka server idle hone par so jata hai; pehla jawab ~1 minute le sakta hai (app me message dikhta hai).

## 7. APK banana
1. `frontend/www/config.js` me apna Render URL daalo: `window.API_BASE_URL = "https://health-chatbot-api.onrender.com";`
2. Commit + push karo.
3. GitHub repo -> **Actions** -> "Build Android APK" (push par apne aap chalta hai) -> run kholo -> neeche **Artifacts** se `health-chatbot-apk` download karo.
4. Zip se `app-debug.apk` nikalo, phone me install karo (Unknown sources allow karna padega).

Ye debug APK hai, personal use / demo ke liye theek. Play Store ke liye signed release build alag se banana padega.

## Configuration (env variables)
| Variable | Default | Matlab |
|---|---|---|
| LLM_PROVIDER | none | none / openai / anthropic / gemini |
| MIN_SCORE | 0.12 | retrieval ka minimum similarity |
| COVERAGE_MIN | 0.6 | question ke kitne words sources me hone chahiye |
| TOP_K | 4 | kitne passages retrieve karne hain |

## Known limitations
- Retrieval keyword-based (TF-IDF) hai, English documents ke liye. Hindi/Hinglish sawal kam match karenge.
- Guardrails regex-based hain; kuch ajeeb phrasing nikal sakti hai. Test set me naye cases add karte raho.
- Ye medical advice nahi hai; sirf awareness information hai.
