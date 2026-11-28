"""問題ファイルのチェック。
  python3 tools/validate.py            全体チェック（エラーがあれば終了コード1）
  python3 tools/validate.py --voice    新しい問題の読み上げ（カナ）も表示
  python3 tools/validate.py --stock    シリーズごとの残り本数・日数だけ表示
チェック内容: 形式 / ID重複 / 漢字・問題の重複 / 漢字の辞書読み / 画面からのはみ出し
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)


def load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except FileNotFoundError:
        return d


def stock():
    import run_daily
    posted = set(load("posted.json", []))
    rows = []
    for s in run_daily.series_list():
        b = load(s["bank"], [])
        left = len([q for q in b if q["id"] not in posted])
        rows.append((s, left, left // len(s["post_times"])))
    return rows


def main():
    show_voice = "--voice" in sys.argv
    if "--stock" in sys.argv:
        for s, left, days in stock():
            print(f"{s['name']}: 残り {left} 本 / 約 {days} 日分（{s['bank']}）")
        return

    import pyopenjtalk
    from PIL import Image, ImageDraw
    import make_video as m

    d = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    errors, warns = [], []
    ids = set()
    seen_kanji, seen_q, seen_title = {}, {}, {}
    posted = set(load("posted.json", []))

    def kata(s):
        return "".join(chr(ord(c) + 96) if "ぁ" <= c <= "ゖ" else c for c in s)

    def norm(x):
        return re.sub("[ーウオイ]", "", x)

    import run_daily
    for s in run_daily.series_list():
        bank = load(s["bank"], [])
        for qz in bank:
            qid = qz.get("id")
            where = f"{s['bank']} {qid}"
            if not qid or qid in ids:
                errors.append(f"{where}: ID が空か重複")
            ids.add(qid)
            if qz.get("title") in seen_title:
                warns.append(f"{where}: タイトルが {seen_title[qz['title']]} と同じ")
            seen_title[qz.get("title")] = qid
            qs = qz.get("questions", [])
            if len(qs) != 3:
                errors.append(f"{where}: 問題は3問にしてください（今 {len(qs)} 問）")
            is_new = qid not in posted
            for i, q in enumerate(qs, 1):
                w = f"{where} 第{i}問"
                if qz.get("type") == "zatsugaku":
                    for k in ("q", "choices", "answer", "explain"):
                        if k not in q:
                            errors.append(f"{w}: {k} がありません")
                    if len(q.get("choices", [])) != 3 or q.get("answer") not in (0, 1, 2):
                        errors.append(f"{w}: 選択肢は3つ、answer は 0/1/2")
                        continue
                    if "choices_voice" in q and len(q["choices_voice"]) != 3:
                        errors.append(f"{w}: choices_voice は3つ")
                    key = re.sub(r"\W", "", q["q"])
                    if key in seen_q:
                        errors.append(f"{w}: 同じ問題が {seen_q[key]} にあります")
                    seen_q[key] = w
                    # レイアウト（問題3行まで・解説3行まで・選択肢が縮みすぎない）
                    if len(m.wrap(d, q["q"], m.font(m.SANS, 62), m.W - 260)) > 3:
                        errors.append(f"{w}: 問題文が長すぎます（3行まで）")
                    if len(m.wrap(d, q["explain"], m.font(m.SANS_B, 42), m.W - 260)) > 3:
                        errors.append(f"{w}: 解説が長すぎます（3行まで）")
                    for c in q["choices"]:
                        if m.fit(d, c, m.SANS_B, 50, m.W - 90 - 230).size < 38:
                            errors.append(f"{w}: 選択肢「{c}」が長すぎます")
                    texts = [q.get("q_voice", q["q"])] + q.get("choices_voice", q["choices"]) + [q.get("explain_voice", q["explain"])]
                else:
                    for k in ("kanji", "answer", "hint", "trivia"):
                        if k not in q:
                            errors.append(f"{w}: {k} がありません")
                    if "kanji" not in q:
                        continue
                    if q["kanji"] in seen_kanji:
                        errors.append(f"{w}: 漢字「{q['kanji']}」は {seen_kanji[q['kanji']]} で使用済み")
                    seen_kanji[q["kanji"]] = w
                    r = pyopenjtalk.g2p(q["kanji"], kana=True)
                    if norm(r) != norm(kata(q["answer"])) and is_new:
                        warns.append(f"{w}: 「{q['kanji']}」辞書の読み {r} ≠ 答え {q['answer']}（別の読みならOK。要確認）")
                    if len(m.wrap(d, q["trivia"], m.font(m.SANS_B, 46), m.W - 260)) > 3:
                        errors.append(f"{w}: 豆知識が長すぎます（3行まで）")
                    if len(m.wrap(d, "ヒント：" + q["hint"], m.font(m.SANS_B, 54), 10_000)) and \
                            d.textlength("ヒント：" + q["hint"], font=m.font(m.SANS_B, 54)) > m.W - 120:
                        errors.append(f"{w}: ヒントが長すぎます（1行に収める）")
                    texts = [q["answer"], q.get("trivia_voice", q["trivia"])]
                    if q["kanji"] in q.get("trivia_voice", q["trivia"]):
                        warns.append(f"{w}: 読み上げ文に問題の漢字がそのまま入っています（読みがネタバレ/誤読の恐れ）")
                if show_voice and is_new:
                    print(f"[声] {w}: " + " ／ ".join(pyopenjtalk.g2p(t, kana=True) for t in texts))

    for s, left, days in stock():
        print(f"{s['name']}: 残り {left} 本 / 約 {days} 日分")
    for x in warns:
        print("注意:", x)
    for x in errors:
        print("エラー:", x)
    print(f"エラー {len(errors)} 件 / 注意 {len(warns)} 件")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
