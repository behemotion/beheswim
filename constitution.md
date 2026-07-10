<!--
Sync Impact Report
==================
Version change: 1.0.0 → 1.1.0
Modified principles: N/A
Added sections:
  - Mission
Removed sections: None
Templates requiring updates:
  - .specify/templates/plan-template.md ✅ (Constitution Check section compatible)
  - .specify/templates/spec-template.md ✅ (Requirements structure compatible)
  - .specify/templates/tasks-template.md ✅ (Phase structure compatible)
Follow-up TODOs: None
-->

# Swim Constitution

## Mission

Swim exists so that automated agents can act on a server without holding SSH
access to it.

Full SSH is convenient but all-or-nothing: anything with the key can run
anything, as any user, forever. That is the wrong shape of access to hand to
an agent. Swim's answer is the **swims agent + plugin system**: the operator
defines a fixed, named set of commands a plugin is allowed to expose
(`inference:status`, `inference:switch`, `embedding:status`, ...), the agent
only ever sees that command surface over HTTP, and anything not exposed as a
plugin command simply isn't reachable — no shell, no arbitrary file access,
no lateral movement.

The `swim` client's SSH features (connect, deploy, health) exist to let a
human operator set this up and maintain it. They are the on-ramp, not the
point. The point is the levers and knobs on the other side: enough for an
agent to do real, useful work — restart a service, switch a model, read
metrics — without ever being handed the keys to the house.

Every feature added to Swim should be judged against this: does it widen the
useful, safe surface an agent can act on, without widening what an agent
could break.

## Core Principles

### I. Modular Architecture

The Swim codebase MUST maintain strict separation of concerns across clearly defined modules:

- **ui.py**: All visual styling, prompts, tables, and headers. No raw `print()` in logic code.
- **core/**: System functions including SSH transport, config management, and keyring security.
- **commands/**: Distinct files for each command group (add.py, connect.py, list.py, etc.).

**Rationale**: Modular boundaries enforce maintainability and enable independent testing of each layer.

### II. Security-First

All credential handling MUST follow these non-negotiable rules:

- No plaintext passwords anywhere in the codebase or config files.
- All secrets MUST use system keyring with composite key format: `Project:ServerAlias:User`.
- SSH key paths MUST be configurable per server.
- Sudo passwords MUST be stored separately in keyring with proper scope.

**Rationale**: Server management tools are high-value targets; security cannot be an afterthought.

### III. CLI-Centric Design

The user interface MUST follow a consistent visual and behavioral contract:

- All output via Rich library with unified theme:
  - Prompts: Bold white
  - Headers: Cyan panels
  - Success: Bold green with ✔
  - Error: Bold red with ✖
  - Warning: Yellow with ⚠
- Static autocompletion for flags/commands.
- Dynamic autocompletion for server aliases and project names.
- Text I/O protocol: stdin/args → stdout, errors → stderr.

**Rationale**: Consistency reduces cognitive load; CLI users expect predictable behavior.

### IV. Test-First Development

TDD is MANDATORY for all feature development:

1. Tests written first and reviewed.
2. Tests MUST fail before implementation.
3. Implement minimal code to pass.
4. Refactor while tests stay green.

Integration tests MUST cover:
- SSH connection workflows
- Keyring operations
- Config persistence
- Client-agent communication (when swim_server present)

**Rationale**: Server management failures have high consequences; untested code is unshipped code.

### V. Split-Package Architecture

The ecosystem MUST maintain strict separation between packages:

- **swim (Client)**: CLI tool for admin machine. Installed via `uv tool install swim`. Manages SSH, secrets, and monitoring.
- **swim_server (Agent)**: Optional server-side daemon. Manual installation. Exposes `swims` command for health metrics.

Packages MUST NOT share runtime dependencies. Communication MUST occur only via:
- SSH transport (REQ-010)
- Tier 2 health protocol when agent present

**Rationale**: Split-package design enables independent updates and minimizes server-side footprint.

### VI. Simplicity & Performance

Development MUST favor simplicity over premature abstraction:

- Client startup MUST complete in <500ms (NFR-001).
- Minimal dependencies for swim client (NFR-003).
- Agent MUST be lightweight and low-resource (NFR-004).
- YAGNI: Only implement what the PRD specifies.
- No feature flags or backwards-compatibility shims when direct changes suffice.

**Rationale**: SSH clients are used frequently; latency and resource usage directly impact user experience.

## Security Standards

All implementations MUST adhere to:

- OWASP Top 10 prevention (especially command injection via SSH).
- No credential logging, even in debug mode.
- Secure input for all password fields (no echo).
- Validation at system boundaries (user input, SSH responses).

## Development Workflow

### Code Review Requirements

Every PR MUST verify:
1. Modular boundaries respected (no cross-layer imports).
2. All secrets use keyring, never plaintext.
3. UI consistency with Rich theme.
4. Tests exist and fail before implementation.
5. Performance budget maintained (<500ms startup).

### Quality Gates

- All tests pass before merge.
- No linting errors.
- Documentation updated for user-facing changes.

## Governance

This constitution supersedes all other development practices for the Swim project.

### Amendment Procedure

1. Propose changes via PR with rationale.
2. Document impact on existing code.
3. Provide migration plan if breaking.
4. Update version according to semantic rules below.

### Versioning Policy

- **MAJOR**: Principle removal or incompatible redefinition.
- **MINOR**: New principle added or materially expanded.
- **PATCH**: Clarifications, wording, non-semantic refinements.

### Compliance Review

- All PRs MUST include constitution compliance check.
- Violations require documented justification.
- Use CLAUDE.md for runtime development guidance.

**Version**: 1.1.0 | **Ratified**: 2025-11-29 | **Last Amended**: 2026-07-08
