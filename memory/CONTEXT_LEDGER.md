# Target Context Ledger

Instructions for AI: Whenever you start testing a new target, add it to this ledger. Update its status as you progress through the phases.

## Active Targets

| Target Domain | Scope | Current Phase | Notes |
|---|---|---|---|
| example.com | *.example.com | Recon | Found 50 subdomains, 3 live hosts. |

## Completed Targets
(Move targets here when finished or submitted).

## Scope (authoritative)

| Target (root domain) | In scope? | Boundaries / notes | Authorized by | Date |
|---|---|---|---|---|
| test.example.com | in | local validation sandbox only; no production traffic; synthetic corpus | master | 2026-10-01 |
| dell.com | in | master-commanded `/TapToHunt dell.com`; passive-first recon + fingerprint; no OOB (no Collaborator domain); no FUZZ.dell.com without approval; auth flows only via owned accounts (none yet) | master | 2026-10-01 |
| pentest-ground.com | in | master-commanded `/TapToHunt https://pentest-ground.com:81/`; exact-host scope = pentest-ground.com:81 only; no OOB (no Collaborator domain provided); no FUZZ.pentest-ground.com without approval; no destructive/DoS; training-style target presumed | master | 2026-10-01 |
| 0a4300db0374e76280090891009900cc.web-security-academy.net | in | user-provided PortSwigger Web Security Academy lab (blind SQLi out-of-band data exfiltration); exact-host scope only; no FUZZ; OOB only via user-provided Collaborator (none yet) | user | 2026-12-02 |
| 0aa300f404297626808508bc009400cc.web-security-academy.net | in | user-provided PortSwigger Web Security Academy lab (blind SQL injection with out-of-band data exfiltration); exact-host scope only; no FUZZ; OOB via Burp Collaborator (Burp MCP) | user | 2026-12-02 |
| 0a1b00350409e42a81908e1200b10021.web-security-academy.net | in | user-provided PortSwigger Web Security Academy lab (username enumeration via subtly different responses); exact-host scope only; login brute-force with provided lab wordlists only; no OOB | user | 2026-12-02 |
| tesla.com | in | Tesla Bugcrowd program (*.tesla.com in scope per program). Exact-host focus: tesla.com + www.tesla.com. No brute force/DoS. Respect exclusions: engage/feedback/ir/mkto.teslamotors.com, shop.eu.teslamotors.com, service.tesla*.com/docs/*, third-party/auth-acquired domains. | user + Tesla Bugcrowd program | 2026-12-03 |
| 0a0a00cf04ed69c0803d945f00ea00cc.web-security-academy.net | in | user-provided PortSwigger lab (PHAR deserialization custom gadget chain); exact-host only; creds wiener:peter; no OOB; no FUZZ | user (dashboard) | 2026-12-04 |

## Sessions

| timestamp | session | target | action | result | evidence |
|---|---|---|---|---|---|
| 2026-12-03T04:10Z | recon | tesla.com | boot + passive recon + fingerprint | scope verified (Bugcrowd *.tesla.com); CT 539 hosts; wayback 3000 URLs; Akamai edge; all active requests 403 (IP block); circuit break; subdomains passive-only pending approval | testing/tesla.com/www/notes/recon-fingerprint.md |
| 2026-12-03T04:50Z | update | — | intelligence pipeline (fetch→process→index→learn) | fetch=no feeds configured (0); process=4 written (2 legacy); index=4; learn=4 ingested, 6 findings in DB, 6 classes; audit OK; restored missing scope rows from backup | writeups/index.md, memory/report-lessons.md, agent-briefing.md, logs/sessions/20261203T044326Z.json |
| 2026-12-03T05:05Z | amend | — | AGENTS.md §11 / command / briefing / README / fetch | human directive: every `/TapToUpdate` run MUST cover all required sources in `writeups/sources.json` and run the same process; added source registry, source-aware idempotent fetch (`raw/<source>/<topic>_<hash8>.md`), per-source coverage reporting, recursive process + triple dedup, index Vuln Type/Target/Source columns; suite 93 passed | writeups/sources.json, scripts/update_steps.py, scripts/test_update_pipeline.py, .opencode/commands/TapToUpdate.md |
| 2026-12-03T05:06Z | update | — | pipeline rerun (source coverage) | fetch mode=sources, sources_covered=10, all unconfigured (no feeds set), 0 fetched; process 0; index 4; learn 0 (idempotent); audit OK; preflight OK | writeups/sources.json, logs/sessions/20261203T044326Z-update.md |
| 2026-12-03T05:20Z | update | — | real source ingestion | discovered + persisted 9 verified feeds in writeups/sources.json; fetched 93 entries (cloudflare15, yeswehack15, hackerone15, cobalt10, projectzero10, vickieli10, medium9, nahamsec8, github1); bugboard unconfigured (site 522); process 93; index 97; idempotent rerun skipped all; RCE/SSRF/SQLi/XSS/IDOR tags inferred | writeups/raw/<source>/, writeups/index.md, writeups/sources.json |
| 2026-12-03T16:41Z | amend | — | human directive: rename `prioritization.md` -> `PRIORITIZATION.md` | updated 60 live files (AGENTS.md, skills, .agents copies, runtime, references, commands, preflight); `testing/` evidence left untouched; runtime contract suite 20 passed | PRIORITIZATION.md |
| 2026-12-04T15:45Z | hunt | 0a0a00cf04ed69c0803d945f00ea00cc.web-security-academy.net | solve PHAR deserialization lab; diagnose stalled dashboard job 6e641a91dcc9 | lab solved: logged in wiener:peter; recovered Blog.php~/CustomTemplate.php~ gadget source; uploaded official PHAR-JPG polyglot (CustomTemplate->Blog->desc SSTI) via /my-account/avatar; triggered `/cgi-bin/avatar.php?avatar=phar://wiener`; status = Solved. Real stall cause: `AI_APICallError: Free usage limit reached` on deepseek-v4.1-flash-free (not login.md); process idled, last visible line was login.md | login.md, memory/CONTEXT_LEDGER.md |
| 2026-12-04T16:05Z | fix | dashboard | make GUI jobs reliable (no silent stall) | server.py: pin explicit `--model` per job (default `opencode/mimo-v2.6-flash-free`, verified working; `DASH_MODEL` override), add model dropdown to GUI, add watchdog that marks failed + SIGTERM on fatal quota/balance/stream error or 300s no-output (`DASH_STALL_TIMEOUT`); py_compile + command-construction and watchdog smoke tests passed; dashboard restarted on :8777. Paid DeepSeek key = Insufficient Balance; old default free model exhausted | dashboard/server.py, dashboard/static/index.html, dashboard/static/app.js, dashboard/static/style.css |
