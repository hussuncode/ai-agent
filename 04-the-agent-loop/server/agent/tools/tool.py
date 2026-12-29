from collections.abc import Callable
from dataclasses import dataclass

from pydantic import BaseModel


# A tool has three parts:
#   description  tells the model when to use it
#   args         the arguments it takes. Pydantic turns them into a JSON
#                schema for the model, and checks what the model sends back.
#   execute      the function that runs. The model never runs it: it only
#                asks for it, and our code decides whether to run it.
@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    args: type[BaseModel]
    execute: Callable[[BaseModel], str]
    needs_approval: bool | Callable[[BaseModel], bool] = False

    def requires_approval(self, checked_args: BaseModel) -> bool:
        """Return whether executing this tool with the given arguments requires approval."""
        if callable(self.needs_approval):
            return self.needs_approval(checked_args)
        return self.needs_approval

    # What the model sees: the name, the description and the schema, never the code.
    def definition(self) -> dict:
        return {
            "type": "function",
            "name": self.name,
            "description": self.description,
            "parameters": self.args.model_json_schema(),
        }
