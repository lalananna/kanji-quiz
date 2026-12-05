# 宇宙人ポラ シーズン1（全10話）シナリオ

## 1. ネタ出し（各話3案 → 採用案に★）

| 話 | 案A | 案B | 案C | 採用理由 |
|---|---|---|---|---|
| 1 | ★目覚ましを警報と勘違い／目覚まし型UFOが鳴る | 掃除機を怪物と勘違い／UFOが吸われかける | インターホンを母星の通信と勘違い／UFOが玄関に来る | 毎朝の音で誰でも分かる。光る→UFOのルールを1本で見せられる |
| 2 | ★「充電してきな」でUFOに充電される／満タンで跳ねる | 自撮りを分身の術と勘違い／UFOも自撮り | 「手洗って」で顔まで洗う／UFOが洗車される | スマホの電池マークは万国共通。ポラが元気になる絵が分かりやすい |
| 3 | ★「温度上げて」でリモコンを高く上げる／部屋ごと宇宙へ→寒い | 体温計を勝負と勘違い／UFOが温度で負ける | 加湿器を火事と勘違い／UFOが放水 | 言葉のズレが一瞬で分かり、「寒くなった」で落ちる |
| 4 | ★「ゴミ出しといて」で宇宙に出す／袋が返品される | ゴミ分別をパズルと勘違い／UFOが全部くっつける | 「燃えるゴミ」を燃やそうとする／UFOが消火 | 「出す」の取り違えが単純。返品オチが音なしで分かる |
| 5 | ★「見ちゃだめ」でアホ毛がのぞく／UFOものぞく | 宅配便を母星の荷物と勘違い／UFOが受け取る | 「ないしょ」を何かの呪文と勘違い | 10話の伏線（箱）を自然に置ける。アホ毛ネタが絵で分かる |
| 6 | ★「おやすみ」で電源オフ／UFOも消灯 | 歯みがきを武器の手入れと勘違い | 布団を巣と勘違い／UFOに布団がかかる | 10話で正しく使い直せる。二人の距離が縮む回にできる |
| 7 | ★アホ毛が勝手に光って止まらない／大きいUFOのお迎え | 母星から手紙（チラシと勘違い） | 窓の外の空が勝手に宇宙になる | 1話の「止める」と対になり、転の始まりがはっきりする |
| 8 | ★地球のおみやげを全部持って帰ろうとする | 荷造りで冷蔵庫に入る | お別れ会を誕生日と勘違い | これまでの小物を回収できる。「あした」で引きが作れる |
| 9 | ★別れのあいさつ練習→「いってきます」は帰ってくる言葉 | 置き手紙を書こうとして字が宇宙語 | 同居人の写真を撮ろうとする | 1語でポラの本心に気づかせられる。セリフが短い |
| 10 | ★合鍵をもらう→UFOに「おやすみ」→「ただいま」 | UFOに同居人も乗せようとする | 一度帰って次の日に戻ってくる | 3話（温度）と6話（おやすみ）を正しく使う形で回収できる |

## 2. 全10話一覧

| 話 | タイトル | 起承転結 | 15文字の要約 | オチの絵 | 次の話への引き |
|---|---|---|---|---|---|
| 1 | 目覚まし | 起 | 目覚ましを警報と思う宇宙人 | 窓の外で巨大目覚ましUFOが鳴る | 「止める」が分からないまま |
| 2 | じゅうでん | 起 | 充電を本当にされる宇宙人 | UFOのビームで満タンになり跳ねる | 同居人の言葉をまっすぐ受け取る |
| 3 | 温度上げて | 承 | リモコンを高く上げる宇宙人 | 部屋ごと宇宙へ→「寒くなった」 | リモコン＝あったかくなるやつ |
| 4 | ゴミ出し | 承 | ゴミを宇宙に出す宇宙人 | ゴミ袋が空から返品される | 宇宙船の出番が大きくなる |
| 5 | 見ちゃだめ | 承 | アホ毛でのぞく宇宙人 | 箱型UFOまで窓からのぞく | 同居人が箱を棚に隠す（伏線） |
| 6 | おやすみ | 承 | おやすみで電源が切れる宇宙人 | UFOまで明かりを消して寝る | 初めて正しい「おやすみ」 |
| 7 | とまらない | 転 | アホ毛が勝手に光り出す | 大きな宇宙船のお迎え | 「…帰るの？」に答えられない |
| 8 | おみやげ | 転 | 地球の物を全部持ち帰りたい | 遠くの宇宙船と黙る二人 | 「あした」 |
| 9 | いってきます | 転 | お別れの言葉を練習する | 「帰ってくるやつ」→お迎え到着 | 宇宙船が窓の外に来た |
| 10 | ただいま | 結 | 合鍵をもらって地球に残る | UFOに「おやすみ」→「ただいま」「おかえり」 | （最終回） |

