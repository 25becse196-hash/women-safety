import csv, json, os, math, time, urllib.request
from functools import wraps
from flask import Flask, request, jsonify, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
PUBLIC = os.path.join(ROOT, "public")
RADIUS_KM, MIN_NEARBY, K_FALLBACK = 2.0, 3, 5

app = Flask(__name__, static_folder=None)
signer = URLSafeTimedSerializer(os.environ.get("SECRET_KEY", "dev-secret-change-me"))

# ---------------- data ----------------
def _load(name):
    with open(os.path.join(DATA, name), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

POINTS = [(float(r["latitude"]), float(r["longitude"]), r["time_of_day"], r["safety_level"])
          for r in _load("coimbatore_crime_dataset.csv")]
AREAS = [{"name": r["name"], "lat": float(r["latitude"]), "lon": float(r["longitude"])}
         for r in _load("areas.csv")]

def haversine(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(math.radians, (lat1, lon1, lat2, lon2))
    a = math.sin((lat2-lat1)/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin((lon2-lon1)/2)**2
    return 2 * math.asin(math.sqrt(a)) * 6371

def _vote(neigh):
    scores = {}
    for d, lvl in neigh:
        scores[lvl] = scores.get(lvl, 0) + 1 / (d + 0.001)
    return max(scores, key=scores.get)

def predict_safety(lat, lon, time_of_day):
    """Distance-weighted vote of nearby points; falls back to k nearest if area is sparse."""
    for pool in ([p for p in POINTS if p[2] == time_of_day], POINTS):
        dist = sorted((haversine(lat, lon, p[0], p[1]), p[3]) for p in pool)
        near = [x for x in dist if x[0] <= RADIUS_KM]
        if len(near) >= MIN_NEARBY:
            return _vote(near), sum(1 for _, l in near if l == "Unsafe")
    near = dist[:K_FALLBACK]
    return _vote(near), sum(1 for _, l in near if l == "Unsafe")

# ---------------- user storage (Upstash Redis on Vercel, /tmp file locally) ----------------
KV_URL, KV_TOKEN = os.environ.get("KV_REST_API_URL"), os.environ.get("KV_REST_API_TOKEN")
TMP_FILE = os.path.join("/tmp", "wsr_users.json")

def _kv(cmd):
    req = urllib.request.Request(KV_URL, data=json.dumps(cmd).encode(), method="POST",
          headers={"Authorization": f"Bearer {KV_TOKEN}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=8) as r:
        return json.loads(r.read())["result"]

def get_user(email):
    if KV_URL:
        v = _kv(["GET", "user:" + email]); return json.loads(v) if v else None
    try:
        with open(TMP_FILE) as f: return json.load(f).get(email)
    except (FileNotFoundError, ValueError): return None

def put_user(email, rec):
    if KV_URL: _kv(["SET", "user:" + email, json.dumps(rec)]); return
    try:
        with open(TMP_FILE) as f: db = json.load(f)
    except (FileNotFoundError, ValueError): db = {}
    db[email] = rec
    with open(TMP_FILE, "w") as f: json.dump(db, f)

def make_token(email): return signer.dumps(email)

def auth(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        tok = request.headers.get("Authorization", "").replace("Bearer ", "")
        try: request.user = signer.loads(tok, max_age=7 * 86400)
        except (BadSignature, SignatureExpired): return jsonify(error="Please log in again"), 401
        return fn(*a, **kw)
    return wrapper

# ---------------- routes ----------------
@app.post("/api/signup")
def signup():
    d = request.get_json(force=True, silent=True) or {}
    name, email, pw = (d.get("name") or "").strip(), (d.get("email") or "").strip().lower(), d.get("password") or ""
    if not name or "@" not in email or len(pw) < 6:
        return jsonify(error="Enter name, a valid email and a password of 6+ characters"), 400
    if get_user(email): return jsonify(error="This email is already registered. Log in instead."), 409
    put_user(email, {"name": name, "hash": generate_password_hash(pw)})
    return jsonify(token=make_token(email), name=name)

@app.post("/api/login")
def login():
    d = request.get_json(force=True, silent=True) or {}
    email, pw = (d.get("email") or "").strip().lower(), d.get("password") or ""
    u = get_user(email)
    if not u or not check_password_hash(u["hash"], pw):
        return jsonify(error="Wrong email or password"), 401
    return jsonify(token=make_token(email), name=u["name"])

@app.get("/api/config")
@auth
def config():
    return jsonify(azureKey=os.environ.get("AZURE_MAPS_KEY", ""))

@app.get("/api/areas")
@auth
def areas(): return jsonify(AREAS)

@app.post("/api/predict_batch")
@auth
def predict_batch():
    d = request.get_json(force=True, silent=True) or {}
    tod = d.get("time_of_day", "Afternoon")
    out = []
    for p in (d.get("points") or [])[:300]:
        lvl, inc = predict_safety(float(p["lat"]), float(p["lon"]), tod)
        out.append({"res": lvl, "incident_count": inc})
    return jsonify(results=out)

@app.get("/api/health")
def health(): return jsonify(ok=True, points=len(POINTS), areas=len(AREAS))

# static files for local dev only (Vercel serves /public itself)
@app.get("/")
@app.get("/<path:p>")
def local_static(p="index.html"):
    return send_from_directory(PUBLIC, p)

if __name__ == "__main__":
    app.run(port=5001, debug=True)
