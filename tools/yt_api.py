"""YouTube Data API で直接投稿する（Buffer の YouTube 上限を避けるため）。
  python3 tools/yt_api.py auth                      … 端末コード方式で認可（ログに出るコードを google.com/device に入れる）
  python3 tools/yt_api.py upload <mp4> <YYYY-MM-DDTHH:MM>   … 予約投稿（日本時間）。サムネも付ける
必要な Secrets: YT_CLIENT_ID, YT_CLIENT_SECRET, ANIME_KEY（更新トークンの暗号化に使う）
更新トークンは secrets_enc/yt_refresh.enc に暗号化して置く（鍵がないと読めない）。"""
import datetime as dt, json, os, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cryptography.fernet import Fernet

CID, CSEC = os.environ.get("YT_CLIENT_ID", "").strip(), os.environ.get("YT_CLIENT_SECRET", "").strip()
_RAW = (CID, CSEC)
F = Fernet(os.environ["ANIME_KEY"].encode())
TOK = "secrets_enc/yt_refresh.enc"
JST = dt.timezone(dt.timedelta(hours=9))
SCOPE = "https://www.googleapis.com/auth/youtube"


def post(url, data):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode())
    try:
        return json.loads(urllib.request.urlopen(req, timeout=60).read())
    except urllib.error.HTTPError as e:
        return json.loads(e.read() or b"{}")


def auth():
    r = post("https://oauth2.googleapis.com/device/code", {"client_id": CID, "scope": SCOPE})
    if "user_code" not in r:
        sys.exit(f"コードを出せませんでした: {r}")
    print("=" * 50, flush=True)
    print(f"コード: {r['user_code']}   →   {r['verification_url']} を開いて入れてください", flush=True)
    print("=" * 50, flush=True)
    end = time.time() + r.get("expires_in", 1800)
    while time.time() < end:
        time.sleep(r.get("interval", 5))
        t = post("https://oauth2.googleapis.com/token", {"client_id": CID, "client_secret": CSEC, "device_code": r["device_code"],
                                                         "grant_type": "urn:ietf:params:oauth:grant-type:device_code"})
        if "refresh_token" in t:
            os.makedirs("secrets_enc", exist_ok=True)
            open(TOK, "wb").write(F.encrypt(t["refresh_token"].encode()))
            ch = api("GET", "https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true", token=t["access_token"])
            print("認可できました。チャンネル:", [c["snippet"]["title"] for c in ch.get("items", [])], flush=True)
            return
        if t.get("error") not in ("authorization_pending", "slow_down"):
            sys.exit(f"認可できませんでした: {t}")
    sys.exit("時間切れ（コードが入力されませんでした）")


def auth_start():
    """コードを出して終わる（ログをすぐ読めるように2回に分ける）。device_code は暗号化して置く"""
    # 値そのものは出さず、形だけ確かめる
    print("ID の形:", {"長さ": len(CID), "前後に空白": CID != CID.strip(), "末尾が正しい": CID.strip().endswith(".apps.googleusercontent.com"),
                     "シークレットの長さ": len(CSEC), "シークレットが GOCSPX- で始まる": CSEC.strip().startswith("GOCSPX-")}, flush=True)
    r = post("https://oauth2.googleapis.com/device/code", {"client_id": CID, "scope": SCOPE})
    if "user_code" not in r:
        sys.exit(f"コードを出せませんでした: {r}")
    os.makedirs("secrets_enc", exist_ok=True)
    open("secrets_enc/yt_device.enc", "wb").write(F.encrypt(json.dumps({**r, "t0": time.time()}).encode()))
    print("=" * 50, flush=True)
    print(f"USERCODE {r['user_code']}  URL {r['verification_url']}", flush=True)
    print("=" * 50, flush=True)


