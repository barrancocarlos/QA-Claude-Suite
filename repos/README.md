# repos/

The app repos that code checks (R-cases) read live here, one folder per repo. Claude reads them read-only.

| File | What it is |
|---|---|
| `clone_repos.py` | Clones each repo in `repos.txt`, or updates it if it's already there |
| `repos.txt` | One repo per line: `name` or `name@branch` |
| `env.example` | Template for `.env`: where your repos are hosted, plus a read-only token |
| `example-service/` | Mock repo, showing where clones go |

## Use it
1. List your repos in `repos.txt`.
2. Copy `env.example` to `.env` in this folder and fill it in.
3. On the control page's Run page, turn on **Update repos first**. It runs `clone_repos.py` for you.

`.env` and the cloned repos are ignored by git and never pushed.
