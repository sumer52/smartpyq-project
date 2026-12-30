# Upstream provenance

The workflow, reference patterns and zero-dependency scanner are vendored
unchanged from [ashukumar-tech/premium-site-audit-skill](https://github.com/ashukumar-tech/premium-site-audit-skill)
at commit `93ec0ceca1fc30eab60ebc43c2bc35e75ac28c9a`, under its included MIT license.
They are development tools only and never shipped to website visitors.

Run from repository root:

```sh
python .agents/skills/premium-site-audit/scripts/audit.py smartpyq-frontend/src
```

Follow SKILL.md and use actual browser tests before scoring; the scanner is
a heuristic, not a quality certificate.
