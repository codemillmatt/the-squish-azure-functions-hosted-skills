#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

missing=0
check_tool() {
  if ! command -v "$1" >/dev/null || ! "$1" --version >/dev/null; then
    printf 'Install %s: %s\n' "$2" "$3" >&2
    missing=1
  fi
}

echo "Checking local tools..."
check_tool az "Azure CLI" https://learn.microsoft.com/cli/azure/install-azure-cli
check_tool uv "uv" https://docs.astral.sh/uv/getting-started/installation/
check_tool node "Node.js" https://nodejs.org/en/download
check_tool npm "npm (included with Node.js)" https://nodejs.org/en/download
if ! version=$(func --version 2>/dev/null) || [[ $version != 4.* ]]; then
  echo "Install Azure Functions Core Tools v4: https://learn.microsoft.com/azure/azure-functions/functions-run-local" >&2
  missing=1
fi

if ! command -v dotnet >/dev/null || ! dotnet --list-sdks | grep -q '^10\.'; then
  echo "Weather works without .NET. For The Squish, install the .NET 10 SDK: https://dotnet.microsoft.com/download/dotnet/10.0" >&2
fi
if (( missing )); then
  echo "Install the missing tools above, then run ./setup.sh again." >&2
  exit 1
fi

if ! az account show --output none 2>/dev/null; then
  echo "Sign in to Azure and select the subscription for your Foundry project."
  az login --output none
fi
subscription=$(az account show --query name -o tsv)

cd squish
echo "Preparing Python 3.13 in squish/.venv..."
if [[ ! -e .venv && ! -L .venv ]]; then
  uv venv --quiet --python 3.13 .venv
fi
if [[ ! -f .venv/pyvenv.cfg ]] || ! .venv/bin/python -c 'import sys; sys.exit(sys.version_info[:2] != (3, 13))'; then
  echo "The existing squish/.venv isn't a working Python 3.13 environment. Move it aside and rerun ./setup.sh." >&2
  exit 1
fi
echo "Installing the Function App's Python packages..."
uv pip install --quiet --python .venv/bin/python -r requirements.txt

if [[ -f local.settings.json ]]; then
  echo "Kept your existing squish/local.settings.json."
elif [[ -e local.settings.json || -L local.settings.json ]]; then
  echo "Expected a file at squish/local.settings.json. Check that path and rerun setup." >&2
  exit 1
else
  cp -n local.settings.sample.json local.settings.json
  echo "Created squish/local.settings.json."
fi

printf 'Azure subscription: %s\n' "$subscription"
echo 'To switch subscriptions, run: az account set --subscription "<name or ID>"'
echo "Next: open squish/local.settings.json and set FOUNDRY_PROJECT_ENDPOINT and FOUNDRY_MODEL under Values."
