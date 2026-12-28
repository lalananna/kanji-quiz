#!/usr/bin/env python3
"""ナレーションの声の聞き比べ用サンプルを作る（VOICEVOX の中から落ち着いた語りに向く声）"""
import io, json, os, sys, urllib.parse, urllib.request, wave
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import make_edo3 as E

URL = os.environ["VOICEVOX_URL"]
TEXT = ["九月十六日の夜。和歌山県、紀伊大島の沖。", "激しい波に押されて、船は岩にぶつかりました。",
        "真っ暗な海から、なんとか岸にたどり着いた人たちがいました。", "彼らは、灯台の灯りをたよりに、けわしい崖をよじ登ったのです。"]
WANT = [("青山龍星", ["ノーマル", "しっとり"]), ("麒ヶ島宗麟", ["ノーマル"]), ("雀松朱司", ["ノーマル"]), ("玄野武宏", ["ノーマル", "悲しみ"]),
        ("剣崎雌雄", ["ノーマル"]), ("No.7", ["読み聞かせ", "アナウンス"]), ("白上虎太郎", ["ふつう"]), ("†聖騎士 紅桜†", ["ノーマル"])]
sp = json.load(urllib.request.urlopen(f"{URL}/speakers"))
print([(s["name"], [x["name"] for x in s["styles"]]) for s in sp])
os.makedirs(sys.argv[1], exist_ok=True)
SR = 24000
n = 0
for name, styles in WANT:
    s = next((s for s in sp if s["name"] == name), None)
    if not s:
        continue
    for st in styles:
        sid = next((x["id"] for x in s["styles"] if x["name"] == st), None)
        if sid is None:
            continue
        parts = []
        for t in TEXT:
            q = json.load(urllib.request.urlopen(urllib.request.Request(f"{URL}/audio_query?text={urllib.parse.quote(t)}&speaker={sid}", method="POST")))
            q.update(speedScale=0.95, intonationScale=1.0, prePhonemeLength=0.1, postPhonemeLength=0.1, outputSamplingRate=SR)
            w = urllib.request.urlopen(urllib.request.Request(f"{URL}/synthesis?speaker={sid}", data=json.dumps(q).encode(),
                                                             headers={"Content-Type": "application/json"}, method="POST")).read()
            with wave.open(io.BytesIO(w)) as wf:
                x = np.frombuffer(wf.readframes(wf.getnframes()), "<i2").astype(np.float32) / 32768
            parts += [x / (np.abs(x).max() or 1) * 0.85, np.zeros(int(SR * 0.6), np.float32)]
        v = np.concatenate(parts)
        b = E.bgm_emotional(len(v) / SR)
        if len(b) != len(v):   # make_edo3 の BGM はその SR で作られるので長さを合わせる
            b = np.interp(np.linspace(0, len(b) - 1, len(v)), np.arange(len(b)), b)
        mix = v + b.astype(np.float32) * 0.5
        mix /= max(1.0, np.abs(mix).max() / 0.95)
        n += 1
        fn = os.path.join(sys.argv[1], f"{n:02d}_{name}_{st}.wav".replace("/", "_"))
        with wave.open(fn, "wb") as wf:
            wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR); wf.writeframes((mix * 32767).astype("<i2").tobytes())
        os.system(f'ffmpeg -loglevel error -y -i "{fn}" -b:a 128k "{fn[:-4]}.mp3" && rm "{fn}"')
        print("made", fn)
