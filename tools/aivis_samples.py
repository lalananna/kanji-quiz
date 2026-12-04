"""AivisSpeech Engine で、自然で幼い声のサンプルを作る。
AivisHub で「少女・幼い」系のモデルを探して入れ、さらに既存の声を高めにした版も作る。"""
import json, os, urllib.parse, urllib.request

URL = os.environ.get("AIVIS_URL", "http://127.0.0.1:10101")
LINES = ["……ん？　あ、おはよ。", "ねえねえ、これ何？　……え、食べれるの？", "ふふっ、地球って、ほんと変なとこだね。"]


def req(path, data=None, method="GET", raw=False, timeout=300, ctype="application/json"):
    r = urllib.request.Request(URL + path, data=data, method=method, headers={"Content-Type": ctype} if data is not None else {})
    b = urllib.request.urlopen(r, timeout=timeout).read()
    return b if raw else (json.loads(b) if b else None)


def hub(path):
    r = urllib.request.Request("https://api.aivis-project.com" + path, headers={"User-Agent": "kanji-quiz-sample"})
    return json.load(urllib.request.urlopen(r, timeout=60))


found = {}
for kw in ["少女", "幼い", "ロリ", "子供", "女の子", "かわいい", "ショタ"]:
    try:
        res = hub(f"/v1/aivm-models/search?keyword={urllib.parse.quote(kw)}&sort=download&limit=15")
        for m in res.get("aivm_models", []):
            found.setdefault(m["aivm_model_uuid"], m)
    except Exception as e:
        print("検索失敗", kw, e)
cands = sorted(found.values(), key=lambda m: -m.get("total_download_count", 0))
print("候補:")
for m in cands[:25]:
    lic = [f.get("license_type") for f in m.get("model_files", [])]
    print(" ", m["name"], "| DL", m.get("total_download_count"), "| tags", [t.get("name") for t in m.get("tags", [])][:6], "| license", lic,
          "|", m["aivm_model_uuid"])

installed = []
for m in cands:
    if len(installed) >= 6:
        break
    tags = " ".join(t.get("name", "") for t in m.get("tags", []))
    if any(w in tags for w in ("男性", "ショタ", "男の子", "おじ")):
        continue
    url = f"https://api.aivis-project.com/v1/aivm-models/{m['aivm_model_uuid']}/download?model_type=AIVMX"
    try:
        req("/aivm_models/install", data=urllib.parse.urlencode({"url": url}).encode(), method="POST", timeout=900,
            ctype="application/x-www-form-urlencoded")
        installed.append(m["name"])
        print("入れた:", m["name"], [f.get("license_type") for f in m.get("model_files", [])])
    except Exception as e:
        body = getattr(e, "read", lambda: b"")()[:300]
        print("入れられない:", m["name"], e, body)

speakers = req("/speakers")
os.makedirs("voice_samples", exist_ok=True)
n = 0
plans = []
for sp in speakers:
    if sp["name"] in ("まお", "コハク"):
        st = next((s for s in sp["styles"] if "あまあま" in s["name"]), sp["styles"][0])
        for pitch in (0.06, 0.12):
            plans.append((sp["name"], st, pitch))
    else:
        for st in sp["styles"][:2]:
            plans.append((sp["name"], st, 0.0))
for name, st, pitch in plans:
    n += 1
    parts = []
    try:
        for line in LINES:
            q = req(f"/audio_query?text={urllib.parse.quote(line)}&speaker={st['id']}", data=b"", method="POST")
            q["pitchScale"] = pitch
            parts.append(req(f"/synthesis?speaker={st['id']}", data=json.dumps(q).encode(), method="POST", raw=True))
    except Exception as e:
        print("失敗:", name, st["name"], e)
        continue
    for k, wav in enumerate(parts):
        open(f"voice_samples/{n:02d}_{k}.wav", "wb").write(wav)
    label = f"{n:02d}_{name}_{st['name']}" + (f"_高め{int(pitch*100)}" if pitch else "")
    open(f"voice_samples/{n:02d}.name", "w").write(label.replace("/", "_").replace(" ", ""))
    print("作成:", label)
