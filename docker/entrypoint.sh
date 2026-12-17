#!/bin/sh
# Part 9: start script for the API and MCP server containers.
#
# A Fargate container loses its disk when it stops, so the files in outputs/ledger/ would be lost: the MCP
# and agent ledgers, and the coordinators' decisions written by the API (Part 8).
# This script copies every new ledger row to the container's output (stdout), which ECS sends to
# CloudWatch Logs, and then runs the server command given to the container (the Dockerfile's CMD).
# The Python code is unchanged: it still writes the ledger files exactly as on a laptop.
#
# Each copied row starts with its ledger's name, for example:
#   [mcp_ledger] {"call_id": "...", "tool": "get_rules", ...}
set -eu

LEDGER_DIR="${ELIGO_LEDGER_DIR:-/app/outputs/ledger}"
mkdir -p "$LEDGER_DIR"

for name in mcp_ledger agent_ledger decisions; do
    file="$LEDGER_DIR/$name.jsonl"
    touch "$file"
    # -n 0: only rows written from now on; -F: keep following the file even if it is replaced.
    # sed -u: pass each line on at once instead of waiting for a full buffer.
    tail -n 0 -F "$file" | sed -u "s/^/[$name] /" &
done

# Replace this shell with the server, so the server receives ECS's stop signal directly.
exec "$@"
