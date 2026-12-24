"""Gera personagens e animacoes no PixelLab. A chave vem dos secrets e nunca e impressa nem salva."""
import base64, os, json, time, urllib.request, urllib.error, io, zipfile
D = "pixellab"; API = "https://api.pixellab.ai/v2"
NAMES = ["PIXELLAB_API_KEY","PIXL_API_KEY","PIXLAB_API_KEY","PIXELAB_API_KEY","PIXELLAB","PIXLAB","PIXELLAB_KEY","PIXL_KEY"]
st_f = f"{D}/estado.json"; st = json.load(open(st_f)) if os.path.exists(st_f) else {}
st["log"] = []; st.setdefault("chars", {}); st.setdefault("anims", {}); st.setdefault("imgs", {})
def save(): json.dump(st, open(st_f, "w"), indent=1, ensure_ascii=False)
def log(m): print(m, flush=True); st["log"].append(str(m)[:500]); save()
key = None
def call(m, p, body=None, raw=False):
    r = urllib.request.Request(API + p, method=m, data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "create-video/1.0"})
    try:
        with urllib.request.urlopen(r, timeout=120) as x: d = x.read(); return x.status, d if raw else json.loads(d)
    except urllib.error.HTTPError as e: return e.code, e.read()[:400].decode("utf8", "replace")
def wait(j, lim=1200):
    t = time.time()
    while time.time() - t < lim:
        s, r = call("GET", f"/background-jobs/{j}")
        if s == 200 and r["status"] in ("completed", "failed"):
            if r["status"] == "failed": log(f"falhou: {str(r.get('last_response'))[:300]}")
            return r["status"] == "completed"
        time.sleep(8)
    log("demorou demais"); return False
have = [(n, os.environ.get(f"K{i+1}", "").strip()) for i, n in enumerate(NAMES)]; have = [h for h in have if h[1]]
if not have: log("SEM CHAVE: nenhum secret encontrado com os nomes " + ", ".join(NAMES)); raise SystemExit(1)
for n, k in have:
    key = k; s, r = call("GET", "/balance"); log(f"secret {n}: saldo HTTP {s}")
    if s == 200: break
else: log(f"CHAVE RECUSADA: {r}"); raise SystemExit(1)
log({"creditos_usd": r.get("credits", {}).get("usd"), "plano": (r.get("subscription") or {}).get("plan"), "geracoes": (r.get("subscription") or {}).get("generations")})
P = json.load(open(f"{D}/pedidos.json")); jobs = []
for n, c in P["chars"].items():
    if n in st["chars"]: continue
    s, r = call("POST", "/create-character-v3", c)
    if s >= 300: log(f"{n}: HTTP {s} {r}"); continue
    if wait(r["background_job_id"]): st["chars"][n] = r["character_id"]; log(f"{n}: ok")
for n, a in P["anims"].items():
    ch = n.split("/")[0]
    if n in st["anims"] or ch not in st["chars"]: continue
    s, r = call("POST", "/animate-character", {**a, "character_id": st["chars"][ch]})
    if s >= 300: log(f"{n}: HTTP {s} {r}"); continue
    if all([wait(j) for j in r["background_job_ids"]]): st["anims"][n] = r.get("animation_group_id"); log(f"{n}: ok")
def saldo():
    s, r = call("GET", "/balance"); return (r.get("subscription") or {}).get("generations") if s == 200 else None
os.makedirs(f"{D}/img", exist_ok=True)
for n, b in P.get("imgs", {}).items():
    if n in st["imgs"]: continue
    if (saldo() or 0) < 1: log("sem geracoes"); break
    s, r = call("POST", "/create-image-pixen", b)
    if s >= 300: log(f"{n}: HTTP {s} {r}"); continue
    open(f"{D}/img/{n}.png", "wb").write(base64.b64decode(r["image"]["base64"].split(",")[-1])); st["imgs"][n] = 1; log(f"{n}: ok, restam {saldo()}")
for n, i in st["chars"].items():
    s, z = call("GET", f"/characters/{i}/zip", raw=True)
    if s == 200: zipfile.ZipFile(io.BytesIO(z)).extractall(f"{D}/{n}")
    else: log(f"zip {n}: {s}")
s, r = call("GET", "/balance"); log({"saldo_final": r.get("credits", {}).get("usd"), "geracoes": (r.get("subscription") or {}).get("generations")} if s == 200 else s)
