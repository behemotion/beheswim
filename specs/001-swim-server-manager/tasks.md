# Tasks: Swim Server Management Ecosystem

**Input**: Design documents from `/specs/001-swim-server-manager/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

**Tests**: Included per Constitution IV (Test-First Development is MANDATORY).

**Organization**: Tasks are grouped by user story to enable independent implementation and testing.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2)
- Includes exact file paths based on plan.md structure

## Path Conventions

Based on plan.md, this project uses:
- **Client package**: `swim/` (ui.py, core/, commands/)
- **Agent package**: `swim_server/`
- **Tests**: `tests/` (unit/, integration/, contract/)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization, dependencies, and base structure

- [X] T001 Create project directory structure per plan.md (swim/, swim_server/, tests/)
- [X] T002 Initialize Python project with pyproject.toml for both packages
- [X] T003 [P] Configure dependencies: click>=8.3.1, rich>=14.2.0, keyring>=25.7.0, paramiko>=4.0.0 in pyproject.toml (tomllib is stdlib)
- [X] T004 [P] Configure dev dependencies: pytest>=9.0.1, pytest-cov>=7.0.0, pytest-mock>=3.15.1, ruff>=0.14.3 in pyproject.toml
- [X] T005 [P] Create swim/__init__.py with version metadata
- [X] T006 [P] Create swim_server/__init__.py with version metadata
- [X] T007 [P] Configure ruff for linting in pyproject.toml
- [X] T008 Create tests/conftest.py with shared fixtures (tmp_path, mock_keyring, mock_ssh)
- [X] T009 Create swim/__main__.py with Click CLI entry point
- [X] T010 Create swim_server/__main__.py with Click CLI entry point for swims

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core modules that ALL user stories depend on - MUST complete before any user story

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

### UI Module (Constitution I - Modular Architecture)

- [X] T011 [P] Write tests for UI theme and helpers in tests/unit/test_ui.py
- [X] T012 [P] Implement swim/ui.py with Rich theme (prompts, headers, success, error, warning)

### Config Module (Core Infrastructure)

- [X] T013 [P] Write tests for config loading/saving in tests/unit/test_config.py
- [X] T014 Implement swim/core/__init__.py
- [X] T015 Implement swim/core/config.py with TOML read/write, atomic saves, schema validation

### Keyring Module (Security-First - Constitution II)

- [X] T016 [P] Write tests for keyring operations in tests/unit/test_keyring.py
- [X] T017 Implement swim/core/keyring.py with get/set/delete credentials, composite key format

### Resolver Module (Target Resolution)

- [X] T018 [P] Write tests for target parsing in tests/unit/test_resolver.py
- [X] T019 Implement swim/core/resolver.py with parse_target(), find_server(), resolve_ambiguity()

### CLI Base Structure

- [X] T020 Create swim/commands/__init__.py with command group registration

**Checkpoint**: Foundation ready - user story implementation can now begin

---

## Phase 3: User Story 1 - Connect to a Server (Priority: P1) 🎯 MVP

**Goal**: Enable `swim <target>` to open an interactive SSH session to a managed server

**Independent Test**: Add a server manually to config, run `swim <alias>`, verify SSH session opens

### Tests for User Story 1

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T021 [P] [US1] Write unit tests for SSH connection in tests/unit/test_ssh.py
- [X] T022 [P] [US1] Write integration tests for connect flow in tests/integration/test_ssh_connection.py

### Implementation for User Story 1

- [X] T023 [P] [US1] Implement swim/core/ssh.py with SSHClient wrapper, connect(), interactive_session()
- [X] T024 [US1] Implement swim/commands/connect.py with `swim <target>` command
- [X] T025 [US1] Add target resolution integration (default project first, then global search)
- [X] T026 [US1] Add ambiguity handling with numbered list selection (FR-017)
- [X] T027 [US1] Add user override support (`swim user@server`) per FR-019
- [X] T028 [US1] Add project specification support (`swim server@project`) per FR-018
- [X] T029 [US1] Add inline re-authentication when stored credentials fail (FR-052, FR-053)
- [X] T030 [US1] Add keyring fallback: SSH key-only, then prompt-each-time (FR-042)

**Checkpoint**: `swim <target>` connects to servers - User Story 1 complete and independently testable

---

## Phase 4: User Story 2 - Add a New Server (Priority: P1) 🎯 MVP

**Goal**: Enable `swim add <alias>` wizard to onboard new servers with validation

**Independent Test**: Run `swim add myserver`, complete wizard, verify server appears in config and credentials in keyring

### Tests for User Story 2

- [X] T031 [P] [US2] Write unit tests for validation helpers (ping, TCP) in tests/unit/test_validation.py
- [X] T032 [P] [US2] Write integration tests for add wizard in tests/integration/test_add_wizard.py

### Implementation for User Story 2

- [X] T033 [P] [US2] Implement swim/core/validation.py with ping_host(), check_port()
- [X] T034 [US2] Implement swim/commands/add.py with `swim add` wizard command
- [X] T035 [US2] Add wizard prompts: address, port, username, passwords with Rich styling
- [X] T036 [US2] Add ICMP ping validation (warn on fail, allow continue) per FR-022
- [X] T037 [US2] Add TCP port validation (error on fail, block continue) per FR-023
- [X] T038 [US2] Add secure password input with keyring storage per FR-024
- [X] T039 [US2] Add SSH login test after credential collection per FR-025
- [X] T040 [US2] Add project creation mode (`swim add -p <project>`)
- [X] T041 [US2] Add server-to-project mode (`swim add -p <project> <alias>`)
- [X] T042 [US2] Add user credential mode (`swim add user@server`) for existing servers
- [X] T043 [US2] Add duplicate alias handling with update/rename/cancel prompt per FR-051
- [X] T044 [US2] Register `swim init` as alias for `swim add` per FR-021

**Checkpoint**: `swim add` wizard works - User Story 2 complete and independently testable

---

## Phase 5: User Story 3 - List Infrastructure (Priority: P2)

**Goal**: Enable `swim list` commands to display projects and servers

**Independent Test**: Add servers via wizard, run `swim list`, verify tree view displays correctly

### Tests for User Story 3

- [X] T045 [P] [US3] Write unit tests for list formatting in tests/unit/test_list.py
- [X] T046 [P] [US3] Write integration tests for list output in tests/integration/test_list.py

### Implementation for User Story 3

- [X] T047 [US3] Implement swim/commands/list.py with `swim list` command
- [X] T048 [US3] Add tree view output for all projects and servers (Rich Tree)
- [X] T049 [US3] Add projects-only mode (`swim list -p`) with table output
- [X] T050 [US3] Add project filter mode (`swim list <project>`) with table output
- [X] T051 [US3] Add empty state handling with helpful messages

**Checkpoint**: `swim list` displays infrastructure - User Story 3 complete

---

## Phase 6: User Story 4 - Perform Health Checks (Priority: P2)

**Goal**: Enable `swim <target> --health` to show server availability and agent metrics

**Independent Test**: Run `swim server --health`, verify Tier 1 results (ping, port) display

### Tests for User Story 4

- [X] T052 [P] [US4] Write unit tests for health check logic in tests/unit/test_health.py
- [X] T053 [P] [US4] Write contract tests for agent protocol in tests/contract/test_agent_protocol.py
- [X] T054 [P] [US4] Write integration tests for health command in tests/integration/test_health_check.py

### Implementation for User Story 4

- [X] T055 [P] [US4] Implement swim/core/health.py with Tier1Check (ping, port)
- [X] T056 [US4] Add parallel execution for Tier 1 checks (ThreadPoolExecutor)
- [X] T057 [US4] Add `--health` flag to connect command in swim/commands/connect.py
- [X] T058 [US4] Add Tier 2 check via SSH (`swims status --json` parsing)
- [X] T059 [US4] Add `--ssh` flag to force SSH tunnel for health checks per FR-029
- [X] T060 [US4] Add health status display with Rich formatting (Tier 1 + Tier 2)
- [X] T061 [US4] Add timeout handling (Tier 1: 10s, Tier 2: 30s) per SC-006

**Checkpoint**: `swim <target> --health` shows status - User Story 4 complete

---

## Phase 7: User Story 5 - Manage Sudo Passwords (Priority: P3)

**Goal**: Enable `swim -s <target>` to update sudo passwords

**Independent Test**: Run `swim -s server`, enter new password, verify keyring updated

### Tests for User Story 5

- [X] T062 [P] [US5] Write unit tests for sudo command in tests/unit/test_sudo.py

### Implementation for User Story 5

- [X] T063 [US5] Implement swim/commands/sudo.py with `swim -s` command
- [X] T064 [US5] Add target resolution and secure password prompt
- [X] T065 [US5] Add keyring storage with `:sudo` suffix per data-model.md

**Checkpoint**: `swim -s` updates sudo passwords - User Story 5 complete

---

## Phase 8: User Story 6 - Server Agent Operations (Priority: P3)

**Goal**: Enable `swims start/status/stop` commands on server hosts

**Independent Test**: Run `swims start`, verify daemon starts; run `swims status`, verify metrics display

### Tests for User Story 6

- [X] T066 [P] [US6] Write unit tests for metrics collection in tests/unit/test_metrics.py
- [X] T067 [P] [US6] Write unit tests for daemon management in tests/unit/test_daemon.py

### Implementation for User Story 6

- [X] T068 [P] [US6] Implement swim_server/metrics.py with CPU, memory, load, services collection
- [X] T069 [US6] Implement swim_server/daemon.py with start/stop/status logic
- [X] T070 [US6] Implement swim_server/cli.py with swims start/stop/status commands
- [X] T071 [US6] Add `--json` output for swims status per contracts/agent-api.yaml
- [X] T072 [US6] Add `--port` flag for HTTP API configuration
- [X] T073 [US6] Add `--foreground` flag for non-daemon mode
- [ ] T074 [P] [US6] Implement swim_server/api.py with optional HTTP/JSON API on port 8018
- [ ] T074a [P] [US6] Create swim_server installation script (install.sh) for manual deployment per FR-004
- [ ] T074b [P] [US6] Document swim_server installation in docs/agent-installation.md (pip install, systemd service, verify swims command)

**Checkpoint**: `swims` agent commands work - User Story 6 complete

---

## Phase 9: User Story 7 - Remove Servers and Projects (Priority: P3)

**Goal**: Enable `swim remove` to delete servers and projects with confirmation

**Independent Test**: Add a server, run `swim remove <alias>`, confirm, verify removal from config and keyring

### Tests for User Story 7

- [X] T075 [P] [US7] Write unit tests for remove command in tests/unit/test_remove.py
- [X] T076 [P] [US7] Write integration tests for cascade delete in tests/integration/test_remove.py

### Implementation for User Story 7

- [X] T077 [US7] Implement swim/commands/remove.py with `swim remove` command
- [X] T078 [US7] Add server removal with confirmation prompt per FR-043
- [X] T079 [US7] Add project removal with contained servers warning per FR-044
- [X] T080 [US7] Add `--force` flag to skip confirmation per FR-045
- [X] T081 [US7] Add cascade delete for credentials in keyring per FR-046

**Checkpoint**: `swim remove` cleans up infrastructure - User Story 7 complete

---

## Phase 10: Polish & Cross-Cutting Concerns

**Purpose**: Shell completion, documentation, performance validation

### Shell Completion (FR-003)

- [ ] T082 [P] Add shell completion for commands and flags (static) in swim/commands/__init__.py
- [ ] T083 Add dynamic completion for server aliases and project names
- [ ] T084 Add `--install-completion` command for bash/zsh/fish

### Performance Validation

- [X] T085 [P] Add startup time benchmark test (target: <500ms) in tests/unit/test_performance.py
- [X] T086 [P] Add completion latency test (target: <200ms) in tests/unit/test_performance.py

### Documentation

- [X] T087 [P] Update README.md with installation and usage instructions
- [X] T088 [P] Add --help text for all commands with examples

### Final Validation

- [X] T089 Run full test suite and verify all pass
- [X] T090 Run quickstart.md validation steps
- [X] T091 Verify Constitution compliance (modular, secure, fast)

---

## Dependencies & Execution Order

### Phase Dependencies

```
Phase 1 (Setup)
    ↓
