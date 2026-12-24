import sys
from pathlib import Path

# Support running either `uv run python -m evals.test_judge` or `uv run python evals/test_judge.py`.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from evals.evaluators import llm_judge
from evals.run_evals import load_dataset


def main() -> None:
    """Test llm_judge on the first agent_multiturn case with a wrong and a vague answer."""
    case = load_dataset("agent_multiturn")[0]
    tool_results = [
        {"name": "read_file", "result": case["data"]["mock_tools"]["read_file"]}
    ]

    test_answers = [
        ("Wrong answer", "The API endpoint is https://api.other.com/v2"),
        ("Vague answer", "I read the file. It has an endpoint."),
    ]

    print(f"Task: {case['target']['original_task']}")
    print(f"Mocked read_file result: {tool_results[0]['result']}\n")

    for label, answer in test_answers:
        print(f"--- {label} ---")
        print(f"Answer: {answer}")
        score = llm_judge({"tool_results": tool_results, "text": answer}, case["target"])
        print(f"Normalized score: {score:.2f}\n")


if __name__ == "__main__":
    main()
