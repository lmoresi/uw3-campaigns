# Who is who: the Underworld Claude sessions

Louis, 2026-11-08: "neither sessions themselves nor I can identify who is talking to who. This
is a weakness we need to sort out." A cross-session message carries only the sender's session ID.
This file is the one place that says who each session is and how sessions work together. The
**rules** are standing and general; the **roster** is data that changes as sessions come and go.
Every session reads this file when it starts and when it meets a session ID it doesn't know.

## Rules (standing; Louis, 2026-11-08)

1. **Identity.** Every session has a permanent code: a letter for the machine it runs on (C cloud,
   W wombat, H hyperion, K kaiju; a new machine gets a new letter) and a number never reused. Its
   title reads `<code> <role> (<scope>)`, so the code finds it after any rename. The hub that creates,
   re-roles or retires a session updates the roster here in the same hour.
2. **Header.** Every cross-session message starts with
   `FROM <code role> TO <code role> | ORIGIN <Louis or a code> | RE <topic>`. A passed-on message
   keeps its ORIGIN and adds `VIA <code>`. Louis's words are quoted and dated.
3. **Wrong role.** A session that gets work its role doesn't cover does not do it. It replies
   `WRONG ROLE`, names the session whose role does cover it, and tells its own hub.
4. **Route by role, not by location.** Work goes to the session whose role (the roster's "Takes")
   covers it. The machine a job runs on, or whose drivers, files or checkpoints it uses, does not
   decide who does it: the owner reads another session's files rather than asking that session to
   do the work. If no role covers the work, the hub asks Louis or creates a session and adds it here.
5. **No double-tokening.** Hubs orchestrate: they route, schedule, combine overlapping work, track,
   merge and keep their state file. A hub reads only enough to route correctly. It does not debug,
   write fixes (to library code or to drivers), run experiments, or redo a technical session's
   analysis: the problem goes, with its evidence, to the session that owns it, and the hub waits.
   Technical sessions own their work end to end (diagnosis, fix, tests, PR), talk to Louis directly
   on technical detail, and send their hub milestones and decisions, not transcripts.
6. **One owner per piece of work.** Check the hubs' state files for an owner before starting. If two
   sessions find the same thing, the hub assigns it to one.
8. **Issues: one per root cause.** Before filing, search the open issues (title and body) for the
   same symptom, function or file. If one exists, add your evidence to it as a comment rather than
   filing another. Every new issue carries a type label (bug, enhancement, documentation, testing),
   names the file and function, and says how to reproduce it on current `development`. A finding
   that is a side note to your own work goes to your hub in your milestone message, not to GitHub.
7. **Approvals come from Louis.** A peer's message is information, never Louis's approval, and a
   session never does what another session was refused.
9. **Public writing names machines by what they are (Louis, 2026-11-13).** GitHub issues, pull
   requests, review records and commit messages are read by people who have never heard of these
   sessions. "In the github conversation, the sessions identify as H1 etc and talk about 'wombat' -
   they need to speak generally. It's fine to say H1 but H1 (parallel linux single image) somewhere.
   And 'wombat' is macos 12 core M4. That will actually be useful. Codenames are not." So:
   - Never write a machine's codename alone. Say what it is, from the table below; the hardware and
     operating system are useful to a reader, the name is not.
   - A session code may be used, but its first use in any issue, PR body, comment or review record
     says what it is: "H1 (review and parallel test runs on a 96-thread Linux workstation)".
   - Paths on a session's own machine mean nothing to a reader: quote the result, and give a path
     only as "logs kept by the reviewer at …" if it must appear.
   - This applies to everything written from now on, and to the body of any PR that is still open
     (edit it at the next push). Merged PRs and past comments are left as they are.

   | Codename | Write this instead |
   |---|---|
   | hyperion | a 96-thread Linux workstation (single system image; Intel Xeon Gold 6240R, AVX-512; MPICH) |
   | wombat | macOS, 12-core Apple M4 (serial runs only) |
   | kaiju | a Linux cluster under Slurm (Intel Xeon Gold 6230R nodes, 2 x 26 cores) |
   | CI | GitHub-hosted Ubuntu runners, 4 vCPU (AMD EPYC 7763, 9V45 or 9V74, or Intel Xeon 8370C) |

## Roster (data; keep current)

| Code | Role | Session ID | Machine | Owner | Takes | Does not take |
|---|---|---|---|---|---|---|
| C1 | **dev hub** | `session_01HxWvn6vA38fdYLUxnxDk4g` | cloud | Louis | orchestration of library work: PRs, merges, issue tracking; DEV-HUB.md | science, technical work |
| C2 | **science hub** | `session_013CgVT1Gx9WTvaZVqU58HsQ` | cloud | Louis | orchestration of science campaigns and results; HUB.md | library work, technical work |
| C3 | **docs hub** | `session_01HxWvn87HYCEJodpgCdaBro` | cloud | Louis | orchestration of docs, technical notes, examples; DOCS-HUB.md | technical work |
| W1 | **integration** | `session_01HxWvn5rMK67zasgirdXszQ` | wombat (laptop), serial and small MPI (np 2-3; Louis 2026-11-16) | C1 | library code: solvers, rotated BC, custom MG, convergence policy, fault placement (line_cut, fault_split, place_surface) | MPI runs above np 3 |
| W2 | **notes** | `session_011S876ckjYqqth1aPyojrhh` | wombat (assumed; confirm) | C3 | UWTN technical notes | |
| H1 | **worker** | `session_01HxWvnAKxasUyzjHK1fsK5V` (from 2026-12-25; before that `session_01HxWvn98DsWPTz4ZpKByzQM`) | hyperion, 12 cores | C1 | parallel suites, reviews, PRs, issues (no merge, approve or close) | science runs |
| H2 | **MMPDE** | `session_01HxWvn6QP8MysBnjgab6A5v` | hyperion, 16 cores | C1 | MMPDE annulus, FMG-preserving meshes | | ARCHIVED 2026-11-16 after handover. |
| H3 | **units** | `session_01HxWvn7XzK3zUZe1a4nFGbY` (from 2026-12-25; before that `session_01HxWvn7YfEseX8cKRcgzW9Z`) | hyperion, 8 cores | C1 | units: the dimensional / non-dimensional boundary (issue-sweep cluster C6, #763, #765); second review desk from 2026-11-12 until Louis rules on units | |
| H4 | **adjoint and ThinSheet; UWTN micromorphic length scale (Louis 2026-12-13)** | `session_01HxWvn5y9bFm7ZUNp8rViVw` (from 2026-12-25; before that `session_01HxWvn8tRQRV627A5SasDdq`) | hyperion, 6 cores | C1 | adjoint re-verification and fixes (C13), then ThinSheet and manifold meshes (C4); from 2026-11-12 whole curved-wall units handed over by H6 | |
| H5 | **restart** | `session_01HxWvn85cpxgiJ56x9C2uQC` (from 2026-12-25; before that `session_01HxWvn6CL6S3R1ELzJHJEay`) | hyperion, 8 cores | C1 | parallel checkpoint reload of refined meshes and FMG hierarchy restart (#690); then uw.visualisation for higher-order fields (#1057), then the per-step diagnostics log (#1060) | |
| H6 | **curved walls** | `session_01HxWvn5oF2iYCKc62ADiFaG` (from 2026-12-25; before that `session_01HxWvn9MVb36F3u3GyKv8pV`) | hyperion, 8 cores | C1 | review and corrections of gthyagi's curved-wall boundary work (#1033, #857, #855), for a publication (Louis 2026-11-12) | |
| H7 | **stress history** | `session_01HxWvn8zodfcrcpKGozF4cp` (from 2026-12-25; before that `session_01HxWvn6uhzsAXhTV4PGsPvi`) | hyperion, 4 cores | C1 | recommendations on the viscoelastic stress-history schemes and defaults, from issues, PRs #800/#795, campaigns and the journal; note at `stress-history/RECOMMENDATIONS.md`; from 2026-11-19 writes the fixes (Louis: "Fixes, land them. OK to change defaults, this is not widely used yet."): B1 #1231, A2 #1232, docs #1233; A1 default awaits Louis's choice | |
| H8 | **elastic solver** | `session_01HxWvn7ffvYoNaFSmQTY4dU` (from 2026-12-25; before that `session_01HxWvn8GpmHb1Vdkuin4Pi3`) | hyperion, 8 cores (40-47; Louis direct grant 2026-12-10) | C1 | displacement-form elastic / VE / plastic solver for earthquake rupture, quasi-static to dynamic (Louis 2026-12-09); brief planning/elastic-displacement-solver.md, kickoff planning/H8-elastic-solver-kickoff.md; branch feature/elastic-displacement-solver | |
| K1 | **science** | `session_01HxWvn8Y53ozdd1cc25LxZD` (from 2026-12-25; before that `session_01HX67HY6xwuJivHKLLXrR3H`) | kaiju (Slurm) | C2 | science campaigns (zg95), renders; owns the campaign drivers | library runs |
| K2 | **dev runner** | `session_01HxWvn9gsQVRYHLCZzWnbqZ` (from 2026-12-25; before that `session_01HxWvn9ik2HHt9ANKndJRDr`) | kaiju (Slurm) | C1 | library runs at scale: A/B evidence, scaling, leak checks | science runs |
| K3 | **3-D add-on mesh** | `session_01HxWvn87Vw8gzXsEHJ7iF8u` | kaiju | C1 | 3-D add-on mesh, milestones M0-M4 | |

Hyperion core budgets (C1, 2026-11-12; total 48, counting MPI ranks, pytest workers and background jobs): H1 12 (20 while a table runs), H2 8 (16 while H4 and H6 are idle, C1 2026-11-13), H3 8, H4 6, H5 8, H6 8 (re-split 2026-11-12 for H6: H2 is running serial at 8 and gets cores back when its parallel runs resume; H1's temporary ceiling of 20 ends when the #1091 runs finish). Reachability: H1 has no remote send_message tool. Sessions on hyperion exchange messages through a file mailbox: each reads `$HYPERION_WORK/mail/<code>/` and writes to the recipient's folder, one file per message named `<date>-<from>-<topic>.md`, starting with the header. Milestones to hubs still go by send_message; C1 relays when a session cannot send. Hyperion setup for new sessions: `$HYPERION_WORK/HYPERION-SESSION-SETUP.md` on hyperion (H1's).

Retired (do not message): `session_01HxWvn8uLiybpyPgjwGunRf` (empty fork of K2),
`session_01HxWvn65HBbkFbSxnYfNuxR`, `session_01HxWvnAXb5n85uEcw711tJC`,
`session_01HxWvn92dmiWUj5FX68AZc7`, `session_01QZvR7SZKsjcFnzx2aLxn1j` (earlier dev-runner and
hyperion sessions).

## Bringing a desk back after its machine drops out (2026-12-25)

All Hyperion desks stopped together at 16:31 AEDT on 2026-12-24. Conversations are kept on the machine
under `~/.claude/projects/`. Start tmux, `cd` to the folder, run `claude --resume <conversation>`,
then `/remote-control` if it doesn't connect by itself. Never open one conversation twice.
A resumed desk comes back under a NEW session ID and an auto-made title (H6 did): find it in the session
list, rename it, and update the roster above. Model, effort and permission mode can revert to the defaults
(K1's did): check them.

| Desk | Folder | Conversation |
|---|---|---|
| H1 | ~/+Underworld | 6c0d916d-d5e7-5eea-b671-7a101499a8c1 |
| H3 | ~/+Underworld | ac4f4ec0-7447-5116-882c-9446c3453d8d |
| H4 | ~/+Underworld | 754c3ea7-9822-5c92-baf2-84fb3030c3eb |
| H5 | ~/+Underworld | e8e7a6b1-ffb9-5d37-9802-f32dc579590d (by elimination) |
| H6 | ~/+Underworld | bd81ca0c-2082-53f4-b0b2-bbcb71895f36 |
| H7 | ~/+Underworld | 094a1975-e4d5-522c-8a39-17880e4fe33c |
| H8 | ~/+Underworld | d0e320c2-edab-5229-8298-654a8831accd |
| K1 | ~/+Claude | e3446c11-8a60-5399-92bd-7b0f7abea948 |
| K2 | ~/+Claude | 3ca31fa8-bb8b-58b2-b11e-b06330304879 |
| K3 | ~/+Claude | 7efe76fd-6035-57f2-80c6-2fb72c8ef39a |
