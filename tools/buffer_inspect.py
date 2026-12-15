"""Buffer API の調査用（読み取りだけ）: python3 tools/buffer_inspect.py mutations | posts YYYY-MM-DD"""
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
