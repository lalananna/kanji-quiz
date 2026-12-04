"""AivisSpeech Engine で、自然な話し方の声サンプルを作る（AivisHub の人気モデルもいくつか入れる）"""
import json, os, urllib.parse, urllib.request

URL = os.environ.get("AIVIS_URL", "http://127.0.0.1:10101")
LINES = [
    "……ん？　あ、おはよ。",
    "ねえねえ、これ何？　……え、食べれるの？",
    "ふふっ、地球って、ほんと変なとこだね。",
]


def req(path, data=None, method="GET", raw=False, timeout=300):
    r = urllib.request.Request(URL + path, data=data, method=method,
                               headers={"Content-Type": "application/json"} if data is not None else {})
    b = urllib.request.urlopen(r, timeout=timeout).read()
    return b if raw else (json.loads(b) if b else None)


def hub(path):
    r = urllib.request.Request("https://api.aivis-project.com" + path, headers={"User-Agent": "kanji-quiz-sample"})
    return json.load(urllib.request.urlopen(r, timeout=60))


# AivisHub でダウンロード数の多いモデルを探して、いくつか入れる
installed = []
try:
    res = hub("/v1/aivm-models/search?sort=download&limit=30")
    models = res.get("aivm_models", res if isinstance(res, list) else [])
    print("AivisHub 人気モデル:")
    for m in models:
        lic = {k: v for k, v in m.items() if "licen" in k.lower()}
        print(" ", m.get("name"), "|", lic, "|", m.get("aivm_model_uuid"), "| DL", m.get("total_download_count"))
    if models:
        print("項目:", sorted(models[0].keys()))
        print("例:", json.dumps({k: v for k, v in models[0].items() if "licen" in k.lower() or "commercial" in k.lower()}, ensure_ascii=False))
    WANT = [w for w in os.environ.get("WANT", "").split(",") if w]
    for m in models:
        if WANT and m.get("name") not in WANT:
            continue
        if len(installed) >= 8:
            break
        uuid = m["aivm_model_uuid"]
        try:
            req(f"/aivm_models/install?url={urllib.parse.quote(f'https://api.aivis-project.com/v1/aivm-models/{uuid}/download?model_type=AIVMX')}",
                data=b"", method="POST", timeout=900)
            installed.append(m.get("name"))
            print("入れた:", m.get("name"), json.dumps({k: v for k, v in m.items() if "licen" in k.lower()}, ensure_ascii=False))
        except Exception as e:
            print("入れられない:", m.get("name"), e)
except Exception as e:
    print("AivisHub 検索に失敗:", e)

speakers = req("/speakers")
os.makedirs("voice_samples", exist_ok=True)
n = 0
for sp in speakers:
    if os.environ.get("ONLY_NEW") and sp["name"] in ("まお", "コハク"):
        continue
    for st in sp["styles"][:2]:
        n += 1
        parts = []
        for line in LINES:
            q = req(f"/audio_query?text={urllib.parse.quote(line)}&speaker={st['id']}", data=b"", method="POST")
            parts.append(req(f"/synthesis?speaker={st['id']}", data=json.dumps(q).encode(), method="POST", raw=True))
        for k, wav in enumerate(parts):
            open(f"voice_samples/{n:02d}_{k}.wav", "wb").write(wav)
        name = f"{n:02d}_{sp['name']}_{st['name']}".replace("/", "_").replace(" ", "")
        open(f"voice_samples/{n:02d}.name", "w").write(name)
        print("作成:", name)
