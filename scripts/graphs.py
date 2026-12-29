import json, os, urllib.request
from collections import Counter
from html import escape

USER = "ByAruDev"
OWNERS = [USER, "M-A-KE", "D-E-SIGN", "L-E-ARN"]
BG, TEXT, MUTED, ACCENT = "#0d1117", "#c9d1d9", "#8b949e", "#58a6ff"


def query(q, **variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": q, "variables": variables}).encode(),
        {"Authorization": "Bearer " + os.environ["GH_TOKEN"]},
    )
    out = json.load(urllib.request.urlopen(req, timeout=30))
    if out.get("errors"):
        raise SystemExit(out["errors"])
    return out["data"]


def card(name, title, body, height):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="{height}" '
           f'viewBox="0 0 800 {height}" font-family="Segoe UI, Arial, sans-serif">'
           f'<rect width="800" height="{height}" rx="14" fill="{BG}"/>'
           f'{text(30, 40, title, 20, ACCENT)}{body}</svg>')
    with open(f"profile/{name}.svg", "w") as f:
        f.write(svg)


def text(x, y, value, size=13, fill=TEXT, anchor="start"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}">{escape(str(value))}</text>')


def recent():
    found = []
    for owner in OWNERS:
        data = query("""query($o: String!) { repositoryOwner(login: $o) {
          repositories(first: 6, privacy: PUBLIC, isFork: false, ownerAffiliations: OWNER,
                       orderBy: {field: PUSHED_AT, direction: DESC}) {
            nodes { name url description pushedAt } } } }""", o=owner)
        found += (data["repositoryOwner"] or {}).get("repositories", {}).get("nodes", [])
    found = [r for r in found if r["name"].lower() != USER.lower() and r["pushedAt"]]
    found.sort(key=lambda r: r["pushedAt"], reverse=True)
    with open("README.md", encoding="utf-8") as f:
        readme = f.read()
    start, end = "<!--RECENT:START-->", "<!--RECENT:END-->"
    if start not in readme or end not in readme:
        return
    head, rest = readme.split(start, 1)
    block, tail = rest.split(end, 1)
    notes = {}
    if os.path.exists("descriptions.json"):
        with open("descriptions.json", encoding="utf-8") as f:
            notes = json.load(f)
    lines = []
    for r in found[:5]:
        note = escape(notes.get(r["name"], ""), quote=False)
        lines.append(f'- [**{r["name"]}**]({r["url"]}) ({r["pushedAt"][:10]})'
                     + (f": {note}" if note else ""))
    lines = lines or ["- Something new is on the way."]
    with open("README.md", "w", encoding="utf-8") as f:
        f.write(head + start + "\n" + "\n".join(lines) + "\n" + end + tail)


def main():
    os.makedirs("profile", exist_ok=True)
    user = query("""query($u: String!) { user(login: $u) {
      followers { totalCount }
      contributionsCollection {
        totalCommitContributions totalPullRequestContributions
        contributionCalendar { totalContributions
          weeks { contributionDays { contributionCount } } } } } }""", u=USER)["user"]

    repos = []
    for owner in OWNERS:
        data = query("""query($o: String!) { repositoryOwner(login: $o) {
          repositories(first: 100, privacy: PUBLIC, isFork: false, ownerAffiliations: OWNER) {
            nodes { stargazerCount
              languages(first: 10) { edges { size node { name color } } } } } } }""", o=owner)
        repos += (data["repositoryOwner"] or {}).get("repositories", {}).get("nodes", [])

    stats = user["contributionsCollection"]
    calendar = stats["contributionCalendar"]

    items = [("Contributions", calendar["totalContributions"]),
             ("Commits", stats["totalCommitContributions"]),
             ("Pull requests", stats["totalPullRequestContributions"]),
             ("Public repos", len(repos)),
             ("Stars", sum(r["stargazerCount"] for r in repos))]
    body = "".join(text(80 + i * 160, 95, v, 30, TEXT, "middle") +
                   text(80 + i * 160, 118, k, 13, MUTED, "middle")
                   for i, (k, v) in enumerate(items))
    card("overview", "Last 12 months at a glance", body, 140)

    weeks = [sum(d["contributionCount"] for d in w["contributionDays"])
             for w in calendar["weeks"]]
    peak = max(weeks + [1])
    step = 740 / max(len(weeks) - 1, 1)
    pts = " ".join(f"{30 + i * step:.1f},{190 - n / peak * 120:.1f}" for i, n in enumerate(weeks))
    body = (f'<polygon points="30,190 {pts} {30 + (len(weeks) - 1) * step:.1f},190" '
            f'fill="{ACCENT}" opacity="0.18"/>'
            f'<polyline points="{pts}" fill="none" stroke="{ACCENT}" stroke-width="2.5" '
            f'stroke-linejoin="round"/>'
            + text(770, 40, f"busiest week: {max(weeks, default=0)}", 13, MUTED, "end")
            + text(30, 212, "12 months ago", 12, MUTED)
            + text(770, 212, "now", 12, MUTED, "end"))
    card("activity", "Weekly contributions", body, 230)

    sizes, colors = Counter(), {}
    for repo in repos:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            sizes[name] += edge["size"]
            colors[name] = edge["node"]["color"] or MUTED
    total = sum(sizes.values())
    body, x = "", 30.0
    for i, (name, size) in enumerate(sizes.most_common(6)):
        share = size / total
        body += f'<rect x="{x:.1f}" y="62" width="{share * 740:.1f}" height="16" fill="{colors[name]}"/>'
        x += share * 740
        col, row = 30 + (i % 3) * 250, 112 + (i // 3) * 28
        body += f'<circle cx="{col + 6}" cy="{row - 4}" r="6" fill="{colors[name]}"/>'
        body += text(col + 20, row, f"{name}  {share:.1%}")
    if not total:
        body = text(30, 90, "No public code yet", 14, MUTED)
    card("languages", "Most used languages", body, 160)


if __name__ == "__main__":
    main()
    recent()
