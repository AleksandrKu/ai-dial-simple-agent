from typing import Any

import requests

from task.tools.base import BaseTool

class WebSearchTool(BaseTool):

    def __init__(self, api_key: str | None = None, endpoint: str | None = None):
        self.__api_key = api_key
        self.__endpoint = f"{endpoint}/openai/deployments/gemini-2.5-pro/chat/completions"

    # https://dialx.ai/dial_api#operation/sendChatCompletionRequest (-> tools -> function)
    # Sample of tool config:
    # {
    #     "type": "function",
    #     "function": {
    #         "name": "web_search_tool",
    #         "description": "Tool for WEB searching.",
    #         "parameters": {
    #             "type": "object",
    #             "properties": {
    #                 "request": {
    #                     "type": "string",
    #                     "description": "The search query or question to search for on the web"
    #                 }
    #             },
    #             "required": [
    #                 "request"
    #             ]
    #         }
    #     }
    # }

    @property
    def name(self) -> str:
        #Provide tool name as `web_search_tool`
        return "web_search_tool"

    @property
    def description(self) -> str:
        #  Provide description of this tool
        return "Tool for WEB searching."

    @property
    def input_schema(self) -> dict[str, Any]:
        # Provide tool params Schema (it applies `request` string to search by)
        return {
            "type": "object",
            "properties": {
                "request": {
                    "type": "string",
                    "description": "The search query or question to search for on the web"
                }
            },
            "required": ["request"]
        }

    def execute(self, arguments: dict[str, Any]) -> str:
        # 1. Create `headers` dict: "api-key": self.__api_key, "Content-Type": "application/json"
        # 2. Create `request_data` dict with:
        #    - "messages": [{"role": "user", "content": str(arguments["request"])}]
        #    - "tools": [{"type": "static_function", "static_function": {"name": "google_search", "description": "Grounding with Google Search","configuration": {}}}]
        # 3. Make POST call with `requests` lib: `url=self.__endpoint, headers=headers, json=request_dat`
        # 4. Check if response status is 200 and if yes then return message content, otherwise return `f"Error: {response.status_code} {response.text}"`
        headers = {
            "api-key": self.__api_key,
            "Content-Type": "application/json"
        }
        request_data = {
            "messages": [{"role": "user", "content": str(arguments.get("request", ""))}],
            "tools": [
                {
                    "type": "static_function",
                    "static_function": {
                        "name": "google_search",
                        "description": "Grounding with Google Search",
                        "configuration": {}
                    }
                }
            ]
        }
        response = requests.post(url=self.__endpoint, headers=headers, json=request_data)
        if response.status_code == 200:
            data = response.json()
            choices = data.get("choices", [])
            if not choices:
                return "Error: No choices in response"
            message = choices[0].get("message", {})
            return message.get("content", "")
        return f"Error: {response.status_code} {response.text}"
