import json, os, platform, subprocess
JOB = json.loads(r'''__JOB__''')
os.makedirs("/kaggle/working/out", exist_ok=True)
info = {"python": platform.python_version()}
try:
    info["gpu"] = subprocess.run(["nvidia-smi", "-L"], capture_output=True, text=True).stdout
except Exception as e:
    info["gpu"] = str(e)
json.dump(info, open("/kaggle/working/out/hello.json", "w"))
print(info)
