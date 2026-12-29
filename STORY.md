# 世界の泣ける実話 — 制作の手順（2026-12-29〜）

持ち主の指示：毎日2本（本編＋縦ティザーのセット×2）。持ち主は確認しない。質の低い動画は出さない。費用0円。
**公開前に story/RULES.md（指摘集）を全部満たすこと。** 新しい指摘はすぐ RULES.md に足す。

## 公開時間（日本時間）
| 枠 | 本編（YouTube） | ティザー（ショート＋インスタ） |
|---|---|---|
| 1本目 | 12:00 | 12:30 |
| 2本目 | 18:00 | 21:00 |
制作タスクは毎日 13時台に動き、**翌日**の2枠を作る（1日の余裕を持つ）。

## 1話の作り方
1. **題材**：story/plan.json の `next` から選ぶ。`next` が6本を切ったら、同じ基準（本当にあった話・出典2つ以上・本物の映像や当時の写真が集まりそう・kind を偏らせない・恩返しばかりにしない）で新しい題材を10本調べて足す。直前2話と同じ `kind`（種類）は避ける。恩返しばかりにしない。
   本当にあった話だけ。出典を2つ以上（公的機関・百科事典・博物館・報道）読んで確かめる。
2. **台本の下書き**：story/draft/sNNN_lines.txt（形式は s002・s003 を見る）。
   - `#ch 番号|章名|日時　場所`（冒頭は `#ch ||日時　場所`）、`#title` は冒頭の後。1行＝語り1文、`|beat=秒` は間。
   - 冒頭（つかみ）→ 第一章〜第六章。起承転結：背景 → 絶望 → 救い → 勇気ある人物 → 大きな感動 → その後。
   - 2300〜2600字（本編 9〜10分、8分以上）。1行45字まで。語尾は「〜た」「〜たんだ」。
   - 出典の無い台詞を「」で作らない（伝聞は「〜という」「〜といわれている」）。
3. **校閲役**：Agent ツール（general-purpose）に、RULES.md と下書きだけを渡して校閲させる（制作に関わっていない目）。
   指摘（語り口・読み・構成・事実・長さ）を直す。
4. **素材**：story/footage/sNNN_queries.json（Pixabay）と sNNN_commons.json（当時の写真）を作り、
   footage_search.yml（spec, branch）で集める。候補のサムネを一覧画像にして**全部目で見て**選ぶ。
   - CG・イラスト・AI画像・現代の物（送電線・現代の服や車・ロゴ）が入ったものは使わない。
   - 当時の写真は PD / CC0 だけ。story/footage/wm/ に置き、sources.json に出典を足す。label に「何の写真か（年）」。
   - ほかの話で使った映像は使ってよいが、1本の2割まで（story/footage/used.json）。
5. **台本 JSON**：`python3 tools/draft_to_film.py 下書き story/sNNN_film.json 声の置き換え.json`
   - 声の置き換え：読み間違えやすい人名・地名だけひらがなに（年・月は数字のまま。ひらがなにすると声が高く跳ねる）。
   - **各行の shots は、その行の語りに合う映像を1つずつ選ぶ**（夜は夜・冬は冬・人の話には人の写真。章の候補を順に回すのは禁止）。選んだ映像は大きめの一覧にして全部見る。
   - 各行に shots（px か wm）、各章に card_shot、title_shot、series・title・film_title・film_subtitle・tagline・hashtags・credits・sources（name/url）・tags・teaser_title・readings を入れる（s002・s003 が見本）。
   - 音楽 story/sNNN_music.json：music/full の Scott Buckley の曲から場面に合わせて選ぶ。前の話と同じ並びにしない。
6. **縦ティザー**：`python3 tools/make_teaser.py story/sNNN_film.json "引きの1文" 終わりの映像px 曲 秒 引きの曲 秒`
   出てきた改行を見て、語の途中で切れている行は手で直す。
