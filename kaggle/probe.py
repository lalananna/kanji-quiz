import json,os
JOB = """__JOB__"""
os.makedirs("/kaggle/working",exist_ok=True)
open("/kaggle/working/ok.txt","w").write("ok")
print("probe ok")
