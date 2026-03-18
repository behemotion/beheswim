# Deployment Troubleshooting Guide

This guide covers common issues encountered when deploying and using the Swim CLI and swims agent.

## Table of Contents

- [Wheel Build Issues](#wheel-build-issues)
- [SSH Connection Problems](#ssh-connection-problems)
- [Port Mismatch Errors](#port-mismatch-errors)
- [Daemon Not Starting](#daemon-not-starting)
- [Plugin Loading Errors](#plugin-loading-errors)
- [Keyring Credential Issues](#keyring-credential-issues)
- [SSL/TLS Issues](#ssltls-issues)

---

## Wheel Build Issues

### Error: `No wheel found. Run 'uv build' or use --wheel option`

**Cause:** The `dist/` directory doesn't contain a built wheel file.

**Solution:**
```bash
# Build the wheel
uv build

# Verify the wheel was created
ls -la dist/swim-*.whl

# Deploy with the built wheel
swim deploy myserver
```

### Error: `Build failed: ...`

**Cause:** Build dependencies missing or Python version mismatch.

**Solution:**
```bash
# Ensure Python 3.13+ is available
python --version

# Reinstall dependencies
uv sync --all-extras

# Clean build directory and rebuild
rm -rf dist/ build/ *.egg-info/
uv build
```

---

## SSH Connection Problems

### Error: `Failed to connect to <host>: Connection timed out`

**Cause:** Network connectivity issues or firewall blocking SSH.

**Solution:**
```bash
# Check if host is reachable
ping <host>

# Test SSH port manually
nc -zv <host> 22

# Check firewall rules
sudo lsof -i :22

# Verify SSH service is running on remote
ssh <user>@<host> 'systemctl status sshd'
```

### Error: `Authentication failed: ...`

**Cause:** Incorrect credentials or SSH key issues.

**Solution:**
```bash
# Update credentials in keyring
swim -s <alias>

# Test SSH with verbose output
ssh -v <user>@<host>

# Check SSH key permissions
chmod 600 ~/.ssh/id_rsa

# Verify keyring credentials
python -c "import keyring; print(keyring.get_password('<project>:<alias>:<user>', 'password'))"
```

### Error: `Host key verification failed`

**Cause:** Host key not in known_hosts or changed.

**Solution:**
```bash
# Remove old host key
ssh-keygen -R <host>

# Add new host key
ssh <user>@<host>
```

---

## Port Mismatch Errors

### Error: `Port mismatch on <host>`

**Cause:** Client and server configured for different swims ports.

**Solution:**
```bash
# Check configured port
cat ~/.config/swim/config.toml | grep swims_port

# Check remote server port
ssh <user>@<host> 'swims status'

# Update client config
swim config set servers.<alias>.swims_port <correct_port>
```

### Error: `swims service not running on <host>`

**Cause:** Daemon is not started on the remote server.

**Solution:**
```bash
# Start the daemon remotely
ssh <user>@<host> 'swims start'

# Check status
ssh <user>@<host> 'swims status'

# If using old symlink path
ssh <user>@<host> '~/.local/bin/swims start'

# Verify it's listening
ssh <user>@<host> 'netstat -tlnp | grep 8018'
```

---

## Daemon Not Starting

### Error: `Daemon did not respond within 10s`

**Cause:** Daemon failed to start or crashed during startup.

**Solution:**
```bash
# Check daemon logs
ssh <user>@<host> 'cat /tmp/swims.log'  # If logging enabled

# Check if process exists
ssh <user>@<host> 'ps aux | grep swims'

# Try starting manually
ssh <user>@<host> 'swims start'

# Check for port conflicts
ssh <user>@<host> 'lsof -i :8018'

# Verify Python environment
ssh <user>@<host> '~/.local/swims/.venv/bin/python --version'
```

### Error: `swims: command not found`

**Cause:** Symlink not created or PATH not set.

**Solution:**
```bash
# Create symlink manually
ssh <user>@<host> 'ln -sf ~/.local/bin/swims /usr/local/bin/swims'

# Check if uv is installed
ssh <user>@<host> 'command -v uv'

# Install uv if missing
ssh <user>@<host> 'curl -LsSf https://astral.sh/uv/install.sh | sh'
```

---

## Plugin Loading Errors

### Error: `Plugin load: X loaded, Y errors`

**Cause:** Plugin syntax errors, missing dependencies, or config issues.

**Solution:**
```bash
# Check plugin syntax
ssh <user>@<host> '~/.local/swims/.venv/bin/python -m py_compile ~/.config/swim/plugins/<plugin>.py'

# Check for missing imports
ssh <user>@<host> '~/.local/swims/.venv/bin/python -c "import <plugin>"'

# Reload plugins
ssh <user>@<host> 'kill -HUP $(cat /tmp/swims.pid)'

# Check daemon logs for detailed errors
ssh <user>@<host> 'tail -50 /tmp/swims.log'
```

### Error: `Missing plugin.toml manifest`

**Cause:** Plugin requires manifest but none found.

**Solution:**
```bash
# Create plugin.toml sidecar
cat > ~/.config/swim/plugins/<plugin>.toml << EOF
name = "<plugin>"
version = "1.0.0"
description = "<description>"
EOF

# Or remove requirement by setting strict mode to false in config
```

---

## Keyring Credential Issues

### Error: `No credentials found for <user>@<host>`

**Cause:** Credentials not stored in keyring.

**Solution:**
```bash
# Add credentials interactively
swim -s <alias>

# Add credentials programmatically
python << EOF
import keyring
keyring.set_password("<project>:<alias>:<user>", "password", "your_password")
EOF

# Verify credentials are stored
python -c "import keyring; print(keyring.get_password('<project>:<alias>:<user>', 'password'))"
```

### Error: `Keyring backend not available`

**Cause:** System keyring not properly configured.

**Solution:**
```bash
# Install keyring backend
pip install keyring keyring-autosubstitution

# For Linux with GNOME
sudo apt install gnome-keyring

# For macOS
# Keychain should be available by default

# Test keyring
python -c "import keyring; keyring.get_password('test', 'test')"
```

---

## SSL/TLS Issues

### Error: `SSL: CERTIFICATE_VERIFY_FAILED`

**Cause:** Invalid or self-signed certificate.

**Solution:**
```bash
# Generate new self-signed certificate
swim tls-generate ~/.config/swim/cert.pem ~/.config/swim/key.pem

# Update config
cat >> ~/.config/swim/config.toml << EOF
[settings.swims]
tls_cert = "~/.config/swim/cert.pem"
tls_key = "~/.config/swim/key.pem"
EOF

# Restart daemon
ssh <user>@<host> 'swims stop && swims start'
```

### Error: `Connection refused (SSL)`

**Cause:** TLS not configured on one side.

**Solution:**
```bash
# Check if TLS is enabled
ssh <user>@<host> 'swims status'

# Ensure both client and server use https://
curl -k https://<host>:8018/health
```

---

## Quick Diagnostics Commands

### Full System Check

```bash
# Check swim CLI version
swim --version

# Check swims agent version on remote
ssh <user>@<host> 'swims --version'

# Check config file
cat ~/.config/swim/config.toml

# Check keyring credentials
python -c "import keyring; print('Credentials set:', keyring.get_password('<project>:<alias>:<user>', 'password') is not None)"

# Check daemon status
ssh <user>@<host> 'swims status'

# Check daemon logs
ssh <user>@<host> 'tail -20 /tmp/swims.log 2>/dev/null || echo "No log file"'

# Check port listening
ssh <user>@<host> 'netstat -tlnp 2>/dev/null | grep 8018 || ss -tlnp | grep 8018'
```

---

## Getting Help

If these steps don't resolve your issue:

1. **Enable verbose logging:** `swim -v <command>`
2. **Check system logs:** `tail -50 /tmp/swims.log`
3. **Review the full documentation:** `docs/` directory
4. **Open an issue:** [GitHub Issues](https://github.com/swim-project/swim/issues)

Include the following in your issue report:
- swim version: `swim --version`
- swims version: `swims --version`
- OS and Python version
- Relevant error messages
- Configuration file (redact credentials)
