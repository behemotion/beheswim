# Manual Test Suite: Swims Plugin System

**Feature Branch**: `002-swims-plugin-system`
**Last Updated**: 2025-11-30

## Prerequisites

Before running manual tests:

```bash
# Install globally with server extras
uv tool install --force "/Users/alexandr/Repository/PROJECTS/swim[server]"

# Verify installation
swim --version   # Should output: swim 0.1.0
swims --version  # Should output: swims 0.1.0
```

---

## 1. Swim Config Commands

### 1.1 Config List
```bash
swim config list
```
**Expected**: Table showing all settings with current values, defaults, and descriptions.

| Check | Result |
|-------|--------|
| [ ] Shows `swims.port` with default `8018` |  |
| [ ] Shows `swims.plugin_timeout` with default `5.0` |  |
| [ ] Shows `swims.command_timeout` with default `30.0` |  |
| [ ] Shows `swims.plugin_dir` with default `~/.config/swim/plugins` |  |

### 1.2 Config Get
```bash
swim config get swims.port
```
**Expected**: Displays current port value (e.g., `8018`).

| Check | Result |
|-------|--------|
| [ ] Valid key returns value |  |
| [ ] Invalid key shows error and exits with code 1 |  |

Test invalid key:
```bash
swim config get invalid.key
echo $?  # Should be 1
```

### 1.3 Config Set
```bash
swim config set swims.port 9090
swim config get swims.port
```
**Expected**: Port is updated to `9090`.

| Check | Result |
|-------|--------|
| [ ] Valid value is saved |  |
| [ ] Config file is updated (`~/.config/swim/config.toml`) |  |
| [ ] Success message displayed |  |

Test validation:
```bash
swim config set swims.port 99999    # Should fail (out of range)
swim config set swims.port abc      # Should fail (not a number)
swim config set swims.port 443      # Should warn about privileged port
```

| Check | Result |
|-------|--------|
| [ ] Port > 65535 shows error |  |
| [ ] Non-numeric port shows error |  |
| [ ] Port < 1024 shows warning |  |

### 1.4 Config Reset
```bash
swim config set swims.port 9999     # Set to non-default
swim config reset swims.port        # Reset
swim config get swims.port          # Should be 8018
```
**Expected**: Port is reset to default `8018`.

| Check | Result |
|-------|--------|
| [ ] Setting returns to default |  |
| [ ] Success message shows new default value |  |

### 1.5 Server-Specific Config
```bash
# First add a server (if not exists)
swim add testserver --address 192.168.1.100

# Get/set server swims_port
swim config get servers.testserver.swims_port
swim config set servers.testserver.swims_port 9000
swim config get servers.testserver.swims_port
```

| Check | Result |
|-------|--------|
| [ ] Server property can be read |  |
| [ ] Server property can be set |  |
| [ ] Shows "(default: X)" when not explicitly set |  |

---

## 2. Swims Server Startup

### 2.1 Default Port Startup
```bash
swims start
swims status
```
**Expected**: Server starts on default port 8018.

| Check | Result |
|-------|--------|
| [ ] Status shows "Agent is running" |  |
| [ ] Shows PID |  |
| [ ] Shows CPU/Memory/Load metrics |  |

### 2.2 Custom Port Startup
```bash
swim config set swims.port 9090
swims stop
swims start
curl http://localhost:9090/health
```
**Expected**: Server starts on configured port 9090.

| Check | Result |
|-------|--------|
| [ ] Server listens on configured port |  |
| [ ] Health endpoint responds on new port |  |

### 2.3 Foreground Mode
```bash
swims start --foreground &
sleep 2
curl http://localhost:8018/health
swims stop
```
**Expected**: Server runs in foreground with visible output.

| Check | Result |
|-------|--------|
| [ ] Output visible in terminal |  |
| [ ] Ctrl+C stops server |  |

---

## 3. HTTP API Endpoints