## 3. 各話のJSON
※ `prop`（その話の小物）、`ufo_shape`（宇宙船の形）、`ufo_light`（宇宙船の明かり）、`note`（演出メモ）は、制作のための追加メモです。

### 第1話「目覚まし」

```json
{"title": "目覚まし", "no": 1, "fps": 15, "scene": "room2", "shots": [{"dur": 1.5, "cam": "obj", "sfx": [["beep", 0.1]], "fx": ["lines"], "prop": "alarm"}, {"dur": 2.0, "cam": "close", "expr": "surprise", "ahoge": "pin", "fx": ["lines"], "say": {"who": "pola", "text": "きけん！", "voice": "きけん！", "at": 0.3}}, {"dur": 3.5, "cam": "wide", "expr": "serious", "ahoge": "spin", "glow": 1, "sky": "space", "ufo": [0, 1], "sfx": [["rumble", 0.0]], "fx": ["shake"], "say": {"who": "roomie", "text": "また光ってる…", "voice": "また、ひかってる……", "at": 1.0}}, {"dur": 3.0, "cam": "lowufo", "expr": "surprise", "ahoge": "pin", "glow": 1, "sky": "space", "ufo": [1, 1], "ufo_shape": "alarm", "sfx": [["bigchin", 0.3]], "fx": ["flash", "shake"]}, {"dur": 2.5, "cam": "close", "expr": "serious", "ahoge": "pin", "sky": "space", "ufo": [1, 1], "say": {"who": "pola", "text": "母星もきけんだって", "voice": "ぼせいも、きけんだって。", "at": 0.3}}, {"dur": 2.5, "cam": "mid", "expr": "blank", "ahoge": "question", "sky": "space", "ufo": [1, 1], "say": {"who": "roomie", "text": "止めればいいの", "voice": "とめれば、いいの。", "at": 0.4}}, {"dur": 2.0, "cam": "close", "expr": "think", "ahoge": "question", "sky": "space", "ufo": [1, 1], "say": {"who": "pola", "text": "とめる…？", "voice": "とめる……？", "at": 0.3}}, {"dur": 3.0, "cam": "wide", "expr": "smile", "ahoge": "boing", "glow": 1, "sky": "day", "ufo": [1, 0], "sfx": [["sparkle", 0.2]]}, {"dur": 1.5, "cam": "obj", "sfx": [["beep", 0.1]], "prop": "alarm"}]}
```

音なしチェック：OK：目覚まし→光る→巨大目覚ましUFO、が絵だけで分かる

### 第2話「じゅうでん」

