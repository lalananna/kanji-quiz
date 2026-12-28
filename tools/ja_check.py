#!/usr/bin/env python3
"""日本語のチェック（声にする前に行う）
1. 文章の校正（textlint）：二重助詞・冗長表現・ら抜き・誤用・読点の多すぎ など → 不合格
2. 読みの照合：日本語の辞書（形態素解析 UniDic）の読みと、音声エンジンが実際に読む読み（モーラ）を1語ずつ比べる。
   食い違った語は全部不合格（声が正しいと確かめたら台本の readings_ok に入れる。声が誤りなら voice をひらがなにする）
3. 声の辞書（story/voice_dict.json）を音声エンジンに登録してから比べる
  python3 tools/ja_check.py 台本.json 出力フォルダ   （AivisSpeech が 127.0.0.1:10101 で動いていること）"""
import difflib, json, os, re, subprocess, sys, tempfile, urllib.parse, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
U = "http://127.0.0.1:10101"


def req(p, data=None, method=None):
    r = urllib.request.Request(U + p, data=data, method=method or ("POST" if data is not None else "GET"),
                               headers={"Content-Type": "application/json"} if data else {})
    return urllib.request.urlopen(r, timeout=300).read()


VOW = {}
for row, v in (("アカサタナハマヤラワガザダバパァャ", "ア"), ("イキシチニヒミリギジヂビピィ", "イ"), ("ウクスツヌフムユルグズヅブプゥュヴ", "ウ"),
               ("エケセテネヘメレゲゼデベペェ", "エ"), ("オコソトノホモヨロヲゴゾドボポォョ", "オ")):
    for ch in row: VOW[ch] = v


def norm(s):
    """長音・ウ・イの書き方の違いをそろえる（トーキョー＝トオキョオ）"""
    out = []
    for ch in s:
        prev = VOW.get(out[-1]) if out else None
        if ch == "ー" and prev: ch = prev
        elif ch == "ウ" and prev == "オ": ch = "オ"
        elif ch == "イ" and prev == "エ": ch = "エ"
        elif ch == "ヲ": ch = "オ"
        out.append(ch)
    return "".join(out)


def main():
    ep_path, outd = sys.argv[1], sys.argv[2]
    os.makedirs(outd, exist_ok=True)
    ep = json.load(open(ep_path, encoding="utf-8"))
    fails, warns = [], []
    # ---- 1. textlint
    tl = os.path.join(ROOT, "tools", "textlint")
    if os.path.isdir(os.path.join(tl, "node_modules")):
        tmp = os.path.join(tl, "_script.txt")
        open(tmp, "w", encoding="utf-8").write("\n\n".join(l["say"] for l in ep["lines"]) + "\n")
        r = subprocess.run(["npx", "--no-install", "textlint", "--format", "json", tmp], cwd=tl, capture_output=True, text=True)
        try:
            for m in json.loads(r.stdout)[0]["messages"]:
                i = (m["line"] - 1) // 2
                msg = m["message"].split("\n")[0]
                (warns if m["ruleId"] in ("ja-no-successive-word",) else fails).append(f"行{i}: 文章（{m['ruleId']}）{msg}　「{ep['lines'][i]['say']}」")
        except Exception as e:
            fails.append(f"textlint が動かない: {e} {r.stderr[:300]}")
        os.remove(tmp)
    else:
        fails.append("textlint が入っていない（tools/textlint で npm install）")
    # ---- 2. 声の辞書を登録
    vd = os.path.join(ROOT, "story", "voice_dict.json")
    if os.path.exists(vd):
        for w in json.load(open(vd, encoding="utf-8")):
            q = urllib.parse.urlencode({"surface": w["surface"], "pronunciation": w["pron"], "accent_type": w.get("accent", 0), "word_type": w.get("type", "PROPER_NOUN")})
            try: req("/user_dict_word?" + q, b"")
            except Exception as e: warns.append(f"声の辞書に登録できない {w['surface']}: {e}")
    # ---- 3. 読みの照合
    import fugashi
    tg = fugashi.Tagger()
    sid = next(x["id"] for s in json.loads(req("/speakers")) if s["name"] == "阿井田 茂" for x in s["styles"] if x["name"] == "Heavy")
    # 声が正しいと確かめた読み「語:声の読み」（例 "数:カズ"）。語と読みの両方が合う時だけ通す
    ok = set(ep.get("readings_ok", []))
    rows = []
    for i, ln in enumerate(ep["lines"]):
        text = ln.get("voice") or ln["say"]
        q = json.loads(req(f"/audio_query?text={urllib.parse.quote(text)}&speaker={sid}", b""))
        eng = re.sub(r"[^ァ-ヴー]", "", "".join(m["text"] for ap in q["accent_phrases"] for m in ap["moras"]))   # 間の記号は除く
        dic, spans = "", []
        for w in tg(text):
            pron = w.feature.pron if w.feature.pron not in (None, "*") else None
            if w.feature.pos1 == "補助記号": continue
            st = len(dic)
            dic += pron or ""
            spans.append((st, len(dic), w.surface, pron, w.feature.pos2))
        a, b = norm(dic), norm(eng)
        rows.append({"i": i, "text": text, "dict": dic, "engine": eng})
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if op == "equal": continue
            if {a[i1:i2], b[j1:j2]} <= {"ッポ", "ホ"}: continue   # 日本：ニッポン／ニホン
            if {a[i1:i2], b[j1:j2]} <= {"ユ", "イ"}: continue     # いう：ユー／イウ
            hit = [s for s in spans if (s[0] < i2 and s[1] > i1) or (i1 == i2 and s[0] <= i1 <= s[1])]
            if any(s[3] is None for s in hit) or any(re.search(r"[0-9０-９]", s[2]) for s in hit):
                continue                         # 数字は辞書に読みが無いので比べない（数字の読みは qa の READINGS で見る）
            after_num = [k for k, s in enumerate(spans) if s in hit and k > 0 and re.search(r"[0-9０-９]", spans[k - 1][2])]
            if after_num and len(hit) == 1:
                continue                         # 数字の後の助数詞（1人＝ヒトリ など）は数字ごと読みが変わるので比べない
            words = "".join(s[2] for s in hit) or "?"
            msg = f"行{i}: 読み「{words}」辞書={a[i1:i2] or '（無し）'}／声={b[j1:j2] or '（無し）'}　〔{text}〕"
            # 食い違いは全部止める（2026-12-29「敵同士」を「かたどうし」と読んだ）。
            # 声が正しいと確かめた語は台本の readings_ok に入れる。声が間違いなら voice をひらがなにして直す
            if f"{words}:{b[j1:j2]}" in ok or f"{words}:{b[max(0,j1-3):j2+3]}" in ok or any(f"{words}:{r}" in ok and r in b for r in [x.split(':',1)[1] for x in ok if x.startswith(words + ':')]):
                continue
            fails.append(msg + ("　※人名・地名" if any(s[4] == "固有名詞" for s in hit) else ""))
    json.dump(rows, open(os.path.join(outd, "readings.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    with open(os.path.join(outd, "ja_report.md"), "w", encoding="utf-8") as f:
        f.write(f"# 日本語のチェック {os.path.basename(ep_path)}\n\n## 不合格 {len(fails)}\n" + "".join(f"- {x}\n" for x in fails) +
                f"\n## 確認が必要（読みの食い違い・文章の注意） {len(warns)}\n" + "".join(f"- {x}\n" for x in warns))
    print(open(os.path.join(outd, "ja_report.md"), encoding="utf-8").read())
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
