---
name: ui-mockup
description: >
  Show UI design options before anyone builds them, as clickable prototypes in plain HTML
  files that open in any browser: "mock up the settings page", "show me design options",
  "what would this look like?", "can I see the design you had in mind?", "try a few layouts
  for X", "make it match the sidebar", "prototype this", "make a clickable mockup", "how
  would this flow work?". Builds 2-3 options in the app's own look that you can click
  through, takes feedback per part, and saves the chosen design and how it behaves to a
  design file that eng-plan reads. For system or architecture design, use eng-plan.
---

# Mock up a UI

You design the screens yourself, in this conversation: the feedback loop needs the user.
The output is **plain files**, never a tool-specific preview, so it works in any agent.

Each option is a **basic prototype**: the user clicks through it to see how the screen
works, not only how it looks. The same file, plus the design file, tells the agent that
builds it later what each control does. Keep it basic: fake data in memory, no backend,
no real auth, no persistence past a page reload.

## 1. Gather

- **The ask**: the screen or component, what it must show and do (the main flow: what
  the user clicks, types or picks, and what happens), and the ticket or plan
  key if there is one (the lowercase ticket ID, else a kebab-case slug of the title; the
  same key the other eng-* stage files use). First run `python3 -c "import os,glob,subprocess as s; g=s.run(['git','rev-parse','--path-format=absolute','--git-common-dir'],capture_output=True,text=True).stdout.strip(); r=os.environ.get('AGENT_PLANS_DIR') or os.path.expanduser('~/.local/state/agent-plans'); w=os.path.join(r, os.path.basename(os.path.dirname(g) if g else os.getcwd())); print('work dir:', w); [print(f, *[l.strip() for l in open(f) if l.startswith(('**HEAD:**', '**Tree clean:**'))] if f.endswith(('-verify.md', '-review.md')) else []) for f in sorted(glob.glob(os.path.join(w, '*')))]"`: it prints
  the **work dir** (this repo's folder outside the repo, for stage files) and its files. Check for `<work dir>/<key>-discovery.md`
  and an existing `<work dir>/<key>-design.md` (then this is a revision).
- **The app's look**, from the code, in as few reads as you can: the design tokens or
  theme (CSS variables, Tailwind config, theme files), the layout shell, and one or two
  existing screens or components closest to this one. Note the real spacing scale,
  colours, type sizes, radii and component patterns. Reuse them; don't invent a new style.
  If the user points at a reference ("match the sidebar"), read that component first.

Ask at most one short question, and only if the screen's purpose or main flow is unclear.

## 2. Build 2-3 options

Write one self-contained file, `<work dir>/<key>-design.html`, with your file-writing tool
(it lives outside the repo, so nothing reaches git):
- Plain HTML, inline CSS and inline vanilla JS, no build step, no libraries and no
  network requests: copy the tokens' values in, use system fonts unless the app ships its
  own, and use realistic sample data from the domain (not lorem ipsum), held in a JS array.
- **Make it work.** The main flow runs end to end in each option: buttons, tabs, menus,
  dialogs and links do what they would do; filters, search and sorting change the list;
  forms validate and show their error and success messages; adding, editing or deleting
  updates the sample data on the page. Fake slow actions with a short timeout so the
  loading state shows. Leave out anything outside the screen being designed: a link that
  leaves it shows a small "not part of this mockup" note instead of doing nothing.
- **Show how it works.** Give each option a short "Try this" list under its heading (2-5
  steps, e.g. "1. Type 'ac' in search. 2. Click Archive on a row: it moves to the Archived
  tab and an Undo toast appears"). It guides the user, and it is the behaviour the agent
  will build.
- The options side by side or stacked, each with a heading `Option A/B/C: <idea in a
  few words>`. Make them genuinely different (layout, hierarchy or interaction), not
  colour swaps.
- Label the parts the user may want to mix (`A1 header`, `A2 filter bar`, …) so they can
  answer per part: "A's tabs with B's list".
- Show the states that matter: empty, loading or error, and a long-content case, if the
  screen has them. Reach them through the flow where you can (delete every row to see the
  empty state), and add a small state switcher above each option (`Normal | Empty |
  Loading | Error | Long`) so the user can jump to any of them.
- Keep each option's script separate (one function or block per option) so options don't
  share state, and so a part can be lifted out unchanged when the user mixes parts.

Tell the user the absolute path, how to open it (`xdg-open <path>` on Linux, `open
<path>` on macOS, or a browser's File > Open), and to try each option's "Try this" steps.
If your tool can open a local HTML page without installing anything, load it once, follow
each option's "Try this" steps and check the browser console for errors, to catch broken
interactions and layout mistakes before the user does. Don't publish it anywhere or upload
it: it stays on this machine.

## 3. Iterate

Take feedback per labelled part, on how it looks and how it behaves ("B's delete should
ask first"). Rewrite the same file in place for each round (say what changed, in one line
per part), until the user picks a direction. Keep at most one or two
options in later rounds.

## 4. Save the chosen design

When the user picks, reduce the HTML file to the chosen design only, still clickable
with its "Try this" steps and state switcher, and write
`<work dir>/<key>-design.md` with
`mkdir -p <work dir> && cat > <work dir>/<key>-design.md <<'EOF'` … `EOF`
(plain: no variables; fill in the work dir's absolute path; it creates the folder and
writes the file in one call). Keep it to about 20 lines. The **Behaviour** lines are what
the prototype does, written for the agent that builds it; mark anything the prototype
fakes that the real build must do differently (for example, a real API call):

```
# Design: <key> <screen>
**Mockup:** <absolute path to the .html file>
**Chosen:** <option and parts, e.g. "B, with A's tabs (A2)">
**Layout:** <one line>
**Components reused:** <existing components or patterns, file paths>
**Tokens:** <the spacing, colour and type values used, by token name>
**Behaviour:** <one line per interaction: trigger -> result, e.g. "Archive on a row -> row moves to Archived, Undo toast for 5s">
**States:** <empty / loading / error / long content: one line each, or "n/a">
**Rejected:** <option: why, one line each>
**Open questions:** <one line each, or "none">
```

Then offer eng-plan for the build. eng-plan passes this file to the architect, and a UI
step in the plan cites it as its design source. Don't implement the screen here.
