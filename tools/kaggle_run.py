"""job.json を埋め込んだスクリプトを Kaggle に送り、GPU で実行して、結果をダウンロードする。
  python3 tools/kaggle_run.py kaggle/gen_images.py edo/jobs/test.json outdir
環境変数 KAGGLE_API_TOKEN, KAGGLE_USERNAME。
"""
import json, os, subprocess, sys, tempfile, time

script, job, out = sys.argv[1], sys.argv[2], sys.argv[3]
user = os.environ["KAGGLE_USERNAME"]
JOBD = json.load(open(job, encoding="utf-8"))
slug = JOBD.get("slug", "edo-gen")
d = tempfile.mkdtemp()
code = open(script, encoding="utf-8").read().replace("__JOB__", open(job, encoding="utf-8").read())
open(os.path.join(d, "run.py"), "w", encoding="utf-8").write(code)
json.dump({"id": f"{user}/{slug}", "title": slug, "code_file": "run.py", "language": "python",
           "kernel_type": "script", "is_private": True, "enable_gpu": JOBD.get("gpu", True), "enable_internet": True,
           **({"machine_shape": JOBD.get("machine", "NvidiaTeslaT4")} if JOBD.get("gpu", True) else {}),
           "dataset_sources": [], "competition_sources": [], "kernel_sources": []},
          open(os.path.join(d, "kernel-metadata.json"), "w"))


def k(*a, check=True):
    r = subprocess.run(["kaggle", *a], capture_output=True, text=True)
    print("$ kaggle", " ".join(a), "\n", r.stdout[-2000:], r.stderr[-2000:], flush=True)
    if check and r.returncode:
        sys.exit(r.returncode)
    return r


k("quota", check=False)   # 今週の GPU の残り時間（順番待ちが続くときの確認用）
# 順番待ちのまま止まった自分の古いカーネルを消してから送る（job の "delete_before": ["slug", ...]）
for old in JOBD.get("delete_before", []):
    k("kernels", "delete", f"{user}/{old}", "-y", check=False)
FETCH = os.environ.get("KAGGLE_FETCH_ONLY") == "1"   # 送らずに、前に送ったものの結果だけを待って受け取る
r = k("kernels", "status", f"{user}/{slug}", check=False) if FETCH else k("kernels", "push", "-p", d)
if not FETCH and "error" in (r.stdout + r.stderr).lower():
    print("::error::Kaggle に送れませんでした：" + (r.stdout + r.stderr).strip()[-300:])
    sys.exit(1)
time.sleep(5 if FETCH else 60)
t0 = time.time()
while time.time() - t0 < JOBD.get("wait", 5400):
    r = k("kernels", "status", f"{user}/{slug}", check=False)
    s = (r.stdout + r.stderr).lower()
    if "complete" in s or "error" in s or "cancel" in s:
        break
    time.sleep(45)
os.makedirs(out, exist_ok=True)
k("kernels", "output", f"{user}/{slug}", "-p", out, "--force", check=False)
print(os.listdir(out))