def auth_finish():
    r = json.loads(F.decrypt(open("secrets_enc/yt_device.enc", "rb").read()))
    end = r["t0"] + r.get("expires_in", 1800)
    while time.time() < end:
        t = post("https://oauth2.googleapis.com/token", {"client_id": CID, "client_secret": CSEC, "device_code": r["device_code"],
                                                         "grant_type": "urn:ietf:params:oauth:grant-type:device_code"})
        if "refresh_token" in t:
            open(TOK, "wb").write(F.encrypt(t["refresh_token"].encode()))
            os.remove("secrets_enc/yt_device.enc")
            ch = api("GET", "https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true", token=t["access_token"])
            print("認可できました。チャンネル:", [c["snippet"]["title"] for c in ch.get("items", [])], flush=True)
            return
        if t.get("error") not in ("authorization_pending", "slow_down"):
            sys.exit(f"認可できませんでした: {t}")
        time.sleep(r.get("interval", 5) + 1)
    sys.exit("時間切れ（コードが入力されませんでした）")


def access_token():
    rt = F.decrypt(open(TOK, "rb").read()).decode()
    t = post("https://oauth2.googleapis.com/token", {"client_id": CID, "client_secret": CSEC, "refresh_token": rt, "grant_type": "refresh_token"})
    if "access_token" not in t:
        sys.exit(f"トークンを更新できません（認可のやり直しが必要かも）: {t}")
    return t["access_token"]


def api(method, url, body=None, token=None, ctype="application/json", raw=None, headers=None):
    h = {"Authorization": f"Bearer {token}"}
    if headers:
        h.update(headers)
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    if data is not None:
        h["Content-Type"] = ctype
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        resp = urllib.request.urlopen(req, timeout=600)
        txt = resp.read()
        return {"_headers": dict(resp.headers), **(json.loads(txt) if txt else {})}
    except urllib.error.HTTPError as e:
        return {"_error": e.code, "_body": e.read().decode(errors="replace")[:800]}


