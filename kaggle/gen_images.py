# Kaggle の GPU で動く画像生成スクリプト（GitHub Actions から job.json を埋め込んで送る）
import json, os, subprocess, sys, time
JOB = json.loads(r'''__JOB__''')
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "diffusers>=0.30", "transformers", "accelerate", "safetensors"], check=True)
import torch
from diffusers import StableDiffusionXLPipeline, DPMSolverMultistepScheduler
t0 = time.time()
DEF_MODEL = JOB.get("model", "RunDiffusion/Juggernaut-XL-v9")
model = DEF_MODEL
os.makedirs("/kaggle/working/out", exist_ok=True)
log = []
pipe, cur = None, None


def load_pipe(m, sched):
    try:
        p = StableDiffusionXLPipeline.from_pretrained(m, torch_dtype=torch.float16, variant="fp16", use_safetensors=True)
    except Exception as e:
        print("fp16 variant なし → 通常版を読む:", e)
        p = StableDiffusionXLPipeline.from_pretrained(m, torch_dtype=torch.float16, use_safetensors=True)
    if sched == "euler_a":
        from diffusers import EulerAncestralDiscreteScheduler
        p.scheduler = EulerAncestralDiscreteScheduler.from_config(p.scheduler.config)
    else:
        p.scheduler = DPMSolverMultistepScheduler.from_config(p.scheduler.config, use_karras_sigmas=True)
    return p.to("cuda")


# カットごとに model / scheduler / negative / steps / cfg を変えられる（アニメ絵と実写の食べ物を1回で作る）
items = sorted(JOB["items"], key=lambda it: it.get("model", DEF_MODEL) != DEF_MODEL)
for it in items:
    m = it.get("model", DEF_MODEL)
    sched = it.get("scheduler", JOB.get("scheduler"))
    if (m, sched) != cur:
        if pipe is not None:
            del pipe
            torch.cuda.empty_cache()
        pipe, cur = load_pipe(m, sched), (m, sched)
    neg = it.get("negative", JOB.get("negative", ""))
    for k in range(it.get("n", 2)):
        seed = it.get("seed", 1000) + k
        g = torch.Generator("cuda").manual_seed(seed)
        im = pipe(prompt=it["prompt"], negative_prompt=neg, width=it.get("w", 832), height=it.get("h", 1216),
                  num_inference_steps=it.get("steps", JOB.get("steps", 30)), guidance_scale=it.get("cfg", JOB.get("cfg", 5.0)),
                  generator=g).images[0]
        fn = f"{it['id']}_{k}.jpg"
        im.save(f"/kaggle/working/out/{fn}", quality=92)
        log.append({"file": fn, "id": it["id"], "seed": seed, "model": m, "prompt": it["prompt"]})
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
if JOB.get("blind_check", True):
    # 目かくしテスト：説明なしで「何が写っているか」を別のAI（Qwen2-VL-2B, Apache-2.0）に答えさせる。
    # 視聴者と同じ条件で、その食べ物・物だと分かるかを確かめるため。item の expect（英単語のリスト）のどれかが答えに入れば合格。
    try:
        import gc
        for _n in ("pipe", "dp"):
            if _n in globals():
                del globals()[_n]
        gc.collect(); torch.cuda.empty_cache()
        from transformers import Qwen2VLForConditionalGeneration, AutoProcessor
        from PIL import Image
        vid = "Qwen/Qwen2-VL-2B-Instruct"
        vlm = Qwen2VLForConditionalGeneration.from_pretrained(vid, torch_dtype=torch.float16, device_map="cuda")
        proc = AutoProcessor.from_pretrained(vid, min_pixels=256 * 28 * 28, max_pixels=640 * 28 * 28)
        Q = ("Look at this image with no other context. In at most 8 words, name the main food or object shown, "
             "as specifically as you can (for example 'grilled eel kabayaki on skewers' or 'raw tuna sashimi').")
        exp = {it["id"]: [w.lower() for w in it.get("expect", [])] for it in JOB["items"]}
        for e in log:
            im = Image.open(f"/kaggle/working/out/{e['file']}").convert("RGB")
            msgs = [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": Q}]}]
            text = proc.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
            inp = proc(text=[text], images=[im], return_tensors="pt").to("cuda")
            out = vlm.generate(**inp, max_new_tokens=24, do_sample=False)
            ans = proc.batch_decode(out[:, inp["input_ids"].shape[1]:], skip_special_tokens=True)[0].strip()
            e["blind"] = ans
            if exp.get(e["id"]):
                e["blind_pass"] = any(w in ans.lower() for w in exp[e["id"]])
            print("blind", e["file"], "→", ans, e.get("blind_pass", ""), flush=True)
    except Exception as ex:
        print("目かくしテストは失敗（絵はそのまま）:", ex, flush=True)
json.dump({"model": model, "items": log, "sec": time.time() - t0}, open("/kaggle/working/out/log.json", "w"), ensure_ascii=False, indent=1)
