# Kaggle の GPU で動く画像生成スクリプト（GitHub Actions から job.json を埋め込んで送る）
import json, os, subprocess, sys, time
JOB = json.loads(r'''__JOB__''')
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "diffusers>=0.30", "transformers", "accelerate", "safetensors"], check=True)
import torch
from diffusers import StableDiffusionXLPipeline, DPMSolverMultistepScheduler
t0 = time.time()
model = JOB.get("model", "RunDiffusion/Juggernaut-XL-v9")
pipe = StableDiffusionXLPipeline.from_pretrained(model, torch_dtype=torch.float16, variant="fp16", use_safetensors=True)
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
json.dump({"model": model, "items": log, "sec": time.time() - t0}, open("/kaggle/working/out/log.json", "w"), ensure_ascii=False, indent=1)
