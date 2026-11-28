"""問題ファイルの自動チェック：漢字の辞書読みと答えが一致するか、音声の読みを表示"""
import json, re, sys, pyopenjtalk
def kata(s): return "".join(chr(ord(c)+96) if "ぁ"<=c<="ゖ" else c for c in s)
bank = json.load(open(sys.argv[1] if len(sys.argv)>1 else "quizzes.json", encoding="utf-8"))
bad = 0
for qz in bank:
    for q in qz["questions"]:
        r = pyopenjtalk.g2p(q["kanji"], kana=True)
        n=lambda x: re.sub("[ーウオイ]","",x)
        ok = n(r) == n(kata(q["answer"]))
        print(("OK  " if ok else "要確認"), qz["id"], q["kanji"], q["answer"], "辞書:", r)
        bad += not ok
        print("     声:", pyopenjtalk.g2p(q.get("trivia_voice", q["trivia"]), kana=True))
print("要確認:", bad)
