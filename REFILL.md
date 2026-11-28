# 問題の自動補充手順（Claude の毎週タスク用）

毎週1回、Claude がこの手順で問題ストックを補充する。人の作業は不要。

## 0. 準備
```bash
pip install --break-system-packages -q pyopenjtalk numpy pillow
git pull --rebase
python3 tools/validate.py --stock
```
- 日本時間 10:00〜10:45 は毎日の動画作成（GitHub Actions）が動くので、その時間帯なら終わるまで待ってから push する。

## 1. 補充が必要か判断
- シリーズごとに「残り日数」を見る（`config.json` の各シリーズ。1日の本数＝`post_times` の数）。
- **残り14日分未満**のシリーズだけ、**21日分**になるまで追加する（例：1日2本で残り10日分 → 22本追加）。
- 全シリーズ14日分以上なら、何も変更せずに終了。

## 2. 問題を作る
### 共通ルール
- 1本＝3問。`id` は既存の最大番号の続き（漢字 `031`, `032`…、雑学 `z021`, `z022`…）。
- **使わない話題**：健康・医療・病気・薬・ダイエット・お金・投資・政治・宗教・事件・事故・災害・戦争・特定の企業や人物の評判。
- 子どもから大人まで楽しめる内容。下品・怖い・悲しい内容にしない。
- 既存の問題・テーマと重ならないこと（`validate.py` が漢字と問題文の重複を検出する）。タイトルも既存と変える。
- 1本の中は同じテーマでまとめる（例：「冬の魚の難読漢字」「おにぎりの具の雑学」）。

### 漢字クイズ（quizzes.json）
```json
{"id": "031", "title": "〇〇の難読漢字", "questions": [
  {"kanji": "海月", "answer": "くらげ", "hint": "1行の短いヒント",
   "trivia": "画面に出す豆知識（3行まで）",
   "trivia_voice": "読み上げ用。誤読しやすい漢字はひらがなにする。問題の漢字は書かない"}
]}
```
- 一般的な辞書に載っている標準的な読みだけ。読みが複数あるものは最も一般的な読みを答えにする。
- 難しすぎず、簡単すぎない（「読めそうで読めない」くらい）。
- 由来に説が複数ある場合は「〜といわれます」と書く。

### 雑学クイズ（zatsugaku.json）
```json
{"id": "z021", "type": "zatsugaku", "title": "〇〇の雑学", "questions": [
  {"q": "問題文（3行まで）", "choices": ["A", "B", "C"], "answer": 0,
   "explain": "画面に出す解説（3行まで）",
   "q_voice": "読み上げ用（必要なときだけ）", "choices_voice": ["…", "…", "…"],
   "explain_voice": "読み上げ用"}
]}
```
- **事実は必ず Web 検索で裏付けを取る**（公的機関・百科事典・公式サイトなど信頼できる情報源を優先）。裏付けが取れない・説が割れている問題は使わない。
- 年が変わると変わる数字（人口・ランキング・最新記録など）は避けるか、「2023年時点」のように年を書く。
- 正解の位置（A/B/C）は1本の中でばらけさせる。
- 間違いの選択肢も「ありそう」なものにする。

## 3. チェック
```bash
python3 tools/validate.py --voice
```
- **エラーは0件になるまで直す。**
- 「注意：辞書の読み ≠ 答え」は、答えが一般的な読みなら OK（辞書が別の読みを返しているだけ）。
- `[声]` のカナを全部読み、誤読（例：金星→キンボシ、四角形→シカクガタ、海の幸→ウミノコウ、「は」→ワ）があれば `*_voice` をひらがなで書き直す。
- 新しい問題から1本ずつ、画面を作って目で確認する：
```bash
python3 -c "
import json, make_video as m
b = json.load(open('zatsugaku.json'))  # 漢字なら quizzes.json
q = b[-1]
if q.get('type') == 'zatsugaku':
    m.scene_z_ask(q['questions'][0], 1, 3, 2).save('/tmp/a.png'); m.scene_z_answer(q['questions'][0], 1, 3).save('/tmp/b.png')
else:
    m.scene_ask(q['questions'][0], 1, 3, 2).save('/tmp/a.png'); m.scene_answer(q['questions'][0], 1, 3).save('/tmp/b.png')
"
```

## 4. 保存
```bash
git add quizzes.json zatsugaku.json
git commit -m "問題を補充（漢字 N本 / 雑学 M本）"
git pull --rebase && git push
```
- 変更するのは問題ファイルだけ。他のファイル（プログラム・設定・posted.json）は触らない。
- 最後に、追加した本数・テーマ一覧・補充後の残り日数を報告する。
