#!/usr/bin/env python3
"""英語字幕のチェック（2026-12-30）。ネイティブ向けの英語として正しいかを機械で確かめる。
  python3 tools/en_check.py story/en/s008.json [出力フォルダ]
- LanguageTool（英語の文法・つづり・言い回しの校正。オープンソース、米国英語）で全行を見る
- 字幕の決まり（Netflix の英語字幕の基準に近いもの）：1行90文字以内、文の頭は大文字、文末の記号、二重の空白、日本語の混入
- 人名・地名などの固有名詞はつづりチェックから外す（story/en/names.txt に足せる）
終わりに検査結果を en_report.md に書き、問題があれば終了コード1"""
import json, os, re, sys
src = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 else "."
os.makedirs(out, exist_ok=True)
d = json.load(open(src, encoding="utf-8"))
import subprocess
_name = os.path.basename(src)[:-5]
_r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "screen_strings.py"), _name, "--check"], capture_output=True, text=True)
screen_miss = [x for x in _r.stdout.splitlines() if x.strip()]
items = [(f"画面「{k}」", v) for k, v in d.get("screen", {}).items()] + [("title", d.get("title", "")), ("head", d.get("head", "")), ("question", d.get("question", "")),
         ("next_reason", d.get("next_reason", ""))] + [(f"chapter{i+1}", c) for i, c in enumerate(d.get("chapters", []))] + \
        [(f"行{i}", t) for i, t in enumerate(d.get("lines", []))]
names = set()
np_ = os.path.join(os.path.dirname(src), "names.txt")
if os.path.exists(np_):
    names = {w.strip() for w in open(np_, encoding="utf-8") if w.strip()}
fails, warns = list(screen_miss), []
for k, t in items:
    if not t.strip():
        fails.append(f"{k}：空"); continue
    if re.search(r"[ぁ-んァ-ン一-龥]", t):
        fails.append(f"{k}：日本語が混ざっている「{t}」")
    if "  " in t:
        fails.append(f"{k}：空白が2つ続いている「{t}」")
    if k.startswith("行"):
        if len(t) > 90: fails.append(f"{k}：90文字を超える（{len(t)}文字）「{t}」")
        if t[0].islower() and not t.startswith(("...", "…")): warns.append(f"{k}：小文字で始まる「{t}」")
        if not re.search(r"[.!?…\"”'):]$", t): warns.append(f"{k}：文末に句読点が無い「{t}」")
try:
    import language_tool_python
    tool = language_tool_python.LanguageTool("en-US")
    for k, t in items:
        for m in tool.check(t):
            g = lambda *ns: next((getattr(m, n) for n in ns if hasattr(m, n)), None)   # 版によって名前が違う
            off, ln_ = g("offset"), g("error_length", "errorLength")
            rid, typ = g("rule_id", "ruleId"), g("rule_issue_type", "ruleIssueType")
            bad = t[off:off + ln_]
            if typ == "misspelling" and (bad in names or bad[:1].isupper()):
                continue                       # 固有名詞（人名・地名）はつづり違いとしない
            if rid in ("WHITESPACE_RULE", "EN_QUOTES", "DASH_RULE", "COMMA_PARENTHESIS_WHITESPACE"):
                continue
            msg = f"{k}：{rid}「{bad}」→ {', '.join((g('replacements') or [])[:3]) or '（候補なし）'}　{g('message')}　｜{t}"
            (fails if typ in ("misspelling", "grammar") else warns).append(msg)
    tool.close()
except Exception as ex:
    fails.append(f"LanguageTool が動かない：{ex}")
rep = [f"# 英語字幕のチェック：{os.path.basename(src)}", "", f"不合格 {len(fails)}　注意 {len(warns)}", "", "## 不合格"] + \
      [f"- {x}" for x in fails] + ["", "## 注意"] + [f"- {x}" for x in warns]
open(os.path.join(out, "en_report.md"), "w", encoding="utf-8").write("\n".join(rep))
print("\n".join(rep))
sys.exit(1 if fails else 0)
