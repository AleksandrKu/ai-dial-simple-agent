import json
from typing import Any

import requests

from task.models.message import Message
from task.models.role import Role
from task.tools.base import BaseTool


class DialClient:

    def __init__(
            self,
            endpoint: str,
            deployment_name: str,
            api_key: str,
            tools: list[BaseTool] | None = None
    ):
        #TODO:
        # 1. If not api_key then raise error
        # 2. Add `self.__endpoint` with formatted `endpoint` with model (model=deployment_name):
        #   - f"{endpoint}/openai/deployments/{deployment_name}/chat/completions"
        # 3. Add `self.__api_key`
        # 4. Prepare tools dict where key will be tool name and value will
        # 5. Prepare tools list with tool schemas
        # 6. Optional: print endpoint and tools schemas
        if not api_key:
            raise ValueError("API key is not set")

        self._endpoint = f"{endpoint}/openai/deployments/{deployment_name}/chat/completions"
        self._api_key = api_key

        self._tools_dict: dict[str, BaseTool] = {}
        self._tools: list[dict[str, Any]] = []
        if tools:
            self._tools_dict = {tool.name: tool for tool in tools}
            self._tools = [tool.schema for tool in tools]


    def get_completion(self, messages: list[Message], print_request: bool = True, stream: bool = False) -> Message:

        headers = {
            "api-key": self._api_key,
            "Content-Type": "application/json"
        }
        # 2. create `request_data` dict with:
        #   - "messages": [msg.to_dict() for msg in messages]
        #   - "tools": self._tools
        request_data = {
            "messages": [msg.to_dict() for msg in messages],
            "tools": self._tools
        }
        # 3. Optional: print request (message history)
        # if print_request:
            # print(json.dumps(request_data, indent=2))
            # print('print_request  is True')
        # 4. Make POST request (requests) with:
        #   - url=self._endpoint
        #   - headers=headers
        #   - json=request_data
        if stream:
            print('stream is True')
            message_data, finish_reason = self._get_completion_stream(
                request_data=request_data,
                headers=headers,
            )
            content = message_data.get("content", "")
            tool_calls = message_data.get("tool_calls")
            ai_response = Message(role=Role.AI, content=content, tool_calls=tool_calls)

            if finish_reason == "tool_calls":
                messages.append(ai_response)
                tool_messages = self._process_tool_calls(tool_calls or [])
                messages.extend(tool_messages)
                return self.get_completion(messages, print_request, stream=stream)

            return ai_response

        response = requests.post(url=self._endpoint, headers=headers, json=request_data)
        # 5. If response status code is 200:

        # Otherwise raise exception
        if response.status_code != 200:
            raise Exception(f"HTTP {response.status_code}: {response.text}")
        #   - get response as json
        response_json = response.json()
        #   - get "choices" from response json
        choices = response_json.get("choices", [])
        if not choices:
            raise Exception("No choices in response")
        #   - get first choice
        choice = choices[0]
        #   - Get `message` from `choice` and assign to `message_data` variable
        message_data = choice.get("message", {})
        #   - Get `content` from `message` and assign to `content` variable
        content = message_data.get("content", "")
        #   - Get `tool_calls` from `message` and assign to `tool_calls` variable
        tool_calls = message_data.get("tool_calls")
        #   - Create `ai_response` Message (with AI role, `content` and `tool_calls`)
        ai_response = Message(role=Role.AI, content=content, tool_calls=tool_calls)

        if choice.get("finish_reason") == "tool_calls":
            # - append `ai_response` to `messages`
            # - call `_process_tool_calls` with `tool_calls` and assign result to `tool_messages` variable
            # - add `tool_messages` to `messages` (use `extend` method)
            # - make recursive call (return `get_completion` with `messages` and `print_request`)
            messages.append(ai_response)
            tool_messages = self._process_tool_calls(tool_calls or [])
            messages.extend(tool_messages)
            return self.get_completion(messages, print_request, stream=stream)
        return ai_response

    def _get_completion_stream(
        self,
        request_data: dict[str, Any],
        headers: dict[str, str],
    ) -> tuple[dict[str, Any], str | None]:
        request_data = dict(request_data)
        request_data["stream"] = True

        response = requests.post(
            url=self._endpoint,
            headers=headers,
            json=request_data,
            stream=True,
        )
        if response.status_code != 200:
            raise Exception(f"HTTP {response.status_code}: {response.text}")

        content_parts: list[str] = []
        tool_calls_acc: list[dict[str, Any]] = []
        finish_reason: str | None = None

        for raw_line in response.iter_lines(decode_unicode=True):
            if not raw_line:
                continue
            line = raw_line.strip()
            if not line.startswith("data:"):
                continue
            data = line[len("data:"):].strip()
            if data == "[DONE]":
                break

            try:
                payload = json.loads(data)
            except json.JSONDecodeError:
                continue

            choices = payload.get("choices", [])
            if not choices:
                continue
            choice = choices[0]
            finish_reason = choice.get("finish_reason") or finish_reason
            delta = choice.get("delta", {})

            if "content" in delta:
                content_piece = delta.get("content") or ""
                if content_piece:
                    print(content_piece, end="", flush=True)
                    content_parts.append(content_piece)

            if "tool_calls" in delta:
                self._merge_tool_calls(tool_calls_acc, delta.get("tool_calls") or [])

        if content_parts:
            print()

        message_data: dict[str, Any] = {"content": "".join(content_parts)}
        if tool_calls_acc:
            message_data["tool_calls"] = tool_calls_acc
        return message_data, finish_reason

    def _merge_tool_calls(
        self,
        acc: list[dict[str, Any]],
        deltas: list[dict[str, Any]],
    ) -> None:
        for delta in deltas:
            index = delta.get("index", 0)
            while len(acc) <= index:
                acc.append({
                    "id": None,
                    "type": "function",
                    "function": {"name": None, "arguments": ""}
                })

            if "id" in delta:
                acc[index]["id"] = delta["id"]
            if "type" in delta:
                acc[index]["type"] = delta["type"]

            function_delta = delta.get("function") or {}
            if "name" in function_delta:
                acc[index]["function"]["name"] = function_delta["name"]
            if "arguments" in function_delta:
                acc[index]["function"]["arguments"] += function_delta["arguments"]


    def _process_tool_calls(self, tool_calls: list[dict[str, Any]]) -> list[Message]:
        """Process tool calls and add results to messages."""
        tool_messages = []
        for tool_call in tool_calls:
            #TODO:
            # 1. Get `id` from `tool_call` and assign to `tool_call_id` variable
            # 2. Get `function` from `tool_call` and assign to `function` variable
            # 3. Get `name` from `function` and assign to `function_name` variable
            # 4. Get `arguments` from `function` as json (json.loads) and assign to `arguments` variable
            # 5. Call `_call_tool` with `function_name` and `arguments`, and assign to `tool_execution_result` variable
            # 6. Append to `tool_messages` Message with:
            #       - role=Role.TOOL
            #       - name=function_name
            #       - tool_call_id=tool_call_id
            #       - content=tool_execution_result
            # 7. print(f"FUNCTION '{function_name}'\n{tool_execution_result}\n{'-'*50}")
            # 8. Return `tool_messages`
            # -----
            # FYI: It is important to provide `tool_call_id` in TOOL Message. By `tool_call_id` LLM make a  relation
            #      between Assistant message `tool_calls[i][id]` and message in history.
            #      In case if no Tool message presented in history (no message at all or with different tool_call_id),
            #      then LLM with answer with Error (that not find tool message with specified id).
            tool_call_id = tool_call.get("id")
            function = tool_call.get("function", {})
            function_name = function.get("name")
            arguments = json.loads(function.get("arguments", "{}"))
            tool_execution_result = self._call_tool(function_name, arguments)
            tool_messages.append(
                Message(
                    role=Role.TOOL,
                    name=function_name,
                    tool_call_id=tool_call_id,
                    content=tool_execution_result
                )
            )
            print(f"FUNCTION '{function_name}'\n{tool_execution_result}\n{'-'*50}")

        return tool_messages

    def _call_tool(self, function_name: str, arguments: dict[str, Any]) -> str:
        # Get tool from `__tools_dict`, id present then return executed result, otherwise return `f"Unknown function: {function_name}"`
        tool = self._tools_dict.get(function_name)
        if tool:
            return tool.execute(arguments)
        return f"Unknown function: {function_name}"