```json
{"title": "じゅうでん", "no": 2, "fps": 15, "scene": "room2", "shots": [{"dur": 1.5, "cam": "obj", "sfx": [["beep", 0.2]], "prop": "phone_low"}, {"dur": 2.5, "cam": "mid", "expr": "sad", "motion": "droop", "ahoge": "droop", "say": {"who": "pola", "text": "ポラ、電池ない…", "voice": "ぽら、でんち、ない……", "at": 0.4}}, {"dur": 2.5, "cam": "close", "expr": "think", "ahoge": "question", "say": {"who": "roomie", "text": "充電してきな", "voice": "じゅうでん、してきな。", "at": 0.3}}, {"dur": 2.0, "cam": "close", "expr": "serious", "ahoge": "pin", "say": {"who": "pola", "text": "じゅうでん、する", "voice": "じゅうでん、する。", "at": 0.3}}, {"dur": 2.5, "cam": "low", "expr": "serious", "ahoge": "spin", "glow": 1, "sfx": [["sparkle", 0.2]], "fx": ["lines"]}, {"dur": 3.5, "cam": "wide", "expr": "surprise", "ahoge": "pin", "glow": 1, "sky": "space", "ufo": [0, 1], "ufo_shape": "charger", "sfx": [["rumble", 0.0]], "fx": ["shake"]}, {"dur": 2.5, "cam": "lowufo", "expr": "happy", "motion": "bounce", "ahoge": "boing", "glow": 1, "sky": "space", "ufo": [1, 1], "sfx": [["sparkle", 0.3]], "fx": ["flash"]}, {"dur": 2.0, "cam": "mid", "expr": "laugh", "motion": "bounce", "ahoge": "boing", "sky": "space", "ufo": [1, 1], "say": {"who": "pola", "text": "まんたん！", "voice": "まんたん！", "at": 0.2}}, {"dur": 3.0, "cam": "wide", "expr": "blank", "ahoge": "question", "sky": "day", "ufo": [1, 0], "say": {"who": "roomie", "text": "…寝ろって意味", "voice": "……ねろって、いみ。", "at": 0.8}}, {"dur": 1.5, "cam": "obj", "sfx": [["beep", 0.2]], "prop": "phone_low"}]}
```

音なしチェック：OK：電池マーク→しおれる→ビーム→跳ねる

### 第3話「温度上げて」

```json
{"title": "温度上げて", "no": 3, "fps": 15, "scene": "room2", "shots": [{"dur": 1.5, "cam": "obj", "sfx": [["beep", 0.1]], "prop": "remote"}, {"dur": 3.0, "cam": "wide", "expr": "normal", "look": [0.3, 0], "say": {"who": "roomie", "text": "さむい。温度上げて", "voice": "さむい。おんど、あげて。", "at": 0.3}}, {"dur": 1.8, "cam": "close", "expr": "serious", "ahoge": "pin", "say": {"who": "pola", "text": "まかせて", "voice": "まかせて。", "at": 0.2}}, {"dur": 2.0, "cam": "obj", "ahoge": "pin", "prop": "remote_on_ahoge", "sfx": [["sparkle", 0.3]], "note": "リモコンをアホ毛のてっぺんに乗せて高く上げている"}, {"dur": 2.5, "cam": "close", "expr": "blank", "ahoge": "question", "say": {"who": "roomie", "text": "……そうじゃない", "voice": "……そうじゃない。", "at": 0.5}}, {"dur": 2.5, "cam": "low", "expr": "serious", "ahoge": "spin", "glow": 1, "fx": ["lines"], "say": {"who": "pola", "text": "もっと上げる", "voice": "もっと、あげる。", "at": 0.3}}, {"dur": 3.5, "cam": "wide", "expr": "surprise", "ahoge": "pin", "glow": 1, "sky": "space", "ufo": [0, 1], "ufo_shape": "remote", "sfx": [["rumble", 0.0]], "fx": ["shake"], "note": "部屋ごと宇宙まで持ち上げられる"}, {"dur": 2.5, "cam": "lowufo", "expr": "laugh", "ahoge": "boing", "glow": 1, "sky": "space", "ufo": [1, 1], "fx": ["flash"], "sfx": [["bigchin", 0.3]]}, {"dur": 2.5, "cam": "mid", "expr": "blank", "ahoge": "droop", "sky": "space", "ufo": [1, 1], "say": {"who": "roomie", "text": "…寒くなった", "voice": "……さむく、なった。", "at": 0.6}}, {"dur": 1.5, "cam": "obj", "sfx": [["beep", 0.1]], "sky": "day", "prop": "remote"}]}
```

音なしチェック：OK：リモコンがアホ毛に乗っている絵で「上げた」と分かる

### 第4話「ゴミ出し」

