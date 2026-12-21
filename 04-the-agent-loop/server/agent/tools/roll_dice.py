import random

from pydantic import BaseModel, Field

from agent.tools.tool import Tool


class RollDiceArgs(BaseModel):
    sides: int = Field(
        ge=1,
        description="Number of sides on the die (a positive integer, e.g. 6 or 20)",
    )


def roll_dice(args: RollDiceArgs) -> str:
    """Roll a die with the given number of sides and return a random number from 1 to sides."""
    if args.sides < 1:
        return "A die must have at least 1 side."
    return str(random.randint(1, args.sides))


roll_dice_tool = Tool(
    name="roll_dice",
    description="Roll a die with a given number of sides and return a random result from 1 to sides",
    args=RollDiceArgs,
    execute=roll_dice,
)
