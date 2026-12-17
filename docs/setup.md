# What `./setup.sh` does

The Hosted Skills canvas expects an existing app to have its own Python environment. [The setup script](../setup.sh) prepares that environment for both Weather and The Squish. You don't need to install Python separately or activate the environment to use the canvas.

## 1. Check the tools

The script checks the commands available in your terminal and prints install links for anything missing. It doesn't install system tools for you.

| Tool | Why you need it |
|---|---|
| [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli) (`az`) | Sign in to Foundry and send sample tickets to local storage. |
| [Azure Functions Core Tools v4](https://learn.microsoft.com/azure/azure-functions/functions-run-local) (`func`) | Run the local Function App. |
| [Node.js and npm](https://nodejs.org/en/download) | Let the canvas install and run Azurite, the local storage emulator, if needed. |
| [uv](https://docs.astral.sh/uv/getting-started/installation/) | Get Python 3.13 and install the app's packages. |
| [.NET 10 SDK](https://dotnet.microsoft.com/download/dotnet/10.0) | Run the store's MCP server. If it's missing, setup warns you but continues so you can try Weather. |

If a required tool is missing, setup stops before signing in or changing the app. Install the tools listed and run `./setup.sh` again. The script can't check which plugins you've enabled in Copilot. [Install the canvas separately](../README.md#1-install-the-azure-functions-hosted-skills-canvas).

## 2. Check your Azure sign-in

The script runs `az account show`. If the CLI has no active account, it runs `az login`. It then prints the current subscription name. It doesn't change your default subscription, create Azure resources, or check access to a specific Foundry model.

## 3. Prepare Python

From the `squish` folder, setup runs:

```bash
uv venv --quiet --python 3.13 .venv
uv pip install --quiet --python .venv/bin/python -r requirements.txt
```

The first command runs only if `.venv` doesn't exist. `uv` downloads Python 3.13 if needed. If an existing environment is broken or uses a different Python version, setup stops rather than replacing it.

The second command runs every time. It installs the packages in [requirements.txt](../squish/requirements.txt) into `squish/.venv`, not your system Python.

## 4. Create the local settings file

If `squish/local.settings.json` doesn't exist, setup copies [local.settings.sample.json](../squish/local.settings.sample.json) there. It never overwrites an existing file. Both the settings file and `.venv` are ignored by Git.

That's where setup stops. [Fill in the two Foundry values](../README.md#2-get-the-sample-and-connect-to-foundry), then start the store and the canvas. The app runs locally, but model calls use your Foundry deployment.
