"""鍵（GitHub Secrets の BODY_KEY）で assets/bodies.enc をひらいて assets/bodies/ に置く。
鍵がなければ何もしない（ムキムキは絵のボディになる）。"""
import io, os, tarfile, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
key = os.environ.get("BODY_KEY", "").strip()
src = os.path.join(ROOT, "assets", "bodies.enc")
dst = os.path.join(ROOT, "assets", "bodies")
if not key or not os.path.exists(src):
    print("鍵がないので、写真のボディは使いません")
    sys.exit(0)
from cryptography.fernet import Fernet
data = Fernet(key.encode()).decrypt(open(src, "rb").read())
os.makedirs(dst, exist_ok=True)
with tarfile.open(fileobj=io.BytesIO(data)) as t:
    t.extractall(dst, filter="data")
print("写真のボディを用意しました:", sorted(os.listdir(dst)))
