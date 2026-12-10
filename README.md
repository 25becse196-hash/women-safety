# Women-Safety-Route-Prediction
Route safety prediction for Coimbatore: login, Azure Maps routing, and an area-based risk score that colours each road segment Safe / Moderate / Unsafe (Women Safety Mode, Day/Night aware).

## Structure
- `public/` - frontend (login.html, index.html, script.js, style.css)
- `api/index.py` - Flask backend (auth + safety prediction), runs as a Vercel serverless function
- `data/` - sample Coimbatore dataset (32 areas) - **synthetic demo data**, replace with real data
- `scripts/make_dataset.py` - regenerates the dataset; add more areas in `AREAS`

## Run locally
```
pip install -r requirements.txt
export AZURE_MAPS_KEY=your-key SECRET_KEY=any-long-random-string   # Windows: set instead of export
python api/index.py      # open http://127.0.0.1:5001
```

## Deploy on Vercel
1. Push to GitHub, import the repo in Vercel (Framework: Other).
2. Environment Variables: `AZURE_MAPS_KEY`, `SECRET_KEY`.
3. Storage tab -> add **Upstash Redis** (Marketplace). It adds `KV_REST_API_URL` and `KV_REST_API_TOKEN` automatically. Without it, accounts are lost on Vercel because serverless has no permanent disk.
4. Redeploy.
