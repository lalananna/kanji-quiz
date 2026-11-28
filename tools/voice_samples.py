"""VOICEVOX エンジンで、かわいい系の声の候補を読み上げて voice_samples/ に保存する"""
import json, os, urllib.parse, urllib.request

URL = os.environ.get("VOICEVOX_URL", "http://127.0.0.1:50021")
TEXT = os.environ.get("TEXT") or "ぷよみだよ！きょうの雑学クイズ、いっしょに考えよう。"
# かわいい系の候補（名前の一部で探す）
WANT = ["春日部つむぎ", "冥鳴ひまり", "四国めたん", "九州そら", "WhiteCUL", "小夜", "春歌ナナ",
        "猫使ビィ", "中国うさぎ", "雨晴はう", "もち子さん", "東北イタコ", "櫻歌ミコ", "ちび式じい"]
STYLES_OK = ["ノーマル", "あまあま", "たのしい", "かわいい", "人間ver.", "ぬいぐるみver."]


def get(path):
    return json.load(urllib.request.urlopen(URL + path, timeout=60))


def post(path, data=None, raw=False):
    req = urllib.request.Request(URL + path, data=json.dumps(data).encode() if data is not None else b"",
                                 headers={"Content-Type": "application/json"}, method="POST")
    r = urllib.request.urlopen(req, timeout=120).read()
    return r if raw else json.loads(r)


os.makedirs("voice_samples", exist_ok=True)
speakers = get("/speakers")
print("使える声:", ", ".join(s["name"] for s in speakers))
n = 0
for sp in speakers:
    if not any(w in sp["name"] for w in WANT) or sp["name"] == "ちび式じい":
        continue
    for st in sp["styles"]:
        if st["name"] not in STYLES_OK:
            continue
        q = post(f"/audio_query?text={urllib.parse.quote(TEXT)}&speaker={st['id']}")
        q["speedScale"] = 1.1
        wav = post(f"/synthesis?speaker={st['id']}", q, raw=True)
        n += 1
        name = f"{n:02d}_{sp['name']}_{st['name']}_id{st['id']}.wav".replace("/", "_")
        open(os.path.join("voice_samples", name), "wb").write(wav)
        print("作成:", name)