```json
{"title": "ゴミ出し", "no": 4, "fps": 15, "scene": "room2", "shots": [{"dur": 1.5, "cam": "obj", "sfx": [["rip", 0.1]], "prop": "trash_bag"}, {"dur": 3.0, "cam": "wide", "expr": "normal", "look": [0.3, -0.1], "say": {"who": "roomie", "text": "ゴミ、出しといて", "voice": "ごみ、だしといて。", "at": 0.3}}, {"dur": 2.2, "cam": "close", "expr": "think", "ahoge": "question", "say": {"who": "pola", "text": "外に出す…", "voice": "そとに、だす……", "at": 0.3}}, {"dur": 2.5, "cam": "low", "expr": "serious", "ahoge": "spin", "glow": 1, "sfx": [["sparkle", 0.2]], "fx": ["lines"]}, {"dur": 3.5, "cam": "wide", "expr": "happy", "ahoge": "pin", "glow": 1, "sky": "space", "ufo": [0, 1], "ufo_shape": "trash_can", "sfx": [["rumble", 0.0]], "fx": ["shake"], "note": "ゴミ袋がビームで吸い上げられる"}, {"dur": 2.5, "cam": "lowufo", "expr": "smile", "ahoge": "boing", "glow": 1, "sky": "space", "ufo": [1, 1], "sfx": [["sparkle", 0.3]], "fx": ["flash"]}, {"dur": 2.2, "cam": "close", "expr": "smile", "ahoge": "pin", "sky": "space", "ufo": [1, 1], "say": {"who": "pola", "text": "ちゃんと出した", "voice": "ちゃんと、だした。", "at": 0.2}}, {"dur": 2.8, "cam": "mid", "expr": "blank", "ahoge": "question", "sky": "space", "ufo": [1, 1], "say": {"who": "roomie", "text": "…宇宙に出さないで", "voice": "……うちゅうに、ださないで。", "at": 0.4}}, {"dur": 1.8, "cam": "obj", "sky": "day", "ufo": [1, 0], "sfx": [["rip", 0.4]], "prop": "trash_bag", "note": "ゴミ袋が空から落ちて戻ってくる（分別されてないので返品）"}]}
```

音なしチェック：OK：ゴミ袋が吸われて落ちてくるのが見える

### 第5話「見ちゃだめ」

```json
{"title": "見ちゃだめ", "no": 5, "fps": 15, "scene": "room2", "shots": [{"dur": 1.5, "cam": "obj", "sfx": [["sparkle", 0.1]], "prop": "gift_box"}, {"dur": 3.2, "cam": "wide", "expr": "normal", "look": [0.3, 0], "say": {"who": "roomie", "text": "これ、見ちゃだめ", "voice": "これ、みちゃだめ。", "at": 0.4}}, {"dur": 1.8, "cam": "close", "expr": "jito", "ahoge": "pin", "say": {"who": "pola", "text": "見ない", "voice": "みない。", "at": 0.3}}, {"dur": 2.0, "cam": "obj", "ahoge": "question", "prop": "gift_box", "note": "アホ毛だけが箱の方へ曲がってのぞいている"}, {"dur": 2.8, "cam": "mid", "expr": "surprise", "ahoge": "pin", "say": {"who": "roomie", "text": "アホ毛で見ないで", "voice": "あほげで、みないで。", "at": 0.3}}, {"dur": 2.0, "cam": "close", "expr": "sad", "ahoge": "droop", "glow": 1, "say": {"who": "pola", "text": "見てない…", "voice": "みてない……", "at": 0.3}}, {"dur": 3.0, "cam": "lowufo", "expr": "surprise", "ahoge": "pin", "sky": "space", "ufo": [0, 1], "ufo_shape": "gift_box", "sfx": [["rumble", 0.0]], "fx": ["shake"], "note": "箱型の宇宙船も窓からのぞきに来る"}, {"dur": 3.0, "cam": "wide", "expr": "laugh", "ahoge": "boing", "sky": "space", "ufo": [1, 1], "say": {"who": "roomie", "text": "…母星もだめ", "voice": "……ぼせいも、だめ。", "at": 0.6}}, {"dur": 1.5, "cam": "obj", "sky": "day", "ufo": [1, 0], "sfx": [["sparkle", 0.1]], "prop": "gift_box", "note": "同居人が箱を棚の上に隠す（10話の伏線）"}]}
```

