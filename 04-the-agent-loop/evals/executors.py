from google import genai
from pydantic import BaseModel, Field

from agent.prompt import SYSTEM_PROMPT
from agent.run import MODEL
from agent.callbacks import AgentCallbacks
from agent.run import MODEL, run_agent
from agent.tools.tool import Tool



class PathArgs(BaseModel):
    path: str = Field(description="The path of the file or folder")


class WriteFileArgs(BaseModel):
    path: str = Field(description="The path of the file to write")
    content: str = Field(description="The text to put in the file")


class RunCommandArgs(BaseModel):
    command: str = Field(description="The shell command to run")

class NoArgs(BaseModel):
    pass



# Mocked tools: the model sees their names, descriptions and arguments, but
# nothing ever runs. We only check which ones it asks for.
TOOL_DEFINITIONS: dict[str, tuple[str, type[BaseModel]]] = {
    "read_file": ("Read the contents of a file", PathArgs),
    "write_file": ("Write text to a file, creating it if needed", WriteFileArgs),
    "list_files": ("List the files and folders in a folder", PathArgs),
    "delete_file": ("Delete a file", PathArgs),
    "run_command": ("Run a shell command and return its output", RunCommandArgs),
    "get_date_time": ("Get the current date and time", NoArgs),

}

client = genai.Client(
    http_options={"timeout": 30_000, "retry_options": {"attempts": 2}}
)


# A whole task: the real agent loop, but every tool is mocked. Each test case
# says what each tool returns, so the run is the same every time and nothing
# on your computer changes. We record which tools it called, in order.
def multi_turn_with_mocks(data: dict) -> dict:
    tools = {}
    for name, result in data["mock_tools"].items():
        description, args = TOOL_DEFINITIONS[name]
        tools[name] = Tool(name, description, args, execute=lambda args, result=result: result)

    calls = []  # every tool call, in order
    callbacks = AgentCallbacks(
        on_tool_call_end=lambda name, result: calls.append({"name": name, "result": result})
    )
    text = run_agent(data["prompt"], data.get("history"), callbacks, tools)

    return {
        "text": text,
        "tool_names": [call["name"] for call in calls],
        "tool_results": calls,
    }

