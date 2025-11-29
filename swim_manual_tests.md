# Swim Manual Test Cases

Manual test cases for the `swim` SSH connection manager and `swims` server agent.

## Test Environment

- **Remote Server**: `192.168.10.56`
- **Username**: `aleksandr`
- **Password**: `716253`
- **Sudo Password**: `716253`

## Prerequisites

Before running tests, ensure:

```bash
# Verify swim is installed
swim --version   # Expected: swim 0.1.0
swims --version  # Expected: swims 0.1.0

# Clear any existing configuration (fresh start)
rm -rf ~/.config/swim/
```

---

## 1. Version and Help Commands

### TEST-1.1: Show swim version
```bash
swim --version
```
**Expected**: `swim 0.1.0`

### TEST-1.2: Show swim help
```bash
swim --help
```
**Expected**: Help text with all commands and options listed

### TEST-1.3: Show swims version
```bash
swims --version
```
**Expected**: `swims 0.1.0`

### TEST-1.4: Show swims help
```bash
swims --help
```
**Expected**: Help text showing start/stop/status commands

---

## 2. Add Server Command (`swim add`)

### TEST-2.1: Add server to default project
```bash
swim add testbox
```
**Input prompts**:
- Address: `192.168.10.56`
- Port: (press Enter for default 22)
- Username: `aleksandr`
- Password: `716253`

**Expected**: Server added successfully, credentials stored in keyring

### TEST-2.2: Add server to custom project
```bash
swim add webserver -p production
```
**Input prompts**:
- Address: `192.168.10.56`
- Port: `22`
- Username: `aleksandr`
- Password: `716253`

**Expected**: Server added to "production" project

### TEST-2.3: Add duplicate server (should warn)
```bash
swim add testbox
```
**Expected**: Warning about existing server or prompt to update

### TEST-2.4: Add user credential to existing server
```bash
swim add root@testbox
```
**Input prompts**:
- Password: (enter root password if different)

**Expected**: New user credential added for existing server

### TEST-2.5: Add with invalid address
```bash
swim add badserver
```
**Input prompts**:
- Address: `not-a-valid-address-12345`

**Expected**: Validation error, server not added

---

## 3. List Command (`swim list`)

### TEST-3.1: List all servers (tree view)
```bash
swim list
```
**Expected**: Tree view showing all projects and servers

### TEST-3.2: List all servers (table view)
```bash
swim list --table
```
**Expected**: Table format with columns for project, alias, address, port, user

### TEST-3.3: List only projects
```bash
swim list -p
```
**Expected**: Only project names listed

### TEST-3.4: List servers in specific project
```bash
swim list production
```
**Expected**: Only servers in "production" project shown

### TEST-3.5: List non-existent project
```bash
swim list nonexistent
```
**Expected**: Error message or empty result

---

## 4. Health Check Command (`swim health`)

### TEST-4.1: Health check all servers
```bash
swim health
```
**Expected**: Summary table showing status of all servers with ping and port status

### TEST-4.2: Health check specific server
```bash
swim health testbox
```
**Expected**: Detailed health check for testbox showing:
- Ping status with latency
- Port 22 status

### TEST-4.3: Health check specific project
```bash
swim health production
```
**Expected**: Health summary for all servers in production project

### TEST-4.4: Health check with SSH (Tier 2)
```bash
swim health testbox --ssh
```
**Expected**: Full health check including:
- Tier 1: Ping and port status
- Tier 2: Agent status (may show "not running" if swims not installed on remote)

### TEST-4.5: Health check unreachable server
First add a fake server:
```bash
swim add fakeserver -p testing
# Address: 10.255.255.1 (non-routable)
# Port: 22
# Username: test
# Password: test
```
Then check health:
```bash
swim health fakeserver
```
**Expected**: UNHEALTHY status with ping/port failures

---

## 5. Connect Command (`swim <target>`)

### TEST-5.1: Connect by alias
```bash
swim testbox
```
**Expected**: SSH connection opens, interactive shell on remote server

### TEST-5.2: Connect with user override
```bash
swim root@testbox
```
**Expected**: Prompts for root password, connects as root (if root access available)

### TEST-5.3: Connect with project specification
```bash
swim webserver@production
```
**Expected**: Connects to webserver in production project

### TEST-5.4: Connect with full specification
```bash
swim aleksandr@testbox@hosts
```
**Expected**: Connects using specified user to server in specified project

### TEST-5.5: Connect to non-existent server
```bash
swim nonexistent
```
**Expected**: Error message "Server not found: nonexistent"

### TEST-5.6: Connect with wrong password (retry flow)
```bash
swim testbox
```
After deleting keyring entry (to force password prompt), enter wrong password.

**Expected**:
1. First attempt fails
2. Prompt to retry (up to 3 times)
3. Option to save correct password on success

---

## 6. Sudo Password Management (`swim -s`)

### TEST-6.1: Update sudo password
```bash
swim -s testbox
```
**Input prompts**:
- Sudo password: `716253`

**Expected**: Sudo password stored in keyring

### TEST-6.2: Update sudo password for non-existent server
```bash
swim -s nonexistent
```
**Expected**: Error message about server not found

---

## 7. Remove Command (`swim remove`)

### TEST-7.1: Remove server with confirmation
```bash
swim remove testbox
```
**Input**: `y` to confirm

**Expected**: Server removed, credentials deleted from keyring

### TEST-7.2: Remove server with force flag
```bash
swim remove webserver -f
```
**Expected**: Server removed without confirmation prompt

### TEST-7.3: Remove entire project
```bash
swim remove testing -p
```
**Input**: `y` to confirm

**Expected**: Project and all its servers removed

