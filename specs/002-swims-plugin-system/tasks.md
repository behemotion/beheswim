# Tasks: Swims Plugin System & Global Configuration

**Input**: Design documents from `/specs/002-swims-plugin-system/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

**Tests**: Included per constitution Principle IV (Test-First Development is MANDATORY)

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

Based on plan.md structure:
- **swim/**: Client package
- **swim_server/**: Agent package
- **tests/**: Test directory at repository root

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and directory structure

- [x] T001 Create swim_server/plugins/ directory structure with __init__.py
- [x] T002 [P] Create swim_server/api/ directory structure with __init__.py
- [x] T003 [P] Create swim_server/plugins/builtin/ directory structure with __init__.py
- [x] T004 [P] Create tests/unit/test_plugins.py skeleton
- [x] T005 [P] Create tests/contract/test_api_contract.py skeleton

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure that MUST be complete before ANY user story can be implemented

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

### Data Models (Server-side)

- [x] T006 [P] Implement HealthStatus enum and HealthCheckResult dataclass in swim_server/plugins/base.py
- [x] T007 [P] Implement CommandArgument and CommandResult dataclasses in swim_server/plugins/base.py
- [x] T008 [P] Implement PluginMeta and Plugin dataclasses in swim_server/plugins/base.py
- [x] T009 [P] Implement PluginCommand dataclass in swim_server/plugins/base.py

### Data Models (Client-side)

- [x] T010 [P] Implement SwimsSettings and GlobalSettings dataclasses in swim/core/config.py
- [x] T011 [P] Implement CachedCommand and HostCache dataclasses in swim/core/config.py

### Core Plugin Infrastructure

- [x] T012 Implement PluginRegistry class with discover() method in swim_server/plugins/registry.py
- [x] T013 Implement PluginRegistry.load() method for single plugin loading in swim_server/plugins/registry.py
- [x] T014 Implement PluginRegistry.reload_all() method for hot-reload in swim_server/plugins/registry.py
- [x] T015 Implement plugin validation logic (metadata check, syntax check) in swim_server/plugins/registry.py

### HTTP Server Infrastructure

- [x] T016 Implement ThreadingHTTPServer wrapper in swim_server/api/server.py
- [x] T017 Implement BaseHTTPRequestHandler subclass with JSON routing in swim_server/api/routes.py
- [x] T018 [P] Implement request/response schemas in swim_server/api/schemas.py

### Config Extension

- [x] T019 Extend _parse_config() to load [settings] section in swim/core/config.py
- [x] T020 Extend _serialize_config() to save [settings] section in swim/core/config.py

**Checkpoint**: Foundation ready - user story implementation can now begin

---

## Phase 3: User Story 1 - Plugin Developer Creates Custom Health Check Plugin (Priority: P1) 🎯 MVP

**Goal**: Developers can write plugins with health checks, place them in plugins directory, and swims loads them automatically

**Independent Test**: Create hello_plugin.py with health_check(), load into swims, verify /health includes plugin data

### Tests for User Story 1

- [x] T021 [P] [US1] Test plugin discovery finds .py files in tests/unit/test_plugin_registry.py
- [x] T022 [P] [US1] Test plugin loading extracts PLUGIN_META in tests/unit/test_plugin_registry.py
- [x] T023 [P] [US1] Test plugin validation rejects missing metadata in tests/unit/test_plugin_registry.py
- [x] T024 [P] [US1] Test plugin health_check() execution with timeout in tests/unit/test_plugins.py
- [x] T025 [P] [US1] Test failing plugin isolation in tests/unit/test_plugins.py

### Implementation for User Story 1

- [x] T026 [US1] Implement plugin file discovery (scan for .py files) in swim_server/plugins/registry.py
- [x] T027 [US1] Implement importlib-based plugin loading in swim_server/plugins/registry.py
- [x] T028 [US1] Implement health_check() extraction from loaded module in swim_server/plugins/registry.py
- [x] T029 [US1] Implement ThreadPoolExecutor-based timeout for health checks in swim_server/plugins/registry.py
- [x] T030 [US1] Implement plugin error isolation (try/except per plugin) in swim_server/plugins/registry.py
- [x] T031 [US1] Create example hello_plugin.py in swim_server/plugins/examples/hello_plugin.py
- [x] T032 [US1] Integrate PluginRegistry into daemon startup in swim_server/daemon.py

**Checkpoint**: Plugins can be created, loaded, and health checks execute with isolation

---

## Phase 4: User Story 2 - System Admin Requests Verbose Health Checks (Priority: P1)

**Goal**: /health endpoint returns detailed diagnostics when verbose=true query param is set

**Independent Test**: Call /health?verbose=true, verify response includes plugin timing, warnings, and metadata

### Tests for User Story 2

- [x] T033 [P] [US2] Test /health endpoint returns basic response in tests/unit/test_swims_api.py
- [x] T034 [P] [US2] Test /health?verbose=true includes plugin details in tests/unit/test_swims_api.py
- [x] T035 [P] [US2] Test verbose response includes timing per plugin in tests/unit/test_swims_api.py
- [x] T036 [P] [US2] Contract test for HealthResponse schema in tests/contract/test_api_contract.py

### Implementation for User Story 2

- [x] T037 [US2] Implement GET /health route in swim_server/api/routes.py
- [x] T038 [US2] Implement verbose parameter parsing in health endpoint in swim_server/api/routes.py
- [x] T039 [US2] Collect plugin health results with timing in swim_server/api/routes.py
- [x] T040 [US2] Include system metrics (CPU, memory, load) from metrics.py in health response
- [x] T041 [US2] Include warnings in verbose mode only in swim_server/api/routes.py
- [x] T042 [US2] Update swim health command to use HTTP API in swim/commands/health.py
- [x] T043 [US2] Add --verbose/-v flag to swim health command in swim/commands/health.py

**Checkpoint**: Verbose health checks work end-to-end (client → server → plugins → response)

---

## Phase 5: User Story 3 - User Configures Swims Port via Swim Config (Priority: P1)

**Goal**: Users can run `swim config set swims.port 9090` and swims uses that port

**Independent Test**: Run `swim config set swims.port 9090`, start swims, verify listening on 9090

### Tests for User Story 3

- [ ] T044 [P] [US3] Test config set validates port range in tests/unit/test_config_command.py
- [ ] T045 [P] [US3] Test config set persists to TOML file in tests/unit/test_config_command.py
- [ ] T046 [P] [US3] Test swims reads port from config on startup in tests/unit/test_swims_api.py
- [ ] T047 [P] [US3] Test invalid port value rejected with error in tests/unit/test_config_command.py

### Implementation for User Story 3

- [ ] T048 [US3] Create swim config command group in swim/commands/config.py
- [ ] T049 [US3] Implement `swim config set` subcommand in swim/commands/config.py
- [ ] T050 [US3] Implement port validation (1-65535, privileged port warning) in swim/commands/config.py
- [ ] T051 [US3] Update config.py to read/write swims.port setting in swim/core/config.py
- [ ] T052 [US3] Read swims.port on server startup in swim_server/daemon.py
- [ ] T053 [US3] Pass configured port to HTTP server in swim_server/api/server.py
- [ ] T054 [US3] Register config command in swim/__main__.py

**Checkpoint**: Port configuration works end-to-end

---

## Phase 6: User Story 6 - User Executes Plugin Commands Remotely (Priority: P1)

**Goal**: Users can run `swim host plugin:command args` to execute commands on remote server

**Independent Test**: Create plugin with simple command, execute via `swim host plugin:cmd`, verify result

### Tests for User Story 6

- [ ] T055 [P] [US6] Test plugin command registration from COMMANDS dict in tests/unit/test_plugins.py
- [ ] T056 [P] [US6] Test /execute endpoint executes command in tests/unit/test_swims_api.py
- [ ] T057 [P] [US6] Test /commands endpoint lists all commands in tests/unit/test_swims_api.py
- [ ] T058 [P] [US6] Test command argument validation in tests/unit/test_plugins.py
- [ ] T059 [P] [US6] Test command timeout handling in tests/unit/test_plugins.py
- [ ] T060 [P] [US6] Contract test for ExecuteRequest/CommandResult in tests/contract/test_api_contract.py

### Implementation for User Story 6 - Server Side

- [ ] T061 [US6] Implement command extraction from plugin COMMANDS dict in swim_server/plugins/registry.py
- [ ] T062 [US6] Implement GET /commands endpoint in swim_server/api/routes.py
- [ ] T063 [US6] Implement GET /plugins endpoint in swim_server/api/routes.py
- [ ] T064 [US6] Implement POST /execute endpoint in swim_server/api/routes.py
- [ ] T065 [US6] Implement command argument validation in swim_server/api/routes.py
- [ ] T066 [US6] Implement command timeout (30s default) in swim_server/plugins/registry.py
- [ ] T067 [US6] Implement POST /reload endpoint for hot-reload in swim_server/api/routes.py
- [ ] T067a [P] [US6] Test SIGHUP triggers plugin reload in tests/integration/test_plugin_execution.py
- [ ] T067b [US6] Test hot-reload does not drop active health requests in tests/integration/test_plugin_execution.py
- [ ] T068 [US6] Add SIGHUP handler that calls PluginRegistry.reload_all() in swim_server/daemon.py

### Implementation for User Story 6 - Client Side

- [ ] T069 [US6] Create HTTP client for swims API in swim/core/swims_client.py
- [ ] T070 [US6] Implement swim update command with -a/--all flag and single host support in swim/commands/update.py
- [ ] T070a [P] [US6] Test swim update <project> fetches from all project hosts in tests/unit/test_update_command.py
- [ ] T070b [P] [US6] Test swim update <host>@<project> fetches from specific host in tests/unit/test_update_command.py
- [ ] T070c [US6] Implement project resolution in swim update (resolve project name to host list) in swim/commands/update.py
- [ ] T070d [US6] Implement host@project parsing in swim update in swim/commands/update.py
- [ ] T071 [US6] Implement command caching to config.toml in swim/commands/update.py
- [ ] T072 [US6] Implement swim <host> <plugin>:<cmd> execution in swim/commands/execute.py
- [ ] T073 [US6] Parse plugin:command syntax and route to execute in swim/__main__.py
- [ ] T074 [US6] Register update command in swim/__main__.py
- [ ] T075 [US6] Add example plugin with command in swim_server/plugins/examples/hello_plugin.py

**Checkpoint**: Remote command execution works end-to-end

---

## Phase 7: User Story 4 - User Manages Global Swim Settings (Priority: P2)

**Goal**: Users can list, get, set, and reset all swim config settings

**Independent Test**: Run `swim config list`, verify all settings displayed with current and default values

### Tests for User Story 4

- [ ] T076 [P] [US4] Test config list shows all settings in tests/unit/test_config_command.py
- [ ] T077 [P] [US4] Test config get returns single value in tests/unit/test_config_command.py
- [ ] T078 [P] [US4] Test config reset restores default in tests/unit/test_config_command.py
- [ ] T079 [P] [US4] Test config validates all setting types in tests/unit/test_config_command.py

### Implementation for User Story 4

- [ ] T080 [US4] Implement `swim config list` subcommand in swim/commands/config.py
- [ ] T081 [US4] Implement `swim config get` subcommand in swim/commands/config.py
- [ ] T082 [US4] Implement `swim config reset` subcommand in swim/commands/config.py
- [ ] T083 [US4] Define all configurable settings with defaults in swim/core/config.py
- [ ] T084 [US4] Implement setting type validation (int, float, string, path) in swim/commands/config.py
- [ ] T085 [US4] Format config list output using Rich tables in swim/commands/config.py

**Checkpoint**: Full config management works

---

## Phase 8: User Story 5 - Plugin Developer Uses Built-in Plugin Types (Priority: P2)

**Goal**: Developers can extend HTTPHealthCheck, TCPHealthCheck, ProcessHealthCheck for common checks

**Independent Test**: Create plugin extending HTTPHealthCheck, verify it works with only URL specified

### Tests for User Story 5

- [ ] T086 [P] [US5] Test HTTPHealthCheck base class in tests/unit/test_plugins.py
- [ ] T087 [P] [US5] Test TCPHealthCheck base class in tests/unit/test_plugins.py
- [ ] T088 [P] [US5] Test ProcessHealthCheck base class in tests/unit/test_plugins.py

### Implementation for User Story 5

- [ ] T089 [P] [US5] Implement HTTPHealthCheck base class in swim_server/plugins/builtin/http_check.py
- [ ] T090 [P] [US5] Implement TCPHealthCheck base class in swim_server/plugins/builtin/tcp_check.py
- [ ] T091 [P] [US5] Implement ProcessHealthCheck base class in swim_server/plugins/builtin/process_check.py
- [ ] T092 [US5] Export built-in types from swim_server/plugins/builtin/__init__.py
- [ ] T093 [US5] Add example plugins using built-in types in swim_server/plugins/examples/

**Checkpoint**: Built-in plugin types ready for developers

---

## Phase 9: Polish & Cross-Cutting Concerns

**Purpose**: Improvements that affect multiple user stories

- [ ] T094 [P] Add plugin development documentation to quickstart.md
- [ ] T095 [P] Validate all API endpoints against OpenAPI schema in tests/contract/test_api_contract.py
- [ ] T096 Code cleanup: ensure all files pass ruff check
- [ ] T097 [P] Add tab completion support for plugin:command in swim/__main__.py
- [ ] T098 [P] Add tab completion support for config keys in swim/commands/config.py
- [ ] T099 Performance validation: verify client startup <500ms
- [ ] T100 Run quickstart.md validation: create plugin, load, execute command

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies - can start immediately
- **Foundational (Phase 2)**: Depends on Setup completion - BLOCKS all user stories
- **User Stories (Phase 3-8)**: All depend on Foundational phase completion
  - P1 stories (US1, US2, US3, US6) can proceed in parallel
  - P2 stories (US4, US5) can proceed after their P1 dependencies
- **Polish (Phase 9)**: Depends on all desired user stories being complete

### User Story Dependencies

```
Foundational (Phase 2) ──┬──► US1 (Phase 3) ──► US5 (Phase 8) depends on plugin base
                         │
                         ├──► US2 (Phase 4) ──► requires US1 for plugins to display
                         │
                         ├──► US3 (Phase 5) ──► US4 (Phase 7) extends config
                         │
                         └──► US6 (Phase 6) ──► requires US1 for command plugins
