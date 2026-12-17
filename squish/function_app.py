import os

from azure_functions_agents import create_function_app, set_client_manager

# Azure Functions Hosted Skills: model provider routing v2
from ai_gateway_client_manager import AIGatewayClientManager, CopilotSessionClientManager, FoundryClientManager

provider = os.environ.get("AZURE_FUNCTIONS_AGENTS_PROVIDER")
if provider == "copilot":
    set_client_manager(CopilotSessionClientManager())
elif provider == "ai_gateway":
    set_client_manager(AIGatewayClientManager())
elif provider == "foundry":
    set_client_manager(FoundryClientManager())

app = create_function_app()
