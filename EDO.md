# 「江戸の常識」制作・投稿の手順（毎日のタスクが読む）

2026-12-12 から、持ち主の指示で **投稿枠はしばらく全部「江戸の常識」に使う**。
クイズ（daily.yml）・総集編（long.yml）・アニメは止めている（ワークフローを無効化済み。勝手に有効に戻さない）。

## 目標と枠
- 1日2本：**12:00 と 19:00（日本時間）**に、YouTube ショートと Instagram リールの両方へ。
- YouTube は Buffer 経由で1日2本まで。postlog.json を見て、その日の YouTube がすでに2本ならその日は入れない。
- 予約は **2日先まで**を埋めておく（Kaggle の順番待ちに備える）。埋まっていれば作らずに終わる。

## 品質のきまり（持ち主の評価軸：「テンポが悪い・暗い・ファーストビューのキャッチがない」は不合格）
1. **0秒目のつかみ**：特大テロップ（punch）と声で、常識がひっくり返る一言から入る（例「大トロ＝ゴミ!?」）。2行目で「なぜ？」と問いを立てる。
2. **テンポ**：1文は32字以内、1文ごとに絵が変わる。全体 30〜45 秒。12〜14文。
3. **明るさ**：絵は昼・明るい・色鮮やか。夜や暗い場面は使わない（必要でも明るい室内に）。
4. **事実**：事実を言う文は、信頼できる出典2つ以上（WebSearch / WebFetch で読んで確かめる）。確かめきれない説は「といわれます」。健康・医療・事件・政治・宗教は扱わない。数字（値段・年号）は出典にあるものだけ。
5. **時代考証**：絵に江戸にない物（レモン・ブロッコリー・トマト・ガラス瓶・電線・洋装など）、芸者風の厚化粧、鎧・忍者が写っていたら使わない。庶民はちょんまげ・木綿の着物。
6. **AI表示**：画面と概要欄に「映像はAIによる再現イメージ」（make_edo3.py が自動で入れる）。
7. **最後**：「次回：○○」で終わる。次回の題材は実際に次に作る話にする。

## 1話の作り方
1. **題材を決める**：edo/plan.json の未使用の題材から順に（なければ追加：食・仕事・お金・暮らし・娯楽・旅・季節行事で、「今と逆」「意外」な話を選ぶ）。参考：伸びる型は「江戸の○○が意外すぎる」「江戸では○○がゴミ/タダ/禁止だった」。既存チャンネルの台本・題名の丸写しはしない。
2. **調べる**：WebSearch で2つ以上の出典を読み、事実をメモ。
3. **台本**：edo/epNNN.json を ep001.json と同じ形で書く（no, title, punch[2], topline, next, sources, lines[{say, voice, style, caption, shots[], sources[] or fact:false, end}]）。voice は読み間違いしやすい語をひらがなに。
4. **台本チェック**：`python3 tools/edo_check.py edo/epNNN.json` が OK になるまで直す（この時点では絵がないので「絵がない」エラーだけは無視してよい）。
5. **絵の指示文**：edo/jobs/epNNN.json を ep001b.json と同じ形で（slug は "edo-epNNN"、各カット n=2、明るい昼・写真・江戸の指定、negative はそのまま）。
6. **絵を作る**：kaggle_gen.yml を workflow_dispatch（inputs: script=kaggle/gen_images.py, job=edo/jobs/epNNN.json, branch=edo-epNNN-img, fetch_only=0）。終わったら branch を clone。順番待ちが60分を超えたら、slug を変えて送り直す。
7. **絵を選ぶ**：一覧画像を作って目で見て、カットごとに良い方を選ぶ（上の5に当たるものは捨てる。両方だめなら指示文を直して作り直す）。選んだ jpg と _depth.png を edo/ai/epNNN/ に置き、台本の "pick" に書く。
8. **動画**：edo_sample.yml（inputs: ep=edo/epNNN.json）→ branch edo-sample の edo.mp4 と edo.json。台本チェックが動画の長さまで OK であること。
9. **目で確認**：数カ所のコマを抜いて、つかみ・明るさ・文字の重なり・変な絵がないか見る。だめなら直して作り直す。
10. **公開置き場へ**：docs/videos/edo_epNNN.mp4 と .json にコピーして push。
11. **予約**：edo_post.yml（inputs: file=docs/videos/edo_epNNN.mp4, at=YYYY-MM-DDTHH:MM）。YouTube・Instagram の両方 OK を確認。

## 記録
- edo/plan.json に使った題材と予約日時を書く。
- 成績は stats.json（series「江戸の常識」）で見る。週1の振り返りで、伸びた題材の傾向を plan.json の題材選びに反映する。