```

- **US1 (P1)**: Can start after Foundational - core plugin system
- **US2 (P1)**: Can start after Foundational - needs US1 for meaningful output
- **US3 (P1)**: Can start after Foundational - independent config feature
- **US6 (P1)**: Can start after Foundational - needs US1 for command plugins
- **US4 (P2)**: Extends US3 - full config management
- **US5 (P2)**: Extends US1 - built-in plugin types

### Within Each User Story

- Tests MUST be written and FAIL before implementation
- Models/dataclasses before services
- Services before endpoints
- Server-side before client-side (for API-dependent features)
- Story complete before moving to next priority

### Parallel Opportunities

- All Setup tasks marked [P] can run in parallel
- All Foundational tasks marked [P] can run in parallel
- Once Foundational phase completes:
  - US1, US2, US3, US6 can start in parallel (if team capacity allows)
- Tests within a story marked [P] can run in parallel
- Models within a story marked [P] can run in parallel

---

## Parallel Example: User Story 1

```bash
# Launch all tests for User Story 1 together:
Task: "T021 [P] [US1] Test plugin discovery finds .py files"
Task: "T022 [P] [US1] Test plugin loading extracts PLUGIN_META"
Task: "T023 [P] [US1] Test plugin validation rejects missing metadata"
Task: "T024 [P] [US1] Test plugin health_check() execution with timeout"
Task: "T025 [P] [US1] Test failing plugin isolation"

