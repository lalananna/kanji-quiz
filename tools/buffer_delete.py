"""Buffer の予約投稿を取り消す: python3 tools/buffer_delete.py <post_id> [<post_id> ...]（スペース区切りで複数可）"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import run_daily as R
for pid in " ".join(sys.argv[1:]).split():
    r = R.gql("""mutation D($input: DeletePostInput!) { deletePost(input: $input) { __typename ... on MutationError { message } } }""",
              {"input": {"id": pid}})
    print(pid, r)