### 3.1 Health Check (Simple)
```bash
curl -s http://localhost:8018/health | jq
```
**Expected**: JSON with status, message, timestamp.

| Check | Result |
|-------|--------|
| [ ] Returns `status: healthy` |  |
| [ ] Has `message` field |  |
| [ ] Has `timestamp` in ISO format |  |

### 3.2 Health Check (Verbose)
```bash
curl -s "http://localhost:8018/health?verbose=true" | jq
```
**Expected**: Full health data with system metrics and plugin details.

| Check | Result |
|-------|--------|
| [ ] Has `system` object with hostname, uptime, cpu, memory, load |  |
| [ ] Has `plugins` array with version, duration_ms |  |
| [ ] Plugin entries have `metrics` and `warnings` |  |

### 3.3 List Plugins
```bash
curl -s http://localhost:8018/plugins | jq
```
**Expected**: Array of loaded plugins.

| Check | Result |
|-------|--------|
| [ ] Returns `plugins` array |  |
| [ ] Each plugin has name, version, description |  |
| [ ] Shows `has_health_check` boolean |  |
| [ ] Shows `command_count` integer |  |

### 3.4 Get Plugin Details
```bash
curl -s http://localhost:8018/plugins/<plugin_name> | jq
```
**Expected**: Full plugin details.

| Check | Result |
|-------|--------|
| [ ] Returns plugin meta |  |
| [ ] Lists commands with arguments |  |
| [ ] Shows `loaded_at` timestamp |  |

Test not found:
```bash
curl -s http://localhost:8018/plugins/nonexistent | jq
```
| Check | Result |
|-------|--------|
| [ ] Returns 404 status |  |
| [ ] Error message indicates plugin not found |  |

### 3.5 List Plugin Commands
```bash
curl -s http://localhost:8018/plugins/<plugin_name>/commands | jq
```
**Expected**: Array of commands for that plugin.

| Check | Result |
|-------|--------|
| [ ] Returns `plugin` name |  |
| [ ] Returns `commands` array |  |
| [ ] Each command has name, description, arguments |  |

### 3.6 List All Commands
```bash
curl -s http://localhost:8018/commands | jq
```
**Expected**: All commands from all plugins.

| Check | Result |
|-------|--------|
| [ ] Returns `commands` array |  |
| [ ] Each entry has `plugin`, `command`, `description` |  |

### 3.7 Execute Command
```bash
curl -s -X POST http://localhost:8018/execute \
  -H "Content-Type: application/json" \
  -d '{"plugin": "<plugin>", "command": "<command>", "args": {}}' | jq
```
**Expected**: Command result.

| Check | Result |
|-------|--------|
| [ ] Returns `success` boolean |  |
| [ ] Returns `message` |  |
| [ ] Returns `duration_ms` |  |

Test error cases:
```bash
# Missing plugin
curl -s -X POST http://localhost:8018/execute \
  -H "Content-Type: application/json" \
  -d '{"command": "test"}' | jq

# Invalid plugin
curl -s -X POST http://localhost:8018/execute \
  -H "Content-Type: application/json" \
  -d '{"plugin": "fake", "command": "test"}' | jq
```

| Check | Result |
|-------|--------|
| [ ] Missing plugin returns 400 |  |
| [ ] Invalid plugin returns 404 |  |
| [ ] Missing required args returns 400 |  |

### 3.8 Reload Plugins
```bash
curl -s -X POST http://localhost:8018/reload | jq
```
**Expected**: Reload status.

| Check | Result |
|-------|--------|
| [ ] Returns `success` boolean |  |
| [ ] Returns `loaded_count` |  |
| [ ] Returns `failed_count` |  |

---

## 4. Plugin System

### 4.1 Plugin Discovery