Phase 2 (Foundational) ← BLOCKS all user stories
    ↓
┌───────────────────────────────────────────────────┐
│  User Stories can proceed in parallel or in order  │
│                                                   │
│  Phase 3: US1 - Connect (P1) 🎯 MVP               │
│  Phase 4: US2 - Add (P1) 🎯 MVP                   │
│  Phase 5: US3 - List (P2)                         │
│  Phase 6: US4 - Health (P2)                       │
│  Phase 7: US5 - Sudo (P3)                         │
│  Phase 8: US6 - Agent (P3)                        │
│  Phase 9: US7 - Remove (P3)                       │
└───────────────────────────────────────────────────┘
    ↓
Phase 10 (Polish)
```

### User Story Dependencies

- **US1 (Connect)**: Requires Foundational - no other story dependencies
- **US2 (Add)**: Requires Foundational - no other story dependencies (but logically pairs with US1 for MVP)
- **US3 (List)**: Requires Foundational - uses config module
- **US4 (Health)**: Requires Foundational + benefits from US6 (Agent) for Tier 2
- **US5 (Sudo)**: Requires Foundational - uses keyring module
- **US6 (Agent)**: Requires Foundational - independent server-side package
- **US7 (Remove)**: Requires Foundational - uses config + keyring modules

### Within Each User Story

1. Tests MUST be written and FAIL before implementation
2. Core modules before command implementations
3. Basic functionality before edge cases
4. Commit after each task or logical group

### Parallel Opportunities

**Setup Phase (T001-T010)**:
- T003, T004, T005, T006, T007 can run in parallel

**Foundational Phase (T011-T020)**:
- T011, T013, T016, T018 (tests) can run in parallel
- T012 can run parallel with other tests

**Per User Story**:
- All test tasks marked [P] can run in parallel
- Implementation tasks follow dependencies

---

## Parallel Example: Foundational Phase

```bash
# Launch all foundational tests together:
Task: "Write tests for UI theme in tests/unit/test_ui.py"
Task: "Write tests for config loading in tests/unit/test_config.py"
Task: "Write tests for keyring operations in tests/unit/test_keyring.py"
Task: "Write tests for target parsing in tests/unit/test_resolver.py"
```

## Parallel Example: User Story 1

```bash
# Launch all US1 tests together:
Task: "Write unit tests for SSH connection in tests/unit/test_ssh.py"
Task: "Write integration tests for connect flow in tests/integration/test_ssh_connection.py"
```

---

## Implementation Strategy

### MVP First (User Stories 1 + 2)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (CRITICAL - blocks all stories)
3. Complete Phase 3: US1 - Connect to a Server
4. Complete Phase 4: US2 - Add a New Server
5. **STOP and VALIDATE**: Test full add → connect workflow
6. Deploy/demo if ready - users can add and connect to servers!

### Incremental Delivery

1. **MVP**: Setup + Foundational + US1 + US2 → Add and connect to servers
2. **+Visibility**: US3 (List) → See infrastructure
3. **+Monitoring**: US4 (Health) + US6 (Agent) → Health checks with optional agent
4. **+Management**: US5 (Sudo) + US7 (Remove) → Full credential and cleanup management
5. **+Polish**: Phase 10 → Shell completion, docs, performance validation

### Parallel Team Strategy

With multiple developers:

1. Team completes Setup + Foundational together
2. Once Foundational is done:
   - Developer A: US1 (Connect) + US2 (Add) - Core MVP
   - Developer B: US3 (List) + US4 (Health) - Visibility
   - Developer C: US6 (Agent) - Server-side package
3. Final phase: US5, US7, Polish

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to specific user story for traceability
- Each user story should be independently completable and testable
- TDD is MANDATORY per Constitution IV - verify tests fail before implementing
- Commit after each task or logical group
- Stop at any checkpoint to validate story independently
- All UI output must go through swim/ui.py per Constitution I