def upload(mp4, when_s):
    meta = json.load(open(mp4[:-4] + ".json", encoding="utf-8"))
    tok = access_token()
    when = dt.datetime.fromisoformat(when_s).replace(tzinfo=JST)
    status = {"selfDeclaredMadeForKids": False, "containsSyntheticMedia": True, "embeddable": True}
    if when > dt.datetime.now(JST) + dt.timedelta(minutes=10):
        status.update(privacyStatus="private", publishAt=when.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    else:
        status["privacyStatus"] = "public"
    body = {"snippet": {"title": meta["title"][:100], "description": meta.get("description", "")[:4900],
                        "categoryId": "27", "defaultLanguage": meta.get("lang", "ja"), "defaultAudioLanguage": meta.get("lang", "ja"),
                        "tags": meta.get("tags") or ["江戸時代", "雑学", "歴史", "江戸の常識"]}, "status": status}
    size = os.path.getsize(mp4)
    init = api("POST", "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
               body=body, token=tok, headers={"X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)})
    loc = init.get("_headers", {}).get("Location") or init.get("_headers", {}).get("location")
    if not loc:
        sys.exit(f"アップロードを始められません: {init}")
    res = api("PUT", loc, token=tok, raw=open(mp4, "rb").read(), ctype="video/mp4")
    vid = res.get("id")
    if not vid:
        sys.exit(f"アップロード失敗: {res}")
    print("YouTube OK", vid, status.get("publishAt", "public now"), flush=True)
    # サムネ（ショートも 2026-11 から可）
    cover = mp4[:-4] + "_cover.jpg"
    if not os.path.exists(cover):
        try:
            import make_thumb
            ep_json = meta.get("source") or f"edo/{os.path.basename(mp4)[4:].split('v2')[0].replace('.mp4','')}.json"
            ep = json.load(open(ep_json, encoding="utf-8"))
            make_thumb.cover_short(ep, cover)
        except Exception as ex:
            print("サムネを作れませんでした:", ex)
            cover = None
    if cover and os.path.exists(cover):
        t = api("POST", f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}", token=tok,
                raw=open(cover, "rb").read(), ctype="image/jpeg")
        print("サムネ:", "OK" if "items" in t else t, flush=True)
    log = json.load(open("postlog.json", encoding="utf-8"))
    log.append({"id": os.path.basename(mp4)[:-4], "service": "youtube", "via": "youtube_api", "video_id": vid,
                "due": when.isoformat(), "series": meta.get("series", "江戸の常識"), "title": meta["title"], "status": "scheduled" if "publishAt" in status else "sent"})
    json.dump(log, open("postlog.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def when(vid, when_s):
    """予約済みの動画の公開日時を変える（日本時間）"""
    tok = access_token()
    t = dt.datetime.fromisoformat(when_s).replace(tzinfo=JST).astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    r = api("PUT", "https://www.googleapis.com/youtube/v3/videos?part=status", token=tok,
            body={"id": vid, "status": {"privacyStatus": "private", "publishAt": t, "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True, "embeddable": True}})
    print("公開日時を変更", vid, r.get("status", {}).get("publishAt") or r, flush=True)
    log = json.load(open("postlog.json", encoding="utf-8"))
    for x in log:
        if x.get("video_id") == vid:
            x["due"] = dt.datetime.fromisoformat(when_s).replace(tzinfo=JST).isoformat()
    json.dump(log, open("postlog.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def analytics(days="28"):
    """YouTube アナリティクス（2027-01-01）：動画ごとの再生時間・平均視聴時間・維持率・登録者の増減と、流入元。
    結果は analytics.json に保存（push はワークフロー側）"""
    tok = access_token()
    end = dt.date.today(); start = end - dt.timedelta(days=int(days))
    base = "https://youtubeanalytics.googleapis.com/v2/reports?"
    q = lambda **k: api("GET", base + urllib.parse.urlencode({"ids": "channel==MINE", "startDate": str(start), "endDate": str(end), **k}), token=tok)
    out = {"start": str(start), "end": str(end)}
    out["videos"] = q(dimensions="video", metrics="views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained,likes,shares",
                      sort="-views", maxResults="50")
    out["traffic"] = q(dimensions="insightTrafficSourceType", metrics="views,estimatedMinutesWatched", sort="-views")
    out["country"] = q(dimensions="country", metrics="views,estimatedMinutesWatched", sort="-views", maxResults="10")
    # 2027-01-02 追加：本編（長い動画）だけの流入元と国（ショートから本編へ流れているかを見る）。日本語版と英語版を分ける
    try:
        log = json.load(open("postlog.json", encoding="utf-8"))
    except Exception:
        log = []
    longs = {"ja": [], "en": []}
    for p in log:
        i, v = str(p.get("id", "")), p.get("video_id")
        if v and p.get("service") == "youtube" and "teaser" not in i and (i.endswith("_film") or i.endswith("_film_en")):
            lst = longs["en" if i.endswith("_en") else "ja"]
            if v not in lst:
                lst.append(v)
    keys = []
    for lang, vids in longs.items():
        if not vids:
            continue
        f = "video==" + ",".join(vids[-200:])
        out[f"long_{lang}_traffic"] = q(dimensions="insightTrafficSourceType", metrics="views,estimatedMinutesWatched", filters=f, sort="-views")
        out[f"long_{lang}_country"] = q(dimensions="country", metrics="views,estimatedMinutesWatched", filters=f, sort="-views", maxResults="10")
        keys += [f"long_{lang}_traffic", f"long_{lang}_country"]
    for k in ("videos", "traffic", "country", *keys):
        r = out[k]
        if r.get("_error"):
            print(k, "失敗", r.get("_error"), str(r.get("_body"))[:300], flush=True)
        else:
            r.pop("_headers", None)
            print(k, "OK", len(r.get("rows", [])), "行", flush=True)
    json.dump(out, open("analytics.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def research(qs):
    """2027-01-02：ジャンルの研究。検索上位（再生数順）の題名・再生数・長さ・高評価・コメントを research.json に"""
    tok = access_token(); out = {}
    for q in qs.split("|"):
        r = api("GET", "https://www.googleapis.com/youtube/v3/search?" + urllib.parse.urlencode(
            {"part": "snippet", "q": q, "type": "video", "order": "viewCount", "maxResults": 25, "regionCode": "JP", "relevanceLanguage": "ja"}), token=tok)
        ids = [i["id"]["videoId"] for i in r.get("items", [])]
        v = api("GET", "https://www.googleapis.com/youtube/v3/videos?" + urllib.parse.urlencode(
            {"part": "snippet,statistics,contentDetails", "id": ",".join(ids)}), token=tok) if ids else {}
        out[q] = [{"id": x["id"], "title": x["snippet"]["title"], "channel": x["snippet"]["channelTitle"], "date": x["snippet"]["publishedAt"][:10],
                   "dur": x["contentDetails"]["duration"], "views": int(x["statistics"].get("viewCount", 0)),
                   "likes": int(x["statistics"].get("likeCount", 0)), "comments": int(x["statistics"].get("commentCount", 0)),
                   "desc": x["snippet"]["description"][:200]} for x in v.get("items", [])]
        print(q, len(out[q]), flush=True)
    json.dump(out, open("research.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def stats():
    """自分のチャンネルの最近の動画の数字（再生・高評価・コメント・長さ・公開状態）を出す（読むだけ）"""
    tok = access_token()
    ch = api("GET", "https://www.googleapis.com/youtube/v3/channels?part=contentDetails,statistics,snippet&mine=true", token=tok)
    c = ch["items"][0]
    print("チャンネル", c["snippet"]["title"], json.dumps(c["statistics"], ensure_ascii=False))
    up = c["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, page = [], ""
    for _ in range(3):
        r = api("GET", f"https://www.googleapis.com/youtube/v3/playlistItems?part=contentDetails&maxResults=50&playlistId={up}{page}", token=tok)
        ids += [i["contentDetails"]["videoId"] for i in r.get("items", [])]
        if not r.get("nextPageToken"):
            break
        page = "&pageToken=" + r["nextPageToken"]
    rows = []
    for k in range(0, len(ids), 50):
        r = api("GET", "https://www.googleapis.com/youtube/v3/videos?part=snippet,statistics,contentDetails,status&id=" + ",".join(ids[k:k + 50]), token=tok)
        for v in r.get("items", []):
            st = v["statistics"]
            rows.append({"id": v["id"], "公開": v["status"].get("publishAt") or v["snippet"]["publishedAt"], "状態": v["status"]["privacyStatus"],
                         "長さ": v["contentDetails"]["duration"], "再生": int(st.get("viewCount", 0)), "高評価": int(st.get("likeCount", 0)),
                         "コメント": int(st.get("commentCount", 0)), "題": v["snippet"]["title"]})
    rows.sort(key=lambda x: x["公開"], reverse=True)
    for x in rows[:80]:
        print(json.dumps(x, ensure_ascii=False))


def _my_playlists(tok):
    r = api("GET", "https://www.googleapis.com/youtube/v3/playlists?part=snippet&mine=true&maxResults=50", token=tok)
    return {i["snippet"]["title"]: i["id"] for i in r.get("items", [])}


def _playlist(tok, title, desc, have):
    if title in have:
        return have[title]
    r = api("POST", "https://www.googleapis.com/youtube/v3/playlists?part=snippet,status", token=tok,
            body={"snippet": {"title": title, "description": desc, "defaultLanguage": "ja"}, "status": {"privacyStatus": "public"}})
    print("再生リストを作成", title, r.get("id") or r, flush=True)
    if not r.get("id"):
        sys.exit("再生リストを作れませんでした")
    have[title] = r["id"]
    return r["id"]


def _add_items(tok, pl, vids):
    r = api("GET", f"https://www.googleapis.com/youtube/v3/playlistItems?part=contentDetails&maxResults=50&playlistId={pl}", token=tok)
    have = {i["contentDetails"]["videoId"] for i in r.get("items", [])}
    for v in vids:
        if v in have:
            continue
        x = api("POST", "https://www.googleapis.com/youtube/v3/playlistItems?part=snippet", token=tok,
                body={"snippet": {"playlistId": pl, "resourceId": {"kind": "youtube#video", "videoId": v}}})
        print("  リストに追加", v, "OK" if x.get("id") else x, flush=True)


def meta(only=""):
    """story/yt_meta.json のとおりに、本編の題名・説明・タグ・サムネ・再生リストを整える（2026-12-30）。
    説明欄は最初の説明を story/yt_desc_orig/ に残し、毎回そこから作り直す（何度実行しても重ならない）。"""
    cfg = json.load(open("story/yt_meta.json", encoding="utf-8"))
    tok = access_token()
    have = _my_playlists(tok)
    films = [f for f in cfg["films"] if not only or f["ep"] in only.split(",")]
    series = _playlist(tok, cfg["series_playlist"], "本当にあった、胸を打つ話。公開順に並べています。", have)
    cats = {k: _playlist(tok, t, "本当にあった話を、種類ごとにまとめています。", have) for k, t in cfg["category_playlists"].items()
            if any(k in f["cat"] for f in cfg["films"])}
    os.makedirs("story/yt_desc_orig", exist_ok=True)
    for f in films:
        r = api("GET", f"https://www.googleapis.com/youtube/v3/videos?part=snippet&id={f['id']}", token=tok)
        if not r.get("items"):
            print("見つからない", f["id"]); continue
        sn = r["items"][0]["snippet"]
        orig = f"story/yt_desc_orig/{f['id']}.txt"
        if not os.path.exists(orig):
            open(orig, "w", encoding="utf-8").write(sn.get("description", ""))
        body = open(orig, encoding="utf-8").read().split("\n", 1)
        body = body[1].lstrip("\n") if len(body) > 1 else ""
        desc = (f"{f['head']}\n\n{f['question']}\n\n▶ 次に見てほしい1本：{f['next'][1]}\nhttps://youtu.be/{f['next'][0]}\n\n"
                f"▶ 世界の泣ける実話（再生リスト）\nhttps://www.youtube.com/playlist?list={series}\n\n{body}")[:4900]
        tags = list(dict.fromkeys(f["tags"] + (sn.get("tags") or [])))
        while len(",".join(tags)) > 450:
            tags.pop()
        new = {"title": f["title"][:100], "description": desc, "categoryId": sn.get("categoryId", "27"), "tags": tags,
               "defaultLanguage": "ja", "defaultAudioLanguage": sn.get("defaultAudioLanguage", "ja")}
        body, part = {"id": f["id"], "snippet": new}, "snippet"
        enp = f"story/en/{f['ep']}.json"
        # 2026-12-30 夕方：英語版を別に出すので、日本語版には英語の題名・説明を付けない（付いていれば消す）
        body["localizations"] = {}
        part = "snippet,localizations"
        u = api("PUT", f"https://www.googleapis.com/youtube/v3/videos?part={part}", token=tok, body=body)
        print(f["ep"], "題名と説明:", "OK" if u.get("id") else u, flush=True)
        th = f"story/thumb/{f['ep']}_long.jpg"
        if os.path.exists(th):
            t = api("POST", f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={f['id']}", token=tok,
                    raw=open(th, "rb").read(), ctype="image/jpeg")
            print(f["ep"], "サムネ:", "OK" if "items" in t else t, flush=True)
    _add_items(tok, series, [f["id"] for f in cfg["films"]])
    for k, pl in cats.items():
        _add_items(tok, pl, [f["id"] for f in cfg["films"] if k in f["cat"]])


def demand(n="20"):
    """題材の需要を調べる（2026-12-30）。YouTube で題材名を検索し、上位10本の再生数と、その投稿チャンネルの登録者数を見る。
    再生数が登録者数の3倍以上（かつ1万回以上）の動画＝「伸びた動画」がある題材ほど需要がある。
    検索は1回100単位使うので、まだ調べていない題材を n 件ずつ。結果は story/demand.json、予定表は需要順に並べ直す。"""
    import re, statistics, math
    tok = access_token()
    plan = json.load(open("story/plan.json", encoding="utf-8"))
    dem = json.load(open("story/demand.json", encoding="utf-8")) if os.path.exists("story/demand.json") else {}
    todo = [t for t in plan["next"] if t["topic"] not in dem and not t.get("note")][:int(n)]
    for t in todo:
        q = re.split(r"[ （(]", t["topic"])[0]
        r = api("GET", "https://www.googleapis.com/youtube/v3/search?part=snippet&type=video&maxResults=10&regionCode=JP&relevanceLanguage=ja&q="
                + urllib.parse.quote(q), token=tok)
        if r.get("_error"):
            print("検索できない（1日の上限の可能性）", r.get("_error"), r.get("_body", "")[:120]); break
        vids = [i["id"]["videoId"] for i in r.get("items", [])]
        if not vids:
            dem[t["topic"]] = {"q": q, "score": 0, "max": 0, "median": 0, "outliers": 0}; continue
        v = api("GET", "https://www.googleapis.com/youtube/v3/videos?part=statistics,snippet&id=" + ",".join(vids), token=tok)["items"]
        chs = list({x["snippet"]["channelId"] for x in v})
        c = api("GET", "https://www.googleapis.com/youtube/v3/channels?part=statistics&id=" + ",".join(chs), token=tok)["items"]
        subs = {x["id"]: int(x["statistics"].get("subscriberCount", 0) or 0) for x in c}
        views = [int(x["statistics"].get("viewCount", 0)) for x in v]
        out = [x["snippet"]["title"][:40] for x in v
               if int(x["statistics"].get("viewCount", 0)) >= max(10000, 3 * subs.get(x["snippet"]["channelId"], 0))]
        med = statistics.median(views) if views else 0
        score = round(len(out) * 2 + math.log10(med + 1), 2)
        dem[t["topic"]] = {"q": q, "score": score, "max": max(views or [0]), "median": int(med), "outliers": len(out), "examples": out[:3]}
        print(f"{q:20s} 伸びた動画 {len(out)}本  中央値 {int(med):>9,}回  最大 {max(views or [0]):>10,}回  点 {score}", flush=True)
    json.dump(dem, open("story/demand.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    # 並べ直し：種類の順番（シャッフル）は保ったまま、同じ種類の中で需要の高い題材を先に出す
    busy = [t for t in plan["next"] if t.get("note")]
    rest = [t for t in plan["next"] if not t.get("note")]
    order = [t["cat"] for t in rest]
    pool = {}
    for t in rest:
        pool.setdefault(t["cat"], []).append(t)
    for k in pool:
        pool[k].sort(key=lambda t: -(dem.get(t["topic"], {}).get("score", 1.5)))
    plan["next"] = busy + [pool[c].pop(0) for c in order]
    json.dump(plan, open("story/plan.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("予定表を需要順に並べ直しました。次の5件:", [t["topic"][:20] for t in plan["next"][len(busy):len(busy) + 5]])


def en_desc(f, enp, orig, series):
    """英語の説明欄：英語の要約・問いかけ・次の1本・再生リスト・チャプター・資料・映像と音楽の表記（音楽の CC BY 表記は原文のまま）"""
    import re
    en = json.load(open(enp, encoding="utf-8"))
    times = re.findall(r"^(\d+:\d\d) ", orig, re.M)
    chap = "\n".join(f"{t} {c}" for t, c in zip(times, en.get("chapters", [])))
    src = orig.split("【参考にした資料】")[1].split("【映像】")[0].strip() if "【参考にした資料】" in orig else ""
    music = orig.split("【音楽】")[1].split("【")[0].strip() if "【音楽】" in orig else ""
    return (f"{en['head']}\n\n{en['question']}\n\n▶ Watch next: {en['next_reason']}\nhttps://youtu.be/{f['next'][0]}\n\n"
            f"▶ Playlist: Heartbreaking True Stories\nhttps://www.youtube.com/playlist?list={series}\n\n"
            f"Chapters\n{chap}\n\nSources\n{src}\n\nFootage: Pixabay (Pixabay Content License) / Wikimedia Commons (public domain). "
            f"Live-action footage is illustrative, not actual footage of the events.\n\nMusic\n{music}\n\n"
            "Narration: AivisSpeech (Japanese). English subtitles available.")[:4900]


def _srt_time(x):
    ms = int(round(x * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s_, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s_:02d},{ms:03d}"


def captions(n="3"):
    """英語字幕をまだ付けていない本編に付ける（1本 400 単位なので n 本ずつ）。時間は story/timing/<話>.json（作った時の各行の声の位置）"""
    cfg = json.load(open("story/yt_meta.json", encoding="utf-8"))
    donep = "story/en/captions_done.json"
    done = json.load(open(donep)) if os.path.exists(donep) else []
    tok = access_token(); k = 0
    for f in cfg["films"]:
        enp, tp = f"story/en/{f['ep']}.json", f"story/timing/{f['ep']}.json"
        if f["id"] in done or not os.path.exists(enp) or not os.path.exists(tp):
            continue
        if k >= int(n):
            break
        en = json.load(open(enp, encoding="utf-8"))["lines"]
        T = [l for l in json.load(open(tp, encoding="utf-8"))["lines"] if "v" in l]
        if len(T) != len(en):
            print(f["ep"], "字幕の行数が合わない", len(T), len(en)); continue
        cues = []
        for i, (l, txt) in enumerate(zip(T, en)):
            a, b = l["v"]
            nxt = T[i + 1]["v"][0] if i + 1 < len(T) else b + 1.5
            b = min(max(b + 0.4, a + 1.2), nxt - 0.05)
            cues.append(f"{i + 1}\n{_srt_time(a)} --> {_srt_time(b)}\n{txt}\n")
        srt = "\n".join(cues).encode("utf-8")
        bnd = "kqcapbnd"
        meta_ = json.dumps({"snippet": {"videoId": f["id"], "language": "en", "name": "English", "isDraft": False}}).encode()
        body = (f"--{bnd}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n".encode() + meta_ +
                f"\r\n--{bnd}\r\nContent-Type: application/octet-stream\r\n\r\n".encode() + srt + f"\r\n--{bnd}--".encode())
        r = api("POST", "https://www.googleapis.com/upload/youtube/v3/captions?part=snippet&uploadType=multipart", token=tok,
                raw=body, ctype=f"multipart/related; boundary={bnd}")
        print(f["ep"], "英語字幕:", "OK" if r.get("id") else r, flush=True)
        if r.get("id"):
            done.append(f["id"]); k += 1
        elif r.get("_error") == 403:   # 上限、または字幕を上げる許可（youtube.force-ssl）が無い
            break
    json.dump(done, open(donep, "w"), ensure_ascii=False, indent=1)


def meta_en():
    """英語ファイル（story/en/<話>.json）があって、まだ英語の題名・説明を付けていない本編に付ける"""
    cfg = json.load(open("story/yt_meta.json", encoding="utf-8"))
    donep = "story/en/localized.json"
    done = json.load(open(donep)) if os.path.exists(donep) else []
    eps = [f["ep"] for f in cfg["films"] if f["ep"] not in done and os.path.exists(f"story/en/{f['ep']}.json")]
    if eps:
        meta(",".join(eps))
        json.dump(done + eps, open(donep, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    {"auth": lambda: auth(), "auth_start": auth_start, "auth_finish": auth_finish, "upload": lambda: upload(sys.argv[2], sys.argv[3]), "stats": stats, "research": lambda: research(sys.argv[2]), "analytics": lambda: analytics(sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] else "28"), "meta": lambda: meta(sys.argv[2] if len(sys.argv) > 2 else ""), "demand": lambda: demand(sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] else "10"), "meta_en": meta_en, "when": lambda: when(sys.argv[2], sys.argv[3]), "captions": lambda: captions(sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] else "3")}[sys.argv[1]]()