Create test plugin:
```bash
mkdir -p ~/.config/swim/plugins

cat > ~/.config/swim/plugins/test_plugin.py << 'EOF'
"""Test plugin for manual testing."""

PLUGIN_META = {
    "name": "test",
    "version": "1.0.0",
    "description": "Test plugin for manual verification",
    "author": "Test",
}

def health_check():
    return {
        "status": "healthy",
        "message": "Test plugin operational",
        "metrics": {"test_value": 42},
    }

COMMANDS = {
    "echo": {
        "description": "Echo back the input",
        "arguments": [
            {"name": "message", "type": "string", "required": True, "description": "Message to echo"},
        ],
        "execute": lambda message: {"success": True, "message": f"Echo: {message}"},
    },
    "ping": {
        "description": "Simple ping",
        "arguments": [],
        "execute": lambda: {"success": True, "message": "pong"},
    },
}
EOF
```

Reload and verify:
```bash
curl -s -X POST http://localhost:8018/reload | jq
curl -s http://localhost:8018/plugins | jq
```

| Check | Result |
|-------|--------|
| [ ] Plugin appears in list |  |
| [ ] Health check includes plugin status |  |
| [ ] Commands are registered |  |

### 4.2 Plugin Health Check
```bash
curl -s "http://localhost:8018/health?verbose=true" | jq '.plugins[] | select(.name=="test")'
```

| Check | Result |
|-------|--------|
| [ ] Shows test plugin health |  |
| [ ] Shows `metrics.test_value: 42` |  |
| [ ] Status is "healthy" |  |

### 4.3 Plugin Commands
```bash
# List commands
curl -s http://localhost:8018/plugins/test/commands | jq

# Execute echo command
curl -s -X POST http://localhost:8018/execute \
  -H "Content-Type: application/json" \
  -d '{"plugin": "test", "command": "echo", "args": {"message": "Hello World"}}' | jq

# Execute ping command
curl -s -X POST http://localhost:8018/execute \
  -H "Content-Type: application/json" \
  -d '{"plugin": "test", "command": "ping"}' | jq
```

| Check | Result |
|-------|--------|
| [ ] Lists echo and ping commands |  |
| [ ] Echo returns "Echo: Hello World" |  |
| [ ] Ping returns "pong" |  |

### 4.4 Hot Reload

Modify the plugin while server is running:
```bash
# Add new command to test_plugin.py
cat >> ~/.config/swim/plugins/test_plugin.py << 'EOF'
COMMANDS["status"] = {
    "description": "Get status",
    "arguments": [],
    "execute": lambda: {"success": True, "message": "OK", "data": {"uptime": 100}},
}
EOF

# Trigger reload
curl -s -X POST http://localhost:8018/reload | jq

# Verify new command
curl -s http://localhost:8018/plugins/test/commands | jq
```

| Check | Result |
|-------|--------|
| [ ] Reload succeeds |  |
| [ ] New command appears |  |

---

## 5. Swim Update Command

### 5.1 Update Single Host
```bash
# Ensure swims is running and a server is configured
swim update localhost
```
**Expected**: Fetches and caches commands from the server.

| Check | Result |
|-------|--------|
| [ ] Shows plugin/command discovery |  |
| [ ] Shows command count |  |
| [ ] Success message |  |

### 5.2 Update All Hosts
```bash
swim update --all
```
**Expected**: Updates all configured servers.

| Check | Result |
|-------|--------|
| [ ] Iterates through all servers |  |
| [ ] Shows success/failure per host |  |
| [ ] Summary shows total commands cached |  |

### 5.3 Update Project
```bash
swim update <project_name>
```
**Expected**: Updates all servers in the project.

| Check | Result |
|-------|--------|
| [ ] Only updates servers in specified project |  |

### 5.4 Update Host@Project
```bash
swim update host@project
```
**Expected**: Updates specific server in project.

| Check | Result |
|-------|--------|
| [ ] Only updates specified server |  |

### 5.5 Error Handling
```bash
swim update nonexistent
```

| Check | Result |
|-------|--------|
| [ ] Shows error for unknown target |  |
| [ ] Exits with code 1 |  |

---

## 6. Remote Command Execution

