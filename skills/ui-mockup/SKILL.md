---
name: ui-mockup
description: >
  Show UI design options before anyone builds them, as plain HTML files that open in any
  browser: "mock up the settings page", "show me design options", "what would this look
  like?", "can I see the design you had in mind?", "try a few layouts for X", "make it
  match the sidebar". Builds 2-3 options in the app's own look, takes feedback per part,
  and saves the chosen design to a design file that eng-plan reads. For system or
  architecture design, use eng-plan.
---

# Mock up a UI

You design the screens yourself, in this conversation: the feedback loop needs the user.
The output is **plain files**, never a tool-specific preview, so it works in any agent.

## 1. Gather

- **The ask**: the screen or component, what it must show and do, and the ticket or plan
  key if there is one (the lowercase ticket ID, else a kebab-case slug of the title; the
  same key the other eng-* stage files use). First run `python3 -c "import os,glob,subprocess as s; g=s.run(['git','rev-parse','--path-format=absolute','--git-common-dir'],capture_output=True,text=True).stdout.strip(); r=os.environ.get('AGENT_PLANS_DIR') or os.path.expanduser('~/.local/state/agent-plans'); w=os.path.join(r, os.path.basename(os.path.dirname(g) if g else os.getcwd())); print('work dir:', w); [print(f, *[l.strip() for l in open(f) if l.startswith(('**HEAD:**', '**Tree clean:**'))] if f.endswith('-verify.md') else []) for f in sorted(glob.glob(os.path.join(w, '*')))]"`: it prints
  the **work dir** (this repo's folder outside the repo, for stage files) and its files. Check for `<work dir>/<key>-discovery.md`
  and an existing `<work dir>/<key>-design.md` (then this is a revision).
- **The app's look**, from the code, in as few reads as you can: the design tokens or
  theme (CSS variables, Tailwind config, theme files), the layout shell, and one or two
  existing screens or components closest to this one. Note the real spacing scale,
  colours, type sizes, radii and component patterns. Reuse them; don't invent a new style.
  If the user points at a reference ("match the sidebar"), read that component first.

Ask at most one short question, and only if the screen's purpose is unclear.

## 2. Build 2-3 options

Write one self-contained file, `<work dir>/<key>-design.html`, with your file-writing tool
(it lives outside the repo, so nothing reaches git):
- Plain HTML and inline CSS, no build step and no network requests: copy the tokens'
  values in, use system fonts unless the app ships its own, and use realistic sample data
  from the domain (not lorem ipsum).
- The options side by side or stacked, each with a heading `Option A/B/C: <idea in a
  few words>`. Make them genuinely different (layout, hierarchy or interaction), not
  colour swaps.
- Label the parts the user may want to mix (`A1 header`, `A2 filter bar`, …) so they can
  answer per part: "A's tabs with B's list".
- Show the states that matter: empty, loading or error, and a long-content case, if the
  screen has them.

Tell the user the absolute path and how to open it (`xdg-open <path>` on Linux, `open
<path>` on macOS, or a browser's File > Open). If your tool can show a local HTML page or
screenshot it without installing anything, look at it once to catch layout mistakes. Don't
publish it anywhere or upload it: it stays on this machine.

## 3. Iterate

Take feedback per labelled part. Rewrite the same file in place for each round (say what
changed, in one line per part), until the user picks a direction. Keep at most one or two
options in later rounds.

## 4. Save the chosen design

When the user picks, reduce the HTML file to the chosen design only, and write
`<work dir>/<key>-design.md` with
`mkdir -p <work dir> && cat > <work dir>/<key>-design.md <<'EOF'` … `EOF`
(plain: no variables; fill in the work dir's absolute path; it creates the folder and
writes the file in one call). Keep it to about 15 lines:

```
# Design: <key> <screen>
**Mockup:** <absolute path to the .html file>
**Chosen:** <option and parts, e.g. "B, with A's tabs (A2)">
**Layout:** <one line>
**Components reused:** <existing components or patterns, file paths>
**Tokens:** <the spacing, colour and type values used, by token name>
**States:** <empty / loading / error / long content: one line each, or "n/a">
**Rejected:** <option: why, one line each>
**Open questions:** <one line each, or "none">
```

Then offer eng-plan for the build. eng-plan passes this file to the architect, and a UI
step in the plan cites it as its design source. Don't implement the screen here.
