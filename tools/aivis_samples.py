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
        lic = m.get("license_type") or m.get("license")
        print(" ", m.get("name"), "|", lic, "|", m.get("aivm_model_uuid"), "| DL", m.get("total_download_count"))
    for m in models:
        lic = str(m.get("license_type") or m.get("license") or "")
        if "ACML" not in lic and "CC0" not in lic:
            continue
        if len(installed) >= 7:
            break
        uuid = m["aivm_model_uuid"]
        try:
            req(f"/aivm_models/install?url={urllib.parse.quote(f'https://api.aivis-project.com/v1/aivm-models/{uuid}/download?model_type=AIVMX')}",
                data=b"", method="POST", timeout=900)
            installed.append(m.get("name"))
            print("入れた:", m.get("name"), lic)
        except Exception as e:
            print("入れられない:", m.get("name"), e)
except Exception as e:
    print("AivisHub 検索に失敗:", e)

speakers = req("/speakers")
os.makedirs("voice_samples", exist_ok=True)
n = 0
for sp in speakers:
    for st in sp["styles"][:3]:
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