# Then implement sequentially (dependencies within story)
```

## Parallel Example: Foundational Phase

```bash
# Launch all data models together:
Task: "T006 [P] Implement HealthStatus enum and HealthCheckResult"
Task: "T007 [P] Implement CommandArgument and CommandResult"
Task: "T008 [P] Implement PluginMeta and Plugin"
Task: "T009 [P] Implement PluginCommand"
Task: "T010 [P] Implement SwimsSettings and GlobalSettings"
Task: "T011 [P] Implement CachedCommand and HostCache"
```

---

## Implementation Strategy

### MVP First (User Story 1 + US3 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (CRITICAL - blocks all stories)
3. Complete Phase 3: User Story 1 (plugin loading)
4. Complete Phase 5: User Story 3 (port config)
5. **STOP and VALIDATE**: Test plugin loading and port config
6. Deploy/demo if ready - swims can load plugins and listen on configured port

### Incremental Delivery

1. Complete Setup + Foundational → Foundation ready
2. Add US1 (plugins) → Test independently → Plugins work
3. Add US2 (verbose) → Test independently → Verbose health works
4. Add US3 (port) → Test independently → Port config works
5. Add US6 (commands) → Test independently → Remote commands work
6. Add US4 (full config) → Test independently → Full config management
7. Add US5 (built-ins) → Test independently → Developer convenience

### Parallel Team Strategy

With multiple developers after Foundational is complete:

- Developer A: US1 (core plugin system) → US5 (built-in types)
- Developer B: US3 (port config) → US4 (full config)
- Developer C: US2 (verbose health) → US6 (remote commands)

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to specific user story for traceability
- Each user story should be independently completable and testable
- Verify tests fail before implementing (TDD per constitution)
- Commit after each task or logical group
- Stop at any checkpoint to validate story independently
- All file paths are relative to repository root