### TEST-7.4: Remove project with force
```bash
swim remove production -p -f
```
**Expected**: Project removed without confirmation

### TEST-7.5: Cancel removal
```bash
swim remove testbox
```
**Input**: `n` to cancel

**Expected**: Operation cancelled, server remains

### TEST-7.6: Remove non-existent server
```bash
swim remove nonexistent
```
**Expected**: Error message about server not found

---

## 8. Server Agent Commands (`swims`)

> Note: These tests require SSH access to the remote server to install and run swims.

### TEST-8.1: Start agent in foreground
SSH into remote server first:
```bash
ssh aleksandr@192.168.10.56
# Then on remote:
swims start --foreground
```
**Expected**: Agent starts, shows "Starting swim server agent in foreground"

### TEST-8.2: Check agent status
In another SSH session:
```bash
swims status
```
**Expected**: Shows "Agent is running (PID: xxxx)" with CPU/Memory/Load stats

### TEST-8.3: Check agent status (JSON)
```bash
swims status --json
```
**Expected**: JSON output with fields: status, cpu, memory, load, uptime, hostname

### TEST-8.4: Stop agent
```bash
swims stop
```
**Expected**: "Agent stopped"

### TEST-8.5: Check status when not running
```bash
swims status
```
**Expected**: "Agent is not running" with exit code 1

---

## 9. Ambiguous Server Resolution

### Setup
Add same alias in two projects:
```bash
swim add webbox -p staging
swim add webbox -p production
```

### TEST-9.1: Connect to ambiguous alias
```bash
swim webbox
```
**Expected**:
1. Prompt showing multiple matches
2. Selection menu with numbered options
3. Connects to selected server

---

## 10. Edge Cases

### TEST-10.1: Empty configuration
```bash
rm -rf ~/.config/swim/
swim list
```
**Expected**: Message about no projects configured

### TEST-10.2: Health check with no servers
```bash
rm -rf ~/.config/swim/
swim health
```
**Expected**: Message about no servers configured

### TEST-10.3: Special characters in alias
```bash
swim add "test-server_01"
```
**Expected**: Alias with hyphens and underscores should work

### TEST-10.4: Invalid alias characters
```bash
swim add "test server"
```
**Expected**: Validation error (spaces not allowed in alias)

---

## Test Execution Checklist

| Test ID | Description | Status | Notes |
|---------|-------------|--------|-------|
| TEST-1.1 | swim --version | [ ] | |
| TEST-1.2 | swim --help | [ ] | |
| TEST-1.3 | swims --version | [ ] | |
| TEST-1.4 | swims --help | [ ] | |
| TEST-2.1 | Add server default project | [ ] | |
| TEST-2.2 | Add server custom project | [ ] | |
| TEST-2.3 | Add duplicate server | [ ] | |
| TEST-2.4 | Add user to existing server | [ ] | |
| TEST-2.5 | Add with invalid address | [ ] | |
| TEST-3.1 | List all (tree) | [ ] | |
| TEST-3.2 | List all (table) | [ ] | |
| TEST-3.3 | List projects only | [ ] | |
| TEST-3.4 | List specific project | [ ] | |
| TEST-3.5 | List non-existent project | [ ] | |
| TEST-4.1 | Health all servers | [ ] | |
| TEST-4.2 | Health specific server | [ ] | |
| TEST-4.3 | Health specific project | [ ] | |
| TEST-4.4 | Health with SSH | [ ] | |
| TEST-4.5 | Health unreachable | [ ] | |
| TEST-5.1 | Connect by alias | [ ] | |
| TEST-5.2 | Connect user override | [ ] | |
| TEST-5.3 | Connect with project | [ ] | |
| TEST-5.4 | Connect full spec | [ ] | |
| TEST-5.5 | Connect non-existent | [ ] | |
| TEST-5.6 | Connect retry flow | [ ] | |
| TEST-6.1 | Update sudo password | [ ] | |
| TEST-6.2 | Sudo non-existent | [ ] | |
| TEST-7.1 | Remove with confirm | [ ] | |
| TEST-7.2 | Remove with force | [ ] | |
| TEST-7.3 | Remove project | [ ] | |
| TEST-7.4 | Remove project force | [ ] | |
| TEST-7.5 | Cancel removal | [ ] | |
| TEST-7.6 | Remove non-existent | [ ] | |
| TEST-8.1 | Start agent foreground | [ ] | |
| TEST-8.2 | Check agent status | [ ] | |
| TEST-8.3 | Status JSON output | [ ] | |
| TEST-8.4 | Stop agent | [ ] | |
| TEST-8.5 | Status when stopped | [ ] | |
| TEST-9.1 | Ambiguous resolution | [ ] | |
| TEST-10.1 | Empty configuration | [ ] | |
| TEST-10.2 | Health no servers | [ ] | |
| TEST-10.3 | Special chars in alias | [ ] | |
| TEST-10.4 | Invalid alias chars | [ ] | |

---

## Quick Test Sequence

For a quick smoke test, run these in order:

```bash
# 1. Clean slate
rm -rf ~/.config/swim/

# 2. Add test server
swim add testbox
# Enter: 192.168.10.56, 22, aleksandr, 716253

# 3. List servers
swim list

# 4. Health check
swim health testbox

# 5. Connect (exit with Ctrl+D or 'exit')
swim testbox

# 6. Update sudo password
swim -s testbox
# Enter: 716253

# 7. Cleanup
swim remove testbox -f
```

**All tests passed**: [ ] Yes / [ ] No

---

## Notes

- All credentials are stored in the system keyring (macOS Keychain, Linux Secret Service)
- Config file location: `~/.config/swim/config.toml`
- The `swims` agent requires installation on remote servers for Tier 2 health checks
