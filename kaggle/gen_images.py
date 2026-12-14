# Kaggle の GPU で動く画像生成スクリプト（GitHub Actions から job.json を埋め込んで送る）
import json, os, subprocess, sys, time
JOB = json.loads(r'''__JOB__''')
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "diffusers>=0.30", "transformers", "accelerate", "safetensors"], check=True)
import torch
from diffusers import StableDiffusionXLPipeline, DPMSolverMultistepScheduler
t0 = time.time()
model = JOB.get("model", "RunDiffusion/Juggernaut-XL-v9")
try:
    pipe = StableDiffusionXLPipeline.from_pretrained(model, torch_dtype=torch.float16, variant="fp16", use_safetensors=True)
except Exception as e:
    print("fp16 variant なし → 通常版を読む:", e)
    pipe = StableDiffusionXLPipeline.from_pretrained(model, torch_dtype=torch.float16, use_safetensors=True)
if JOB.get("scheduler") == "euler_a":
    from diffusers import EulerAncestralDiscreteScheduler
    pipe.scheduler = EulerAncestralDiscreteScheduler.from_config(pipe.scheduler.config)
else:
    pipe.scheduler = DPMSolverMultistepScheduler.from_config(pipe.scheduler.config, use_karras_sigmas=True)
pipe = pipe.to("cuda")
os.makedirs("/kaggle/working/out", exist_ok=True)
log = []
neg = JOB.get("negative", "")
for it in JOB["items"]:
    for k in range(it.get("n", 2)):
        seed = it.get("seed", 1000) + k
        g = torch.Generator("cuda").manual_seed(seed)
        im = pipe(prompt=it["prompt"], negative_prompt=neg, width=it.get("w", 832), height=it.get("h", 1216),
                  num_inference_steps=JOB.get("steps", 30), guidance_scale=JOB.get("cfg", 5.0), generator=g).images[0]
        fn = f"{it['id']}_{k}.jpg"
        im.save(f"/kaggle/working/out/{fn}", quality=92)
        log.append({"file": fn, "id": it["id"], "seed": seed, "prompt": it["prompt"]})
        print(fn, round(time.time() - t0), "s", flush=True)
if JOB.get("depth", True):
    # 奥行き（立体的に動かすため）。Depth Anything V2 Small（Apache-2.0）
    del pipe
    torch.cuda.empty_cache()
    from transformers import pipeline as hfpipe
    from PIL import Image
    dp = hfpipe("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf", device=0)
    for e in log:
        im = Image.open(f"/kaggle/working/out/{e['file']}")
        d = dp(im)["depth"].resize(im.size)
        d.save(f"/kaggle/working/out/{e['file'][:-4]}_depth.png")
        print("depth", e["file"], flush=True)
json.dump({"model": model, "items": log, "sec": time.time() - t0}, open("/kaggle/working/out/log.json", "w"), ensure_ascii=False, indent=1)
