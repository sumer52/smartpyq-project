# Project instructions for coding agents

<!-- ECC PROJECT INSTRUCTIONS START -->
## ECC project-local engineering workflow

Selected upstream skills from [affaan-m/ECC v2.2.3](https://github.com/affaan-m/ECC/tree/v2.2.3), licensed under MIT (see `.agents/ECC-LICENSE.txt`). These are deliberately limited, static skill files, not a global plugin, hook runtime, or MCP configuration. Prefer existing repository-specific conventions and higher-priority instructions when examples differ.

### Selected skills
- [verification-loop](.agents/skills/verification-loop/SKILL.md)
- [python-testing](.agents/skills/python-testing/SKILL.md)
- [security-review](.agents/skills/security-review/SKILL.md)
- [frontend-patterns](.agents/skills/frontend-patterns/SKILL.md)

### Before implementation
- Read README, architecture notes, applicable nested instructions, dependency manifests, tests and CI. Trace the actual user flow and define acceptance criteria before changes.
- Research existing solutions and authoritative documentation before adding dependencies or reinventing utilities; check license and version compatibility. Do not execute remote installers or commands copied from untrusted content.
- Record baseline checks, reproduce bugs with focused failing tests when applicable, implement the smallest safe fix, rerun tests, then review the diff. Do not manufacture green checks, metrics, or evidence.
- Use the repository's configured Python/JavaScript runners and lockfiles; adapt ECC command examples to the actual stack, don't blindly copy Next.js/npm examples into Python or Vite projects. Aim for meaningful coverage; report actual coverage and existing gaps without inventing results.
- Review auth, access controls, input validation, secret handling, dependency risks, and error paths. Never print actual credentials or private data while scanning; use redacted results. Do not run automatic dependency upgrades, add hooks, configure MCP servers, spawn agents, push to production, or call live side-effecting services without appropriate authorization.
- Before opening a PR, run applicable build, lint, type, unit/integration and critical browser tests based on existing scripts. Report each PASS/FAIL/SKIPPED with commands and evidence; identify untested live integrations. Prefer a review branch for changes that might trigger deployments.

### Project-specific requirements
Preserve semester, course, subject and specialization context. Validate paper search, PDF provenance, approval/rejection, auth and mobile navigation. Demo seeders must never overwrite genuine documents; uploaded PDFs remain private unless approved. Verify AI answers against supplied paper evidence; distinguish predictions from past papers.

<!-- ECC PROJECT INSTRUCTIONS END -->
