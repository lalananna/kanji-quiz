"""Buffer API の調査用（読み取りだけ）: python3 tools/buffer_inspect.py mutations | post ID... | ythistory | svchistory instagram"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import run_daily as R
what = sys.argv[1]
if what == "mutations":
    r = R.gql("{ __schema { mutationType { fields { name } } } }")
    print([f["name"] for f in r["__schema"]["mutationType"]["fields"]])
    for t in ("UpdatePostInput", "EditPostInput"):
        try:
            r = R.gql('query($n:String!){ __type(name:$n){ inputFields { name type { name kind ofType { name } } } } }', {"n": t})
            print(t, json.dumps(r, ensure_ascii=False)[:1500])
        except Exception as e:
            print(t, e)
if what == "post":
    for pid in sys.argv[2:]:
        r = R.gql("""query P($id: PostId!) { post(input: {id: $id}) { id dueAt status assets { ... on VideoAsset { source thumbnail } } } }""", {"id": pid})
        print(json.dumps(r, ensure_ascii=False))
if what in ("ythistory", "svchistory"):
    svc = sys.argv[2] if what == "svchistory" and len(sys.argv) > 2 else "youtube"
    # YouTube の全投稿（送れた・失敗・予約中）を時刻順に。上限の原因調べ用
    orgs = R.gql("query { account { organizations { id name } } }")["account"]["organizations"]
    for o in orgs:
        chs = R.gql("""query Ch($org: OrganizationId!) { channels(input: {organizationId: $org}) { id name service } }""", {"org": o["id"]})["channels"]
        yt = [c["id"] for c in chs if c["service"] == svc]
        if not yt:
            continue
        for st in ("sent", "error", "scheduled", "draft"):
            after = None
            while True:
                try:
                    r = R.gql("""query P($org: OrganizationId!, $ch: [ChannelId!], $after: String, $st: [PostStatus!]) {
                      posts(first: 50, after: $after, input: {organizationId: $org, filter: {status: $st, channelIds: $ch}}) {
                        edges { node { id status dueAt sentAt createdAt updatedAt text error { message } } }
                        pageInfo { hasNextPage endCursor } } }""", {"org": o["id"], "ch": yt, "after": after, "st": [st]})
                except Exception as ex:
                    print(st, "ERR", ex); break
                for e in r["posts"]["edges"]:
                    n = e["node"]
                    print(st, "|due", n.get("dueAt"), "|sent", n.get("sentAt"), "|created", n.get("createdAt"), "|", (n.get("text") or "")[:30].replace("\n", " "), "|", (n.get("error") or {}).get("message", "")[:70] if n.get("error") else "")
                if not r["posts"]["pageInfo"]["hasNextPage"]:
                    break
                after = r["posts"]["pageInfo"]["endCursor"]
