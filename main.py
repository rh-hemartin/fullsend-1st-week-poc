import json
import os
from subprocess import run
from tempfile import TemporaryDirectory, NamedTemporaryFile
from pathlib import Path

import anthropic
import requests
from dotenv import load_dotenv
from flask import Flask, request
from langfuse import get_client
from opentelemetry.instrumentation.anthropic import AnthropicInstrumentor

load_dotenv()

LOCAL_PORT = 5000

app = Flask(__name__)

AnthropicInstrumentor().instrument()
langfuse = get_client()

claude = anthropic.AnthropicVertex(
    project_id=os.environ["ANTHROPIC_VERTEX_PROJECT_ID"],
    region=os.environ["CLOUD_ML_REGION"],
)

with open("agents/triage.md") as fd:
    triage_system_prompt = fd.read()

with open("agents/code-generator.md") as fd:
    code_generator_system_prompt = fd.read()

def summarize_issue(issue: dict, action: str) -> str:
    """Send the issue to Claude for summarization and triage."""
    issue_text = (
        f"Repository: {issue.get('repository', {}).get('full_name', 'unknown')}\n"
        f"Title: {issue.get('title', 'No title')}\n"
        f"Author: {issue.get('user', {}).get('login', 'unknown')}\n"
        f"Body:\n{issue.get('body', 'No description provided.')}"
    )

    response = claude.messages.create(
        model="claude-opus-4-6",
        max_tokens=4096,
        system=triage_system_prompt,
        messages=[{"role": "user", "content": issue_text}],
    )

    return next(
        (block.text for block in response.content if block.type == "text"), ""
    )

def triage(payload: dict) -> None:
    action = payload.get("action", "unknown")
    issue = payload.get("issue", {})
    repo = payload.get("repository", {}).get("full_name", "unknown")

    # Attach repo info for the summarizer
    issue["repository"] = payload.get("repository", {})

    print(f"\n{'='*60}")
    print(f"Issue {action}: {repo}#{issue.get('number')} — {issue.get('title')}")
    print(f"{'='*60}")

    summary = summarize_issue(issue, action)

    comments_url = issue.get("comments_url")
    if comments_url:
        github_token = os.environ.get("GITHUB_TOKEN")
        resp = requests.post(
            comments_url,
            headers={
                "Authorization": f"Bearer {github_token}",
                "Accept": "application/vnd.github+json",
            },
            json={"body": summary},
        )
        if resp.ok:
            print(f"Posted comment to issue #{issue.get('number')}")
        else:
            print(f"Failed to post comment: {resp.status_code} {resp.text}")


def pull_request(payload: dict) -> None:
    repo = payload.get("repository", {}).get("ssh_url", "")
    triage_information = ""

    comments_url = payload.get("issue", {}).get("comments_url", "")
    if comments_url:
        github_token = os.environ.get("GITHUB_TOKEN")
        resp = requests.get(
            comments_url,
            headers={
                "Authorization": f"Bearer {github_token}",
                "Accept": "application/vnd.github+json",
            },
        )
        if resp.ok:
            for comment in resp.json():
                body = comment.get("body", "")
                if body.startswith("# Triage Report"):
                    triage_information = body
                    break
        else:
            raise Exception("failed to get comments")
    else:
        raise Exception("URL for comments not found")

    if not triage_information:
        raise Exception("No triage information")

    with TemporaryDirectory(delete=False) as dir:
        print(f"Cloning '{repo}' to '{dir}'...")
        run(["git", "clone", repo, dir, "--depth=1"], check=True)

        prompt_file = NamedTemporaryFile(mode="w", dir=dir)
        prompt_file.write(triage_information)
        prompt_file.flush()
        prompt = code_generator_system_prompt.format(
            issue_file=prompt_file.name,
            issue_url=payload.get("issue", {}).get("issue_url", ""),
        )

        run(
            ["python", "code-generator.py", dir, prompt],
            check=True,
            capture_output=True,
            text=True,
        )

        with open(Path(dir) / "CHANGE_SUMMARY.md") as fd:
            summary = fd.read()

        prompt_file.close()
        run(["rm", "CHANGE_SUMMARY.md"], cwd=dir, check=True)
        run(["git", "checkout", "-b", "fix-issue"], cwd=dir, check=True)
        run(["git", "status"], cwd=dir, check=True)
        run(["git", "add", "."], cwd=dir, check=True)
        run(["git", "commit", "-s", "-m", "Issue solved"], cwd=dir, check=True)
        run(["git", "push", "-u", "origin", "fix-issue"], cwd=dir, check=True)

        repo_full_name = payload.get("repository", {}).get("full_name", "")
        issue_number = payload.get("issue", {}).get("number")
        github_token = os.environ.get("PR_GITHUB_TOKEN")
        pr_title = f"Fix issue #{issue_number}"
        pr_body = summary or "Automated fix"
        resp = requests.post(
            f"https://api.github.com/repos/{repo_full_name}/pulls",
            headers={
                "Authorization": f"Bearer {github_token}",
                "Accept": "application/vnd.github+json",
            },
            json={
                "title": pr_title,
                "body": pr_body,
                "head": "fix-issue",
                "base": "main",
            },
        )
        if resp.ok:
            print(f"Opened PR: {resp.json().get('html_url')}")
        else:
            print(f"Failed to open PR: {resp.status_code} {resp.text}")


@app.route("/webhook", methods=["POST"])
def handle_webhook():
    event_type = request.headers.get("X-GitHub-Event", "unknown")
    payload = json.loads(request.json["payload"])
    action = payload.get("action", "unknown")

    if event_type == "issues" and action in ("opened", "edited", "reopened"):
        triage(payload)
    elif event_type == "issue_comment":
        comment_body = payload.get("comment", {}).get("body", "")
        comment_author = payload.get("comment", {}).get("user", {}).get("login", "")
        if comment_author == "rh-hemartin" and comment_body == "/implement":
            pull_request(payload)
    else:
        print(f"Ignoring event: {event_type}")
        return "OK", 200

    langfuse.flush()
    return "OK", 200


def main():
    try:
        langfuse.auth_check()
    except Exception as err:
        print("Error while checking langfuse authentication state, guessing it is false")

    print(f"Listening for GitHub issue webhooks on port {LOCAL_PORT}...\n")
    app.run(port=LOCAL_PORT)


if __name__ == "__main__":
    main()
