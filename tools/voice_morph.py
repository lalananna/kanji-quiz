"""2人の声を混ぜて（モーフィング）＋高さ・抑揚を調整し、オリジナルの声の候補を作る。
混ぜてよい声（各キャラの規約で許可）だけを使う。"""
import json, os, urllib.parse, urllib.request

URL = os.environ.get("VOICEVOX_URL", "http://127.0.0.1:50021")
TEXT = os.environ.get("TEXT") or "おはよう。……ねえ、きょうの空、ちょっとだけ冬のにおいがするね。よし、がんばろっか！"
# 候補：(名前A, スタイルA, 名前B, スタイルB, 混ぜる割合, 高さ, 抑揚, 速さ)
PLAN = json.loads(os.environ.get("PLAN") or "[]")


def get(path):
    return json.load(urllib.request.urlopen(URL + path, timeout=60))


def post(path, data=None, raw=False):
    req = urllib.request.Request(URL + path, data=json.dumps(data).encode() if data is not None else b"",
                                 headers={"Content-Type": "application/json"}, method="POST")
    r = urllib.request.urlopen(req, timeout=180).read()
    return r if raw else json.loads(r)


speakers = get("/speakers")
sid = {}
perm = {}
for sp in speakers:
    p = (sp.get("supported_features") or {}).get("permitted_synthesis_morphing", "?")
    for st in sp["styles"]:
        sid[(sp["name"], st["name"])] = st["id"]
        perm[st["id"]] = (sp["name"], p)
print("混ぜられるか：")
for sp in speakers:
    print(" ", sp["name"], (sp.get("supported_features") or {}).get("permitted_synthesis_morphing"))

os.makedirs("voice_samples", exist_ok=True)
for n, (a, sa, b, sb, rate, pitch, inton, speed) in enumerate(PLAN, 1):
    ia = sid.get((a, sa))
    ib = sid.get((b, sb)) if b else None
    if ia is None or (b and ib is None):
        print("見つからない:", a, sa, b, sb)
        continue
    q = post(f"/audio_query?text={urllib.parse.quote(TEXT)}&speaker={ia}")
    q.update(speedScale=speed, pitchScale=pitch, intonationScale=inton, prePhonemeLength=0.1, postPhonemeLength=0.2)
    try:
        if ib is not None and rate > 0:
            ok = post(f"/morphable_targets", [ia])
            if not ok[0].get(str(ib), {}).get("is_morphable"):
                print(f"混ぜられない組み合わせ: {a}/{sa} × {b}/{sb}")
                continue
            wav = post(f"/synthesis_morphing?base_speaker={ia}&target_speaker={ib}&morph_rate={rate}", q, raw=True)
            label = f"{a}{sa}×{b}{sb}_{int(rate*100)}%"
        else:
            wav = post(f"/synthesis?speaker={ia}", q, raw=True)
            label = f"{a}{sa}"
    except Exception as e:
        print("失敗:", a, b, e)
        continue
    name = f"{n:02d}_{label}_高さ{pitch:+.2f}_抑揚{inton}.wav".replace("/", "_")
    open(os.path.join("voice_samples", name), "wb").write(wav)
    print("作成:", name)
