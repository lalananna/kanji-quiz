#!/usr/bin/env python3
"""サウンドノベル用：女の幽霊の絵を作る（2027-01-02。持ち主の許可済み）
  使う絵のAI：Stable Diffusion XL 1.0（OpenRAIL++-M。商用可）＋ LCM-LoRA（OpenRAIL++-M）。少ない手数で作れるので、CPUでも1枚数分。
  決まり：日本人の女。黒髪ロングのストレート。白い着物。にんまり笑う。既存の作品の人物（貞子など）をまねない。肌の露出なし。"""
import os, sys, json, torch
from diffusers import StableDiffusionXLPipeline, LCMScheduler
OUT = sys.argv[1]; GROUP = int(sys.argv[2]) if len(sys.argv) > 2 else 0
os.makedirs(OUT, exist_ok=True)
torch.set_num_threads(os.cpu_count() or 4)
pipe = StableDiffusionXLPipeline.from_pretrained("stabilityai/stable-diffusion-xl-base-1.0", torch_dtype=torch.float32, use_safetensors=True)
pipe.load_lora_weights("latent-consistency/lcm-lora-sdxl", weight_name="pytorch_lora_weights.safetensors"); pipe.fuse_lora()
pipe.scheduler = LCMScheduler.from_config(pipe.scheduler.config)
pipe.set_progress_bar_config(disable=True)
NEG = ("blonde, brown hair, western, european, caucasian, cartoon, anime, illustration, 3d render, cgi, painting, "
       "nude, cleavage, revealing, text, watermark, logo, multiple people, extra fingers, deformed")
BASE = ("vintage 35mm film photograph, grainy, underexposed, japanese horror film still, "
        "a pale japanese woman ghost in a plain white kimono, very long straight jet black hair hanging down, ")
SHOTS = {  # 場面ごとの絵（横長 1344x768）
    "grin_close": "extreme close-up of her face, black hair parting over one eye, wide unnatural grin, thin lips stretched, staring straight at camera, pitch dark background",
    "corridor":   "standing at the far end of a dark old japanese wooden inn corridor, hair covering her face, only faint moonlight, shoji doors",
    "mirror":     "her grinning face reflected in an old dusty mirror in a dark tatami room, the viewer's shoulder in the foreground, dim candle light",
    "window":     "her pale face pressed against a rain streaked window at night, grinning, black hair stuck to the glass, dark seaside town behind",
    "oshiire":    "peeking from the gap of a half-open japanese closet sliding door in darkness, one wide eye and a grin visible through black hair",
    "bath":       "standing in an old tiled japanese bathroom at night, steam, long wet black hair over her face, faint grin, flickering bulb",
    "floor":      "her pale hands and black hair reaching up from between broken wooden floorboards in darkness, top-down view",
    "ferry":      "seen through the window of a small ferry cabin at dawn, she sits alone among empty seats, grinning at the viewer, black hair",
}
if os.environ.get("GRIN"):                  # 2027-01-02：笑顔が出なかったので、笑顔を主役にした追加分
    BASE = ("vintage 35mm film photograph, grainy, underexposed, japanese horror film still, "
            "a smiling pale japanese woman ghost with an unnaturally wide creepy grin, smiling with thin stretched lips, narrowed eyes, "
            "very long straight jet black hair, plain white kimono, ")
    SHOTS = {"grin_face": "close-up face, black hair hanging over half of her face, grinning at the camera, dark room",
             "grin_behind": "her grinning face looming just behind the shoulder of a frightened young japanese man, dark tatami room, candle light",
             "grin_window": "her grinning face pressed against a dark rainy window at night, black hair stuck to the glass",
             "grin_dark": "her grinning face emerging from total darkness, only her face and hair lit by faint light"}
names = list(SHOTS); mine = names[GROUP::4] if GROUP < 4 else names
res = []
for nm in mine:
    for seed in ((11, 22) if os.environ.get("GRIN") else (11, 22, 33)):
        g = torch.Generator().manual_seed(seed + GROUP * 100)
        img = pipe(prompt=BASE + SHOTS[nm], negative_prompt=NEG, num_inference_steps=6, guidance_scale=float(os.environ.get("CFG", "1.5")),
                   width=1344, height=768, generator=g).images[0]
        fn = f"{nm}_{seed}.png"; img.save(os.path.join(OUT, fn)); res.append(fn); print("作った", fn, flush=True)
json.dump(res, open(os.path.join(OUT, f"list{GROUP}.json"), "w"))