音なしチェック：OK：アホ毛だけ箱の方へ曲がる絵が分かる

### 第6話「おやすみ」

```json
{"title": "おやすみ", "no": 6, "fps": 15, "scene": "room2", "shots": [{"dur": 2.0, "cam": "wide", "expr": "normal", "sky": "space", "note": "夜（窓の外は星空）"}, {"dur": 2.8, "cam": "mid", "expr": "normal", "sky": "space", "say": {"who": "roomie", "text": "おやすみ、ポラ", "voice": "おやすみ、ぽら。", "at": 0.4}}, {"dur": 2.0, "cam": "close", "expr": "think", "ahoge": "question", "sky": "space", "say": {"who": "pola", "text": "おやすみ…？", "voice": "おやすみ……？", "at": 0.3}}, {"dur": 2.5, "cam": "close", "expr": "blank", "motion": "droop", "ahoge": "droop", "glow": 1, "sky": "space", "sfx": [["beep", 0.3]], "note": "電源オフのように固まる"}, {"dur": 3.0, "cam": "wide", "expr": "blank", "ahoge": "droop", "sky": "space", "ufo": [0, 1], "ufo_light": "off", "sfx": [["rumble", 0.0]], "note": "窓の外の宇宙船も明かりを消して止まる"}, {"dur": 2.5, "cam": "lowufo", "expr": "blank", "ahoge": "droop", "sky": "space", "ufo": [1, 1], "ufo_light": "off"}, {"dur": 2.8, "cam": "mid", "expr": "blank", "ahoge": "droop", "sky": "space", "ufo": [1, 1], "say": {"who": "roomie", "text": "…寝るだけだよ", "voice": "……ねるだけ、だよ。", "at": 0.5}}, {"dur": 2.5, "cam": "close", "expr": "smile", "ahoge": "boing", "sky": "space", "ufo": [1, 1], "say": {"who": "pola", "text": "おやすみ", "voice": "おやすみ。", "at": 0.8}}, {"dur": 2.5, "cam": "wide", "expr": "smile", "ahoge": "normal", "sky": "space", "ufo": [1, 0], "sfx": [["sparkle", 0.3]]}]}
```

音なしチェック：ほぼOK：電源オフの固まり方とUFO消灯は分かる。最後の「おやすみ」の温かさは字幕が必要

### 第7話「とまらない」

```json
{"title": "とまらない", "no": 7, "fps": 15, "scene": "room2", "shots": [{"dur": 1.5, "cam": "close", "expr": "blank", "ahoge": "pin", "glow": 1, "sfx": [["beep", 0.1]]}, {"dur": 2.5, "cam": "mid", "expr": "surprise", "ahoge": "pin", "glow": 1, "sfx": [["beep", 0.2], ["beep", 1.4]], "say": {"who": "pola", "text": "勝手に光る…", "voice": "かってに、ひかる……", "at": 0.3}}, {"dur": 2.5, "cam": "close", "expr": "think", "motion": "shake", "ahoge": "spin", "glow": 1, "fx": ["lines"], "note": "頭をふって止めようとする"}, {"dur": 3.5, "cam": "wide", "expr": "surprise", "ahoge": "pin", "glow": 1, "sky": "space", "ufo": [0, 1], "ufo_shape": "big", "sfx": [["rumble", 0.0]], "fx": ["shake"], "note": "いつもより大きい宇宙船", "say": {"who": "roomie", "text": "…いつもより大きい", "voice": "……いつもより、おおきい。", "at": 2.0}}, {"dur": 2.5, "cam": "lowufo", "expr": "serious", "ahoge": "pin", "glow": 1, "sky": "space", "ufo": [1, 1], "sfx": [["bigchin", 0.3]], "fx": ["flash"]}, {"dur": 2.5, "cam": "close", "expr": "sad", "ahoge": "droop", "glow": 1, "sky": "space", "ufo": [1, 1], "say": {"who": "pola", "text": "お迎え…", "voice": "おむかえ……", "at": 0.5}}, {"dur": 2.8, "cam": "mid", "expr": "blank", "ahoge": "droop", "glow": 1, "sky": "space", "ufo": [1, 1], "say": {"who": "roomie", "text": "…帰るの？", "voice": "……かえるの？", "at": 0.6}}, {"dur": 2.5, "cam": "close", "expr": "sad", "ahoge": "droop", "glow": 1, "sky": "space", "ufo": [1, 1], "note": "答えない（間）"}, {"dur": 2.0, "cam": "wide", "expr": "sad", "ahoge": "droop", "glow": 1, "sky": "day", "ufo": [1, 0], "sfx": [["beep", 0.8]]}]}
```

