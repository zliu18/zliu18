#!/usr/bin/env python3
"""Update only the managed regions of the public GitHub profile README."""

import argparse
import html
import json
import os
from pathlib import Path
import re
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
API = "https://api.github.com"


def github_get(path):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-repository-sync",
               "X-GitHub-Api-Version": "2022-11-28"}
    token = os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    with urlopen(Request(API + path, headers=headers), timeout=30) as response:
        return json.load(response)


def fetch_repositories(owner, get=github_get):
    # This endpoint lists public repositories only; never query /user/repos.
    result = []
    for page in range(1, 101):
        query = urlencode({"type": "owner", "sort": "full_name", "direction": "asc",
                           "per_page": 100, "page": page})
        batch = get("/users/" + quote(owner, safe="") + "/repos?" + query)
        if not isinstance(batch, list):
            raise ValueError("Unexpected repository response; README was not changed")
        result.extend(batch)
        if len(batch) < 100:
            if not result:
                raise ValueError("Empty repository response; README was not changed")
            ids = [item["id"] for item in result]
            if len(ids) != len(set(ids)):
                raise ValueError("Repository listing changed during pagination; retry later")
            return result
    raise ValueError("Pagination limit reached; README was not changed")


def cell(text):
    text = " ".join(str(text or "用途待补充").split())
    if len(text) > 140:
        text = text[:137] + "…"
    text = html.escape(text, quote=False)
    for char in ("\\", "|", "`", "*", "_", "[", "]"):
        text = text.replace(char, "\\" + char)
    return text


def public_repositories(repositories, config):
    owner = config["owner"].casefold()
    excluded = {name.casefold() for name in config.get("exclude", [])} | {owner}
    result = []
    for repo in repositories:
        if repo.get("private") is not False:
            continue
        if repo.get("visibility", "public") != "public":
            continue
        if repo.get("owner", {}).get("login", "").casefold() != owner:
            continue
        name = repo.get("name", "")
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
            raise ValueError("Unexpected repository name")
        if name.casefold() in excluded or repo.get("disabled"):
            continue
        result.append(repo)
    return sorted(result, key=lambda r: r["name"].casefold())


def render(repositories, config):
    repos = public_repositories(repositories, config)
    categories = config["categories"]
    fallback = "待分类"
    if len(categories) != len(set(categories)) or fallback not in categories:
        raise ValueError("Categories must be unique and include 待分类")
    entries = config["repositories"]
    by_id = {entry["id"]: entry for entry in entries}
    by_name = {entry["name"].casefold(): entry for entry in entries}
    current_ids = {repo["id"]: repo for repo in repos}
    current_names = {repo["name"].casefold(): repo for repo in repos}
    groups = {category: [] for category in categories}
    owner = config["owner"]

    def link(repo):
        return "[" + cell(repo["name"]) + "](https://github.com/" + owner + "/" + repo["name"] + ")"

    for repo in repos:
        entry = by_id.get(repo["id"], by_name.get(repo["name"].casefold(), {}))
        category = entry.get("category", fallback)
        if category not in groups:
            raise ValueError("Unknown category in profile-config.json: " + category)
        groups[category].append(repo)

    quick_rows = []
    for group in config.get("quick_links", []):
        found = []
        for name in group["repositories"]:
            entry = by_name.get(name.casefold(), {})
            repo = current_ids.get(entry.get("id")) or current_names.get(name.casefold())
            if repo:
                found.append(link(repo))
        if found:
            quick_rows.append("| " + cell(group["label"]) + " | " + " · ".join(found) + " |")
    quick = "\n".join(["| 方向 | 入口 |", "| --- | --- |"] + quick_rows) if quick_rows else "暂无快速入口。"

    directory = [f"共 **{len(repos)}** 个公开仓库；展开分类查看。", "",
                 "Fork 为上游项目的分支副本，不代表所有项目均由我原创或持续维护。", ""]
    for category, items in groups.items():
        if not items:
            continue
        directory += ["<details>", f"<summary><strong>{html.escape(category)}</strong> · {len(items)} 个</summary>", "",
                      "| 仓库 | 用途 | 类型 |", "| --- | --- | --- |"]
        for repo in items:
            kind = "Fork" if repo.get("fork") else "独立仓库"
            if repo.get("archived"):
                kind += " · 已归档"
            directory.append("| " + link(repo) + " | " + cell(repo.get("description")) + " | " + kind + " |")
        directory += ["", "</details>", ""]
    return quick, "\n".join(directory).rstrip()


def replace_region(text, region, content):
    start = "<!-- " + region + ":START -->"
    end = "<!-- " + region + ":END -->"
    if text.count(start) != 1 or text.count(end) != 1:
        raise ValueError("Missing or duplicate README markers: " + region)
    before, rest = text.split(start)
    _, after = rest.split(end)
    return before + start + "\n\n" + content + "\n\n" + end + after


def generate(readme, repositories, config):
    quick, directory = render(repositories, config)
    result = replace_region(readme, "PROFILE-QUICKLINKS", quick)
    return replace_region(result, "PROFILE-DIRECTORY", directory)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repos-json", type=Path, help="Use a local API-response fixture (no network)")
    parser.add_argument("--check", action="store_true", help="Verify generated README without writing")
    args = parser.parse_args()
    config = json.loads((ROOT / "profile-config.json").read_text(encoding="utf-8"))
    if not re.fullmatch(r"[A-Za-z0-9-]+", config["owner"]):
        raise ValueError("Invalid GitHub owner")
    repositories = (json.loads(args.repos_json.read_text(encoding="utf-8")) if args.repos_json
                    else fetch_repositories(config["owner"]))
    path = ROOT / "README.md"
    old = path.read_text(encoding="utf-8")
    new = generate(old, repositories, config)
    if new == old:
        print("README is up to date.")
    elif args.check:
        raise SystemExit("README needs an update.")
    else:
        path.write_text(new, encoding="utf-8")
        print("Updated managed README sections.")


if __name__ == "__main__":
    main()
