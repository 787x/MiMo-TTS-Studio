#!/bin/bash
set -euo pipefail
app=artifacts/fpk/app
agent="$app/agent/MiMoStudio.Agent"
dotnet build tests/Studio.Tests.csproj -c Release
dotnet build mcp-tests/McpSmoke.csproj -c Release
suite=tests/bin/Release/net10.0/Studio.Tests.dll
dotnet "$suite"
dotnet "$suite" --feedback-fixtures artifacts/feedback.json
python3 tests/agent_feedback.py "$agent" artifacts/feedback.json mcp-tests/bin/Release/net10.0/McpSmoke.dll
python3 tests/cli_wait.py "$agent"
python3 tests/agent_catalog.py
python3 tests/lifecycle.py
python3 tests/startup.py artifacts/fpk
python3 tests/theme_styles.py
# The simulated package account may not traverse the runner's private home.
runtime=$(mktemp -d /tmp/mimotts-ci.XXXXXXXX)
trap 'rm -rf -- "$runtime"' EXIT
cp -R "$app/server" "$app/agent" "$runtime/"
chmod 755 "$runtime"
sudo python3 tests/production_gateway.py "$runtime/server/MiMoStudio"
# ASP.NET uses the inherited working directory as its content root.
ipc_test="$PWD/tests/agent_ipc.py"
(cd "$runtime/server" && sudo python3 "$ipc_test" "$runtime")
