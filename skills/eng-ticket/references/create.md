# Searching and creating tickets

Read only the section for the tracker you need. Prefer the tracker's MCP tools when they
are in your session and can write, then its CLI, then its HTTP API with a token from an
environment variable. Never print tokens. Send the ticket body: the file from the first
line after `---` to the end. Send the title from the `#` line.

To find what's connected, look at your own tool list, and run this. It prints env var
*names* only:

```sh
env | grep -oE '^(JIRA_BASE_URL|JIRA_API_TOKEN|GITLAB_HOST|GITLAB_API_URL|GITLAB_API_TOKEN|GITHUB_TOKEN|LINEAR_API_KEY)='
command -v gh glab
cat "${XDG_CONFIG_HOME:-$HOME/.config}/agent-setup/config.json" 2>/dev/null
```

To get the body for a CLI or API call, print it with:

```sh
python3 -c "import sys; print(open(sys.argv[1]).read().split('\n---\n', 1)[1].strip())" <ticket file>
```

## Linear

- **Search:** use the MCP "list issues" tool with a `query`, or the API below.
- **Create with MCP:** use a Linear MCP tool that can save or create an issue, with
  `team`, `title` and `description`. The `linear` server that agent-setup installs is
  read-only in some agents. If you only have read-only tools, say so and use the API, or
  keep the file local.
  Linear needs a team. Use the one named in the offer. If you have no guess, list the
  teams and ask the user.
- **Create with the API** (`LINEAR_API_KEY` set): write the request to
  `<work dir>/<key>-ticket-request.json` with your file-writing tool, then:
  ```sh
  curl -s https://api.linear.app/graphql -H "Authorization: $LINEAR_API_KEY" -H "Content-Type: application/json" --data @<work dir>/<key>-ticket-request.json
  ```
  The request body:
  ```json
  {"query": "mutation($input: IssueCreateInput!){issueCreate(input:$input){success issue{identifier url}}}",
   "variables": {"input": {"teamId": "<team id>", "title": "<title>", "description": "<body>"}}}
  ```
  Delete the request file after.

## GitHub Issues

- **Search:** `gh issue list --repo owner/name --search "<words>" --state all --limit 10`
- **Create:** pipe the body in:
  ```sh
  python3 -c "import sys; print(open(sys.argv[1]).read().split('\n---\n', 1)[1].strip())" <ticket file> | gh issue create --repo owner/name --title "<title>" --body-file -
  ```
  With no repo named, use the current repo's `origin`.

## Jira

- **Search:** the MCP search tool with JQL `text ~ "<words>"`, or
  `curl -s -u "$JIRA_EMAIL:$JIRA_API_TOKEN" -G "$JIRA_BASE_URL/rest/api/2/search" --data-urlencode 'jql=text ~ "<words>"' --data-urlencode 'fields=summary,status'`
- **Create:** the MCP "create issue" tool with the project key, issue type (ask if not
  known; default "Task"), summary and description. With the API, write the request to
  `<work dir>/<key>-ticket-request.json` and POST it to `$JIRA_BASE_URL/rest/api/2/issue`
  with `-u "$JIRA_EMAIL:$JIRA_API_TOKEN" -H "Content-Type: application/json" --data @<file>`.
  The v2 API takes the description as plain text, so markdown shows as written.
  Delete the request file after.

## GitLab Issues

- **Search:** `glab issue list --repo group/project --search "<words>"`
- **Create:**
  ```sh
  python3 -c "import sys; print(open(sys.argv[1]).read().split('\n---\n', 1)[1].strip())" <ticket file> | glab issue create --repo group/project --title "<title>" --description-file -
  ```
  Or the MCP "create issue" tool, or the API: POST to
  `$GITLAB_API_URL/projects/<url-encoded path>/issues` with `title` and `description`.

## Anything else

If an MCP server for another tracker is in your session, use its search and create
tools. Otherwise keep the file local and tell the user they can paste it.