### 6.1 Execute Plugin Command
```bash
# Using swim client to execute command (requires swims running)
swim <hostname> test:ping
swim <hostname> test:echo "Hello from CLI"
```

| Check | Result |
|-------|--------|
| [ ] Command executes |  |
| [ ] Result displayed |  |

### 6.2 Command Not Found
```bash
swim <hostname> fake:command
```

| Check | Result |
|-------|--------|
| [ ] Error message |  |
| [ ] Shows available commands |  |
| [ ] Exit code 3 |  |

### 6.3 Invalid Arguments
```bash
swim <hostname> test:echo  # Missing required argument
```

| Check | Result |
|-------|--------|
| [ ] Error about missing argument |  |
| [ ] Shows usage information |  |

---

## 7. Edge Cases

### 7.1 Invalid Plugin File
```bash
cat > ~/.config/swim/plugins/bad_plugin.py << 'EOF'
# Missing PLUGIN_META
def health_check():
    return {"status": "healthy"}
EOF

curl -s -X POST http://localhost:8018/reload | jq
```

| Check | Result |
|-------|--------|
| [ ] Bad plugin is skipped |  |
| [ ] Error reported in reload response |  |
| [ ] Other plugins still work |  |

### 7.2 Plugin Syntax Error
```bash
cat > ~/.config/swim/plugins/syntax_error.py << 'EOF'
PLUGIN_META = {
    "name": "broken"
    # Missing comma, syntax error
    "version": "1.0.0"
}
EOF

curl -s -X POST http://localhost:8018/reload | jq
```

| Check | Result |
|-------|--------|
| [ ] Syntax error reported |  |
| [ ] Server continues running |  |

### 7.3 Plugin Timeout
Create a slow plugin:
```bash
cat > ~/.config/swim/plugins/slow_plugin.py << 'EOF'
import time

PLUGIN_META = {
    "name": "slow",
    "version": "1.0.0",
    "description": "Slow plugin for timeout testing",
}

def health_check():
    time.sleep(10)  # Longer than default 5s timeout
    return {"status": "healthy"}
EOF

curl -s -X POST http://localhost:8018/reload | jq
curl -s "http://localhost:8018/health?verbose=true" | jq '.plugins[] | select(.name=="slow")'
```

| Check | Result |
|-------|--------|
| [ ] Plugin times out |  |
| [ ] Status shows "timeout" |  |
| [ ] Other plugins unaffected |  |

### 7.4 Duplicate Plugin Names
```bash
cat > ~/.config/swim/plugins/duplicate1.py << 'EOF'
PLUGIN_META = {"name": "dup", "version": "1.0.0", "description": "First"}
EOF

cat > ~/.config/swim/plugins/duplicate2.py << 'EOF'
PLUGIN_META = {"name": "dup", "version": "2.0.0", "description": "Second"}
EOF

curl -s -X POST http://localhost:8018/reload | jq
```

| Check | Result |
|-------|--------|
| [ ] Second plugin rejected |  |
| [ ] Error message mentions duplicate |  |

---

## 8. Cleanup

After testing:
```bash
# Stop swims
swims stop

# Reset config
swim config reset swims.port

# Remove test plugins
rm -f ~/.config/swim/plugins/test_plugin.py
rm -f ~/.config/swim/plugins/bad_plugin.py
rm -f ~/.config/swim/plugins/syntax_error.py
rm -f ~/.config/swim/plugins/slow_plugin.py
rm -f ~/.config/swim/plugins/duplicate1.py
rm -f ~/.config/swim/plugins/duplicate2.py
```

---

## Test Results Summary

| Section | Passed | Failed | Notes |
|---------|--------|--------|-------|
| 1. Config Commands | /4 | | |
| 2. Swims Server | /3 | | |
| 3. HTTP API | /8 | | |
| 4. Plugin System | /4 | | |
| 5. Update Command | /5 | | |
| 6. Remote Execution | /3 | | |
| 7. Edge Cases | /4 | | |

**Tested by**: _______________
**Date**: _______________
**Version**: _______________
