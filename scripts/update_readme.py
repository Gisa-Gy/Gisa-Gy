"""Rebuild the repo lists in README.md from the GitHub API.

Fills two blocks:
  <!-- REPOS:START --> ... <!-- REPOS:END -->          your public, non-fork repos
  <!-- CONTRIB:START --> ... <!-- CONTRIB:END -->      other people's repos you contributed to
"""
import json
import os
import re
import urllib.request

USER = os.environ.get("GH_USER", "Gisa-Gy")
TOKEN = os.environ["GITHUB_TOKEN"]
README = "README.md"

QUERY = """
query($login: String!) {
  user(login: $login) {
    repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false,
                 orderBy: {field: PUSHED_AT, direction: DESC}) {
      nodes { name url description isArchived stargazerCount primaryLanguage { name } }
    }
    repositoriesContributedTo(first: 30, privacy: PUBLIC, includeUserRepositories: false,
                              contributionTypes: [COMMIT, PULL_REQUEST, ISSUE, PULL_REQUEST_REVIEW],
                              orderBy: {field: PUSHED_AT, direction: DESC}) {
      nodes { nameWithOwner url description stargazerCount primaryLanguage { name } }
    }
  }
}
"""


def graphql(query, variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as resp:
        data = json.load(resp)
    if "errors" in data:
        raise SystemExit(data["errors"])
    return data["data"]


def clean(text):
    text = (text or "").replace("|", "\\|").replace("\n", " ").strip()
    return text if text else "—"


def lang(node):
    return node["primaryLanguage"]["name"] if node.get("primaryLanguage") else "—"


def replace_block(content, tag, body):
    pattern = re.compile(rf"(<!-- {tag}:START -->)(.*?)(<!-- {tag}:END -->)", re.S)
    return pattern.sub(lambda m: f"{m.group(1)}\n{body}\n{m.group(3)}", content)


def main():
    user = graphql(QUERY, {"login": USER})["user"]

    own = [r for r in user["repositories"]["nodes"]
           if r["name"].lower() != USER.lower() and not r["isArchived"]]
    rows = ["| Project | What it does | Language | ⭐ |", "| --- | --- | --- | --- |"]
    for r in own:
        rows.append(f"| [**{r['name']}**]({r['url']}) | {clean(r['description'])} | {lang(r)} | {r['stargazerCount']} |")
    repos_md = "\n".join(rows) if own else "_No public repositories yet._"

    contrib = user["repositoriesContributedTo"]["nodes"]
    rows = ["| Repository | About | Language |", "| --- | --- | --- |"]
    for r in contrib:
        rows.append(f"| [**{r['nameWithOwner']}**]({r['url']}) | {clean(r['description'])} | {lang(r)} |")
    contrib_md = "\n".join(rows) if contrib else "_No public contributions to other repositories yet._"

    with open(README, encoding="utf-8") as f:
        content = f.read()
    new = replace_block(replace_block(content, "REPOS", repos_md), "CONTRIB", contrib_md)
    if new != content:
        with open(README, "w", encoding="utf-8", newline="\n") as f:
            f.write(new)
        print("README updated")
    else:
        print("No changes")


if __name__ == "__main__":
    main()
