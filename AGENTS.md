# datacenternoise

Acoustic screening, site and national noise studies, proposal screening and noise evidence.
Shared rules, including privacy and commit rules, are in `../AGENTS.md`. This repository is public.

- Work in the one canonical folder, `../datacenternoise`. No helper clones, extra checkouts or worktrees. Preserve other sessions' changes.
- Navigation, Vercel routes, integration locks and releases belong to `../datacentermodeling`. Other topics belong in their own sibling folder.
- Use the coordinator's workspace for commands that need both noise and twin inputs. Published files go in its dist directory, never in source.
- Keep private research and archives out. Scan staged changes for secrets and personal data before every commit.
- Run the relevant tests, review pull requests and never merge failing checks.
- A model, confidence label or passing test never proves how a site operates or whether it complies. A complaint never changes a model.
- MacBook Air: do not install the digital-twin sibling or run full integration builds.
- Page text: plain labels and short sentences. No slogans, question headings or "X, explained" titles. Check changed text with `../coding-best-practices/tools/slop_writing.py` when it is available.

How-to: `.claude/skills/noise-complaints/SKILL.md` and `docs/`.
