#!/usr/bin/env node
// Policy update helper. Usage:
//   node tools/policy_check.js                      # phone check of docs/data/policy.json
//   node tools/policy_check.js <old_policy.json>    # + behavior diff old -> current
//
// 1) PHONE CHECK: for every referral target, shows which phone the dispatcher
//    will actually display. Facility phones from docs/data/facilities.json
//    (sourced from the PAWR website / Monday) WIN over the hand-entered
//    spreadsheet phone (see decision.js resolveReferralPhone). Targets that do
//    NOT match a facility fall back to the policy phone, so those are listed
//    for a manual sanity check against rehabbers.json / the org's website.
// 2) BEHAVIOR DIFF: runs the production decision engine (applyCountyPolicy)
//    for Capture / Transport / RVS in every county under the old and new policy
//    and prints only the counties whose recommendation changes.
'use strict';
const fs = require('fs');
const path = require('path');
const root = path.join(__dirname, '..');
const D = require(path.join(root, 'docs/assets/decision.js'));
const load = p => JSON.parse(fs.readFileSync(p, 'utf8'));

const policy = load(path.join(root, 'docs/data/policy.json'));
const facilities = load(path.join(root, 'docs/data/facilities.json'));
const aliasMap = load(path.join(root, 'docs/data/facility_name_map.json'));
const rehabbers = load(path.join(root, 'docs/data/rehabbers.json'));
const idx = D.buildFacilityPhoneIndex(facilities, aliasMap);
const digits = s => String(s || '').replace(/\D/g, '');
const rehabPhones = new Set(rehabbers.map(r => digits(r.phone)).filter(Boolean));

const overridden = new Map(), unmatched = new Map();
for (const [county, v] of Object.entries(policy.counties)) {
  for (const t of v.referral_targets || []) {
    const r = D.resolveReferralPhone(t, idx);
    const key = t.name + ' | ' + t.phone;
    if (r.source === 'facilities' && r.discrepancy) {
      const e = overridden.get(key) || { name: t.name, policy: t.phone, shown: r.phone, fac: r.facilityName, counties: [] };
      e.counties.push(county); overridden.set(key, e);
    } else if (r.source === 'policy') {
      const e = unmatched.get(key) || { name: t.name, policy: t.phone, inRehabbers: rehabPhones.has(digits(t.phone)), counties: [] };
      e.counties.push(county); unmatched.set(key, e);
    }
  }
}
console.log('== Spreadsheet phone differs from facilities.json (dispatcher shows the facilities phone, flagged) ==');
for (const e of overridden.values()) console.log(`  ${e.name}: policy ${e.policy} -> shown ${e.shown} (${e.fac}) [${e.counties.join(', ')}]`);
if (!overridden.size) console.log('  none');
console.log('\n== Targets with no facilities.json match (dispatcher shows the POLICY phone; verify these) ==');
for (const e of unmatched.values()) console.log(`  ${e.name}: ${e.policy}${e.inRehabbers ? '  (matches a rehabbers.json phone)' : ''} [${e.counties.join(', ')}]`);

const oldPath = process.argv[2];
if (oldPath) {
  const o = load(oldPath).counties, n = policy.counties;
  const sc = [['Capture', false, 'capture'], ['Transport', false, 'transport'], ['RVS', true, 'capture']];
  const show = (p, [, rvs, iss]) => {
    const r = D.applyCountyPolicy({ action: 'connecteam_task', reasoning: [] }, p, iss, rvs);
    return r.action === 'refer_out' ? 'Refer: ' + (r.referral_targets || []).map(t => t.name).join(', ') : 'Dispatch';
  };
  console.log('\n== Recommendation changes (old -> new) ==');
  for (const k of Object.keys(n)) {
    const d = sc.map(s => [s[0], show(o[k], s), show(n[k], s)]).filter(x => x[1] !== x[2]);
    if (d.length) console.log(k + '\n' + d.map(x => `  ${x[0]}: ${x[1]} -> ${x[2]}`).join('\n'));
  }
  const notes = Object.keys(n).filter(k => (o[k] || {}).special_notes !== n[k].special_notes);
  console.log('\n== Special notes changed ==\n  ' + (notes.join(', ') || 'none'));
}