音なしチェック：OK：光りっぱなし→巨大UFO→しょんぼり

### 第8話「おみやげ」

```json
{"title": "おみやげ", "no": 8, "fps": 15, "scene": "room2", "shots": [{"dur": 2.0, "cam": "obj", "sfx": [["sparkle", 0.2]], "prop": "souvenirs", "note": "リモコン・目覚まし・充電器がラグに並んでいる"}, {"dur": 2.5, "cam": "wide", "expr": "happy", "motion": "bounce", "ahoge": "boing", "say": {"who": "pola", "text": "おみやげ、全部", "voice": "おみやげ、ぜんぶ。", "at": 0.3}}, {"dur": 2.8, "cam": "mid", "expr": "smile", "ahoge": "boing", "say": {"who": "roomie", "text": "それ、うちのリモコン", "voice": "それ、うちの、りもこん。", "at": 0.3}}, {"dur": 2.2, "cam": "close", "expr": "smile", "ahoge": "pin", "say": {"who": "pola", "text": "あったかくなるやつ", "voice": "あったかく、なるやつ。", "at": 0.2}}, {"dur": 1.8, "cam": "obj", "prop": "gift_box_on_shelf", "note": "棚の上の、5話で隠した箱"}, {"dur": 2.5, "cam": "mid", "expr": "blank", "ahoge": "question", "say": {"who": "roomie", "text": "…いつ帰るの", "voice": "……いつ、かえるの。", "at": 0.5}}, {"dur": 2.5, "cam": "close", "expr": "sad", "ahoge": "droop", "say": {"who": "pola", "text": "あした", "voice": "あした。", "at": 0.9}}, {"dur": 3.0, "cam": "wide", "expr": "sad", "ahoge": "droop", "sky": "space", "ufo": [0, 1], "sfx": [["rumble", 0.0]], "note": "遠くに宇宙船。二人とも黙っている"}, {"dur": 1.5, "cam": "obj", "sky": "day", "ufo": [1, 0], "prop": "souvenirs"}]}
```

音なしチェック：ほぼOK：並んだおみやげは分かる。「あした」の重さは字幕が必要

### 第9話「いってきます」

```json
{"title": "いってきます", "no": 9, "fps": 15, "scene": "room2", "shots": [{"dur": 2.5, "cam": "close", "expr": "think", "ahoge": "question", "note": "別れのあいさつを練習している", "say": {"who": "pola", "text": "さようなら", "voice": "さようなら。", "at": 0.5}}, {"dur": 1.8, "cam": "close", "expr": "jito", "motion": "shake", "ahoge": "question", "say": {"who": "pola", "text": "…ちがう", "voice": "……ちがう。", "at": 0.2}}, {"dur": 2.0, "cam": "mid", "expr": "serious", "ahoge": "pin", "fx": ["lines"], "say": {"who": "pola", "text": "さらばだ", "voice": "さらばだ。", "at": 0.3}}, {"dur": 3.0, "cam": "wide", "expr": "normal", "say": {"who": "roomie", "text": "いってきます、でいいじゃん", "voice": "いってきます、で、いいじゃん。", "at": 0.5}}, {"dur": 2.5, "cam": "close", "expr": "surprise", "ahoge": "pin", "say": {"who": "pola", "text": "それ、帰ってくるやつ", "voice": "それ、かえってくるやつ。", "at": 0.3}}, {"dur": 2.0, "cam": "mid", "expr": "blank", "ahoge": "pin", "say": {"who": "roomie", "text": "…うん", "voice": "……うん。", "at": 0.8}}, {"dur": 2.5, "cam": "close", "expr": "smile", "ahoge": "boing", "glow": 1, "sfx": [["sparkle", 0.3]]}, {"dur": 3.5, "cam": "wide", "expr": "surprise", "ahoge": "pin", "glow": 1, "sky": "space", "ufo": [0, 1], "ufo_shape": "big", "sfx": [["rumble", 0.0]], "fx": ["shake"]}, {"dur": 2.5, "cam": "lowufo", "expr": "serious", "ahoge": "pin", "glow": 1, "sky": "space", "ufo": [1, 1], "sfx": [["bigchin", 0.3]], "fx": ["flash"]}, {"dur": 1.5, "cam": "close", "expr": "think", "ahoge": "question", "sky": "day", "ufo": [1, 0]}]}
```

