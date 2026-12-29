from agent.tools.calculator import calculator_tool
from agent.tools.date_time import date_time_tool
from agent.tools.file_summary import file_summary_tool
from agent.tools.roll_dice import roll_dice_tool
from agent.tools.tool import Tool
from agent.tools.weather import weather_tool
from agent.tools.files import append_file_tool, delete_file_tool, list_files_tool, read_file_tool, write_file_tool
from agent.tools.web import read_page_tool, web_search_tool

# All the tools the agent can use, by name.
TOOLS: dict[str, Tool] = {
    tool.name: tool
    for tool in [
        date_time_tool,
        weather_tool,
        roll_dice_tool,
        calculator_tool,
        file_summary_tool,
        list_files_tool,
        read_file_tool,
        write_file_tool,
        append_file_tool,
        web_search_tool,
        read_page_tool,
        delete_file_tool,
    ]
}
