#!/usr/bin/env python3
"""ナレーションの声の聞き比べ用サンプルを作る（VOICEVOX の中から落ち着いた語りに向く声）"""
import io, json, os, sys, urllib.parse, urllib.request, wave
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import make_edo3 as E

URL = os.environ["VOICEVOX_URL"]
TRAILER = os.environ.get("TRAILER") == "1"
TEXT = ["九月十六日の夜。和歌山県、紀伊大島の沖。", "激しい波に押されて、船は岩にぶつかりました。",
        "真っ暗な海から、なんとか岸にたどり着いた人たちがいました。", "彼らは、灯台の灯りをたよりに、けわしい崖をよじ登ったのです。"]
WANT_T = [("青山龍星", "ノーマル", -0.10, 0.88), ("青山龍星", "しっとり", -0.10, 0.86), ("玄野武宏", "ノーマル", -0.13, 0.88),
          ("麒ヶ島宗麟", "ノーマル", -0.08, 0.88), ("剣崎雌雄", "ノーマル", -0.12, 0.88), ("雀松朱司", "ノーマル", -0.14, 0.88)]
WANT = [("青山龍星", ["ノーマル", "しっとり"]), ("麒ヶ島宗麟", ["ノーマル"]), ("雀松朱司", ["ノーマル"]), ("玄野武宏", ["ノーマル", "悲しみ"]),
        ("剣崎雌雄", ["ノーマル"]), ("No.7", ["読み聞かせ", "アナウンス"]), ("白上虎太郎", ["ふつう"]), ("†聖騎士 紅桜†", ["ノーマル"])]
sp = json.load(urllib.request.urlopen(f"{URL}/speakers"))
print([(s["name"], [x["name"] for x in s["styles"]]) for s in sp])
os.makedirs(sys.argv[1], exist_ok=True)
SR = 24000
n = 0
if TRAILER:
    TEXT = ["一八九〇年。", "九月十六日、夜。", "嵐の海に、一隻の軍艦が消えた。", "そして、九十五年後。", "その恩は、空から返ってきた。"]
    WANT = [(n, [st]) for n, st, _, _ in WANT_T]
    TUNE = {(n, st): (p, sp) for n, st, p, sp in WANT_T}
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
            if TRAILER:
                pt, spd = TUNE[(name, st)]
                q.update(pitchScale=pt, speedScale=spd, intonationScale=1.25, postPhonemeLength=0.35)
            w = urllib.request.urlopen(urllib.request.Request(f"{URL}/synthesis?speaker={sid}", data=json.dumps(q).encode(),
                                                             headers={"Content-Type": "application/json"}, method="POST")).read()
            with wave.open(io.BytesIO(w)) as wf:
                x = np.frombuffer(wf.readframes(wf.getnframes()), "<i2").astype(np.float32) / 32768
            parts += [x / (np.abs(x).max() or 1) * 0.85, np.zeros(int(SR * 0.6), np.float32)]
        v = np.concatenate(parts)
        b = E.bgm_emotional(len(v) / SR)
        if len(b) != len(v):   # make_edo3 の BGM はその SR で作られるので長さを合わせる
            b = np.interp(np.linspace(0, len(b) - 1, len(v)), np.arange(len(b)), b)
        mix = v + (0 if TRAILER else b.astype(np.float32) * 0.5)
        mix /= max(1.0, np.abs(mix).max() / 0.95)
        n += 1
        fn = os.path.join(sys.argv[1], f"{n:02d}_{name}_{st}.wav".replace("/", "_"))
        with wave.open(fn, "wb") as wf:
            wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR); wf.writeframes((mix * 32767).astype("<i2").tobytes())
        if TRAILER:   # 低音を足し、軽く圧縮して、映画館のような響きを少し
            af = ("highpass=f=45,equalizer=f=110:t=q:w=1.0:g=6,equalizer=f=3200:t=q:w=1.2:g=2.5,"
                  "acompressor=threshold=-20dB:ratio=4:attack=5:release=120:makeup=4,aecho=0.8:0.5:60|110:0.18|0.10,alimiter=limit=0.95")
            os.system(f'ffmpeg -loglevel error -y -i "{fn}" -af "{af}" -b:a 160k "{fn[:-4]}_trailer.mp3" && rm "{fn}"')
        else:
            os.system(f'ffmpeg -loglevel error -y -i "{fn}" -b:a 128k "{fn[:-4]}.mp3" && rm "{fn}"')
        print("made", fn)