7. **サムネ**：story/thumb/sNNN.json を作り `python3 tools/poster.py story/thumb/sNNN.json story/thumb/sNNN_long.jpg`。
   当時の写真・国旗や象徴になる物・題名を大きく。出来上がりを目で見て、要素が隠れていないか確かめる。
8. **作る**：story_film.yml（ep=台本）を本編とティザーそれぞれで実行。中で tools/qa_film.py（自動チェック）が動き、
   不合格なら実行が失敗になる（その動画は投稿ワークフローが受け付けない）。
   結果とカット一覧は qa-sNNN_film / qa-sNNN_teaser_film ブランチ（report.md, sheet_*.jpg）。
9. **確認**：report.md の不合格・注意を読む。カット一覧（sheet_*.jpg）を Agent ツールの確認役に RULES.md と一緒に見せ、
   CG・現代の物・場面と合わない映像・字幕の読みにくさを探させる。直したら作り直す。
10. **投稿**（合格した物だけ）：
    - 本編：yt_film_upload.yml（run_id, at=YYYY-MM-DDTHH:MM, thumb=sNNN_long.jpg, ep=story/sNNN_film.json）
    - 動画IDは postlog.json に記録される。
    - ティザー：teaser_post.yml（run_id, at, video_id=本編のID, name=sNNN_teaser, ep=story/sNNN_film.json）
11. **記録**：story/footage/used.json に使った映像を、story/plan.json の done に題材を足して push。

## 演出（泣ける作りにする）— 2026-12-29 持ち主「盛り上がりに欠ける。史実は曲げず、演出で御涙頂戴に」
史実は変えない。**語りの順番・間・音・文字の見せ方**で感情を動かす。毎話かならず入れる：
1. **人に寄せる**：数字や出来事だけで終わらせない。名前・年齢・家族・手紙・最後の言葉など、1人の人の具体を必ず語る（出典があるものだけ）。視聴者がその人を好きになってから山場に入る。
2. **伏線と呼応**：冒頭の映像・言葉を、最後にもう一度出して意味を変える（例：冒頭のロウソク → 最後に同じロウソク）。
3. **絶望を深く**：救いの前に「もうだめだ」を2〜3行かけて積む。数字（気温・人数・日数）で重さを出す。
4. **静寂（台本の行に "hush_before": 2〜3）**：山場の直前で音楽を消し、黒い画面で間をとる。
5. **決めの1行（"slow": true, "big": true）**：いちばん泣ける1〜3行は、ゆっくり語り、字幕を画面の真ん中に大きく出す。
6. **音楽の盛り上がり**：山場の行から、曲のいちばん盛り上がる所（start 秒）を "gain": 1.3 で入れる（story/sNNN_music.json の from_say）。
7. **その後の一言**：最後に「その人がその後どうなったか」を短く。悲しい話は悲しいまま、救いのある話は救いで終える。
8. **余韻（台本に "outro_hold": 3）**：最後の行のあと、黒と静寂で3秒置いてからクレジットへ。
- 台本の校閲役には、この8つが入っているか・山場で泣けるかも見させる。
- 縦ティザーは冒頭2.6秒に題名を大きく出す（インスタの表紙になる。黒い表紙にしない）。

## 道具のメモ
- 声：AivisSpeech「阿井田 茂 Heavy」。エンジンは 44.1kHz で出させ、ノイズ除去＋11kHz より上を切ってから整える（make_story_film.py の FILM_VOICE）。
  声の高さは1行ずつ測り、本文より12%以上高い行は自動で読み直す。
- 映像：1920x1080、2.39:1 のレターボックス。字幕は明朝。ショートは 1080x1920。
- footage_search.yml の Commons 検索は1つの spec に検索語を8個くらいまで（18個入れたら途中で止まり1時間以上返らなかった 2026-12-29）。Commons は短い英語の語（人名・"Apollo 13 launch" など）がよく当たる。
- GitHub API で workflow_dispatch するときは "Content-Type: application/json"。
- daily.yml・long.yml は止めたまま。Secrets・Buffer・SNS のアカウント設定に触れない。お金のかかることはしない。
