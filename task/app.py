import os

from task.client import DialClient
from task.models.conversation import Conversation
from task.models.message import Message
from task.models.role import Role
from task.prompts import SYSTEM_PROMPT
from task.tools.users.create_user_tool import CreateUserTool
from task.tools.users.delete_user_tool import DeleteUserTool
from task.tools.users.get_user_by_id_tool import GetUserByIdTool
from task.tools.users.search_users_tool import SearchUsersTool
from task.tools.users.update_user_tool import UpdateUserTool
from task.tools.users.user_client import UserClient
from task.tools.web_search import WebSearchTool
from dotenv import load_dotenv
load_dotenv()

DIAL_ENDPOINT = os.getenv("DIAL_URL")
MODEL_NAME = os.getenv("MODEL_NAME")
STREAM_RESPONSES = os.getenv("STREAM_RESPONSES", "false").lower() in {"1", "true", "yes", "y"}
API_KEY = os.getenv("DIAL_API_KEY")
if not API_KEY:
    raise ValueError("DIAL_API_KEY is not set")
if not DIAL_ENDPOINT:
    raise ValueError("DIAL_URL (or DIAL_ENDPOINT) is not set")
if not MODEL_NAME:
    raise ValueError("MODEL_NAME is not set")

def main():
    #TODO:
    # 1. Create UserClient
    # 2. Create DialClient with all tools (WebSearchTool, GetUserByIdTool, SearchUsersTool, CreateUserTool, UpdateUserTool, DeleteUserTool)
    # 3. Create Conversation and add there first System message with SYSTEM_PROMPT (you need to write it in task.prompts#SYSTEM_PROMPT)
    # 4. Run infinite loop and in loop and:
    #    - get user input from terminal (`input("> ").strip()`)
    #    - Add User message to Conversation
    #    - Call DialClient with conversation history
    #    - Add Assistant message to Conversation and print its content
    user_client = UserClient()
    tools = [
        WebSearchTool(API_KEY, DIAL_ENDPOINT),
        GetUserByIdTool(user_client),
        SearchUsersTool(user_client),
        CreateUserTool(user_client),
        UpdateUserTool(user_client),
        DeleteUserTool(user_client),
    ]
    dial_client = DialClient(
        endpoint=DIAL_ENDPOINT,
        deployment_name=MODEL_NAME,
        api_key=API_KEY,
        tools=tools,
    )

    conversation = Conversation()
    conversation.add_message(Message(role=Role.SYSTEM, content=SYSTEM_PROMPT))

    while True:
        print("User service. Type 'exit' or 'quit' to exit.")
        user_input = input("User: ").strip()
        if user_input == "exit" or user_input == "quit":
            break
        if not user_input:
            continue

        conversation.add_message(Message(role=Role.USER, content=user_input))
        ai_response = dial_client.get_completion(conversation.get_messages(), stream=STREAM_RESPONSES)
        conversation.add_message(ai_response)
        if not STREAM_RESPONSES:
            print(ai_response.content)


main()

#TODO:
# Request sample:
# Add Andrej Karpathy as a new user
