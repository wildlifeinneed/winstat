# Updating the County Dispatch Policy from a New WIN Spreadsheet

How to apply a new version of the *"Spreadsheet of WIN Volunteers for
dispatchers"* to the dispatcher's per-county policy. Last used for the
**Dec 5, 2026** sheet (33 counties changed).

## Where the policy lives

| Copy | Location | Role |
|---|---|---|
| **Live** | Worker KV key `policy_json` (read via `?mode=policy`) | What the dispatcher and Policy Editor actually use |
| Fallback | `docs/data/policy.json` in this repo | Used only if the Worker can't be reached; also the file this process edits |
| History | Worker KV `policy_snapshot_*` | Automatic snapshot on every save; restore from the Policy Editor's **Version History** |

Keep the live copy and `docs/data/policy.json` identical. Updating only the
repo file changes nothing for dispatchers.

## Rules

1. **Never put volunteer contact details in the policy.** The policy is public
   (anyone can GET `?mode=policy`, and `docs/` is served by GitHub Pages).
   - Leave out volunteer phone numbers and last names.
   - Use first names only ("Sue may respond…"). Add a last initial when two
     people share a first name in the same area (e.g. "Kelly M.").
   - For a sheet note like *"W.C. not on Connecteam – call or text <name>
     <phone>"*, write instead: *"A W.C. volunteer here is not on Connecteam;
     see the dispatcher spreadsheet to call or text them."*
   - Area coordinator names/phones are not part of the policy (coordinators
     come from Monday via `refresh_monday.py`).
2. **Facility phone numbers: the spreadsheet is NOT the source of truth.** The
   sheet is hand-entered and its numbers can be wrong. Facility phones come
   from the PAWR website / Monday (`docs/data/facilities.json`,
   `docs/data/rehabbers.json`), which are more reliable:
   - When a referral target's name matches `facilities.json` (directly or via
     `facility_name_map.json`), the dispatcher **always shows the facilities
     phone** and flags any mismatch (`resolveReferralPhone` in
     `docs/assets/decision.js`).
   - When adding a target, look up its phone in `facilities.json` /
     `rehabbers.json` first and use that. Use the sheet's number only for
     organizations that aren't PA rehab facilities (PGC, ACCT Philly,
     out-of-state centers like Tri-State), and verify it on the org's website.
   - Don't "correct" an existing policy phone to match the sheet without
     checking it against those sources.
3. **Don't commit the spreadsheet.** Keep the latest applied copy in `data/`
   (git-ignored) so the next update can be diffed against it.

## Steps

### 0. Update your local copy first

GitHub Actions commits fresh Monday data (volunteer counts, rehabbers,
facilities) to the repo on GitHub every day; your Mac only gets it on a pull.
Before starting, make sure nothing is half-done (`git status` clean apart from
untracked scratch), then:

Double-click **`tools/git_sync.command`** in Finder (it opens Terminal, pulls,
and pushes any local commits; output is also saved to
`artifacts/git_sync.log`). Or in Terminal:

```bash
cd ~/Projects/PA-Wildlife-Rehab
git pull --rebase origin main
```

This gives the audit current Monday counts, brings in any policy commit made
from another machine, and avoids conflicts when you push at the end. Check
that the newest "Auto-refresh dispatcher data" commit in `git log` is recent.

### 1. Save the new sheet and see what changed

Copy the new sheet into `data/` (git-ignored), then diff it against the last
applied sheet:

```bash
python3 tools/policy_sheet_diff.py \
  "data/Spreadsheet of WIN Volunteers for dispatchers updated Dec 5.xlsx" \
  "data/<new sheet>.xlsx"
```

The output lists added/removed/changed rows per Area. Rows that only moved
(e.g. a county re-sorted) or only changed volunteer counts need no policy edit:
counts come live from Monday, not from the policy.

### 1b. Audit the sheet against the app's data

```bash
python3 tools/policy_sheet_audit.py "data/<new sheet>.xlsx" --md /tmp/sheet_audit.md
```

Lists discrepancies only; it does not change the policy:

1. **Volunteer counts per county**: sheet vs Monday (`county_capacity.json`).
   Sheet *C & T* = all C&T volunteers (Monday `ct_no_rvs` + `ct_rvs`),
   *RVS C & T* = `ct_rvs`, *W.C.* = `courier`. Monday is the system of
   record, so a mismatch usually means the sheet needs updating (or a
   volunteer's roles/county in Monday are wrong).
2. **County coverage**: counties in the sheet but not in the policy, and the
   reverse.
3. **Facility phones**: numbers written in the sheet that differ from
   `facilities.json` / `rehabbers.json`. The app numbers win; send the list to
   whoever maintains the sheet.

Make sure the Monday counts are current: the report prints the
`generated_at` of the capacity file. If the local copy is old, `git pull`
first, or pass `--capacity` a fresh copy saved from
`https://wildlifeinneed.github.io/winstat/data/county_capacity.json`. Volunteer names
and phones are never printed.

Send the list to the sheet's owner; nothing in the policy depends on the
sheet's counts (the dispatcher reads live counts from Monday).

### 2. Confirm the live policy matches the repo file

Open `https://pa-wildlife-dispatcher.winstat.workers.dev/?mode=policy` and
compare it with `docs/data/policy.json`. If someone saved edits in the Policy
Editor since the last update, start from the live copy (save it over
`docs/data/policy.json` first) so those edits aren't lost.

### 3. Translate each change into `docs/data/policy.json`

Per county, in `counties.<Name>`:

| Sheet instruction | Policy fields |
|---|---|
| "Enter dispatch for captures, transports and RVS" | `dispatch_enabled: true`, `allowed_issues: "all"`, `referral_targets: []` |
| "Enter dispatch for transports" (+ "Refer other calls to …") | `allowed_issues: ["transport"]`; each referral target gets `for_issues: ["capture","rvs_capture"]` |
| "Enter dispatch for captures and transports" + "Refer RVS to X" | `allowed_issues: ["capture","transport"]`; X gets `for_issues: ["rvs_capture"]` |
| "Do not enter dispatch / Refer all calls to …" | `dispatch_enabled: false`; targets get all three issues |
| "RVS bats only", "birds only", etc. | `species_scope`, e.g. `{"rvs": ["bats"]}` |
| Free-text guidance (availability, "may respond", time windows, species exceptions like "fox with mange → PGC") | `special_notes` (always shown for that county). The engine can't refer out one species, so species exceptions are notes only. |

Remove old notes that no longer apply (e.g. expired blackout dates) and drop
referral targets when the county now dispatches everything. Phone strings are
digits only (`"8337429453"`).

### 4. Check phones and preview the behavior change

Keep a copy of the previous policy (e.g. `git show HEAD:docs/data/policy.json > /tmp/old_policy.json`), then:

```bash
node tools/policy_check.js /tmp/old_policy.json
npm test
```

`policy_check.js` prints:
- targets whose policy phone differs from `facilities.json` (dispatcher shows
  the facilities phone; fix the policy phone to match),
- targets with no facilities match (dispatcher shows the policy phone; verify
  each one),
- every county whose Capture / Transport / RVS recommendation changes, and
  which counties' notes changed. Read this list against the sheet diff.

Optionally open `docs/policy-editor.html` locally (served via
`python3 -m http.server -d docs`) and use **Preview recommendation** on a few
changed counties.

### 5. Commit and push the repo copy

Commit, then double-click `tools/git_sync.command` (pull + push), or:

```bash
git pull --rebase origin main
git add docs/data/policy.json
git commit -m "policy: apply <date> WIN spreadsheet"
git push origin main
```

Update `_comment` / `_source_spreadsheet` in `policy.json` to name the new
sheet.

### 6. Make it live (automatic)

Pushing a change to `docs/data/policy.json` runs the **Push policy live**
workflow (`.github/workflows/push-policy.yml`). It:

1. validates the file,
2. checks that the live policy equals the **previous** repo version. If it
   doesn't, someone saved edits in the Policy Editor that the repo lacks; the
   workflow does NOT overwrite them, opens a GitHub issue listing the counties,
   and fails. Fix by merging those edits into `policy.json` and pushing again,
   or re-run the workflow manually (Actions → Push policy live → Run workflow)
   with **force** checked,
3. snapshots the current live policy as `policy_snapshot_<time>` (restorable
   from the Policy Editor's **Version History**),
4. writes the new policy to KV and reads it back until it matches.

Check it in GitHub → Actions → **Push policy live** (green = live). To roll
back: Policy Editor → Version History → Restore → Save.

Edits made directly in the Policy Editor are still fine for quick fixes, but
copy them into `docs/data/policy.json` afterwards (Policy Editor → Download JSON)
so the next push doesn't stop on them.

#### Manual fallback (if the workflow can't run)

Save the pushed file through the same `save_policy` endpoint the editor uses.
This keeps the automatic snapshot, so the previous version stays restorable in
**Version History**.

1. Wait ~1 minute after the push, then open
   `https://wildlifeinneed.github.io/winstat/policy-editor.html`.
2. Open the browser's developer console (Safari: Develop → Show JavaScript
   Console; Chrome: View → Developer → JavaScript Console) and paste:

```js
(async () => {
  const policy = await fetch('data/policy.json', { cache: 'no-store' }).then(r => r.json());
  const password = prompt('Policy editor password');
  if (!password) return console.log('Cancelled');
  const r = await fetch('https://pa-wildlife-dispatcher.winstat.workers.dev/?mode=save_policy', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ password, policy })
  });
  console.log(r.status, await r.json());
})();
```

3. Expect `200 {ok: true, snapshot_key: "policy_snapshot_…"}`. A `401` means
   the password was wrong; nothing was saved.
4. Reload the Policy Editor and spot-check two or three changed counties
   (Preview recommendation). To undo, use **Version History → Restore** on
   the snapshot from step 3, then **Save**.

## Change log

| Date | Sheet | Notes |
|---|---|---|
| 2026-06 | update March 24 | Initial hand transcription |
| 2026-12-19 | updated Dec 5 | 33 counties; blackouts removed; Area 08 now dispatches all; Adams/Schuylkill/Delaware transport-only; volunteer contacts replaced with spreadsheet pointers |
| 2026-12-19 | updated Dec 5 (re-run) | Dry run of the full process; no county changes. Added `_last_reviewed` to test the automatic Push policy live workflow |