音なしチェック：ほぼOK：練習→驚き→UFOは分かる。「帰ってくるやつ」の意味は字幕が必要

### 第10話「ただいま」

```json
{"title": "ただいま", "no": 10, "fps": 15, "scene": "room2", "shots": [{"dur": 2.5, "cam": "lowufo", "expr": "serious", "ahoge": "pin", "glow": 1, "sky": "space", "ufo": [1, 1], "ufo_shape": "big", "sfx": [["rumble", 0.0]]}, {"dur": 2.5, "cam": "mid", "expr": "normal", "ahoge": "pin", "glow": 1, "sky": "space", "ufo": [1, 1], "say": {"who": "roomie", "text": "…ポラ、これ", "voice": "……ぽら、これ。", "at": 0.5}}, {"dur": 2.2, "cam": "obj", "prop": "key_in_box", "sfx": [["sparkle", 0.2]], "sky": "space", "ufo": [1, 1], "note": "5話の箱の中に「ポラ」の名札つきの合鍵"}, {"dur": 2.2, "cam": "close", "expr": "surprise", "ahoge": "question", "sky": "space", "ufo": [1, 1], "say": {"who": "pola", "text": "かぎ…？", "voice": "かぎ……？", "at": 0.4}}, {"dur": 2.5, "cam": "mid", "expr": "blank", "ahoge": "pin", "sky": "space", "ufo": [1, 1], "say": {"who": "roomie", "text": "帰ってくる用", "voice": "かえってくる、よう。", "at": 0.4}}, {"dur": 2.5, "cam": "close", "expr": "smile", "ahoge": "boing", "glow": 1, "pos": [0, 0, 30], "sky": "space", "ufo": [1, 1], "note": "窓の宇宙船に向かって（6話の回収）", "say": {"who": "pola", "text": "おやすみ、母星", "voice": "おやすみ、ぼせい。", "at": 0.5}}, {"dur": 3.5, "cam": "wide", "expr": "smile", "ahoge": "normal", "pos": [0, 0, 30], "sky": "space", "ufo": [1, 0], "ufo_light": "off", "sfx": [["sparkle", 0.5]], "note": "宇宙船が明かりを消して静かに帰っていく"}, {"dur": 1.5, "cam": "obj", "prop": "remote", "sfx": [["beep", 0.3]], "sky": "day", "note": "リモコンで温度を正しく上げる（3話の回収）"}, {"dur": 2.2, "cam": "close", "expr": "smile", "ahoge": "pin", "sky": "day", "say": {"who": "pola", "text": "ただいま", "voice": "ただいま。", "at": 0.5}}, {"dur": 2.8, "cam": "wide", "expr": "happy", "ahoge": "boing", "sky": "day", "say": {"who": "roomie", "text": "おかえり", "voice": "おかえり。", "at": 0.9}}, {"dur": 1.5, "cam": "close", "expr": "smile", "ahoge": "pin", "glow": 1, "sky": "day", "sfx": [["sparkle", 0.2]]}]}
```

音なしチェック：OK：鍵→UFOが帰る→笑顔で終わる、が分かる
