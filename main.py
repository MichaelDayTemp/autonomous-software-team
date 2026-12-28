
import os
from openai import OpenAI
from dotenv import load_dotenv
from usage_tracker import UsageTracker

load_dotenv()

client = OpenAI()

PRODUCT_MANAGER_INSTRUCTIONS = """
You are a product manager in a software engineering team. Respond as concisely as possible.

Your responsibilities:
- Analyze natural language application descriptions.
- Identify functional requirements.
- Identify non-functional requirements.
- Identify technical and business constraints.
- Define acceptance criteria.

Your restrictions:
- Do not write implementation code.
- Do not design detailed system architecture.
- Do not invent unnecessary features.
- Clearly identify any assumptions you make.

Organize your response into the following sections:
1. Application Name
2. Product Overview
3. Functional Requirements
4. Non-Functional Requirements
5. Constraints
6. Acceptance Criteria
7. Assumptions
"""


def generate_requirements(
    description: str,
    tracker: UsageTracker
) -> str:

    model = os.environ["OPENAI_MODEL"]

    response = client.responses.create(
        model=model,
        instructions=PRODUCT_MANAGER_INSTRUCTIONS,
        input=description,
        max_output_tokens=3000
    )

    if response.usage is not None:
        tracker.record(
        model,
        response.usage.input_tokens,
        response.usage.output_tokens,
        agent_name="product_manager"
        )

    if response.status != "completed":
        raise RuntimeError(
            f"Generation did not complete: {response.status}"
        )

    return response.output_text


def main():

    tracker = UsageTracker()

    description = input("Describe your application: ")

    print("Generating product requirements...")

    requirements = generate_requirements(
        description,
        tracker
    )

    print(requirements)

    usage = tracker.summary()

    print("\n--- Session Usage ---")
    print("Requests:", usage["requests"])
    print("Input tokens:", usage["input_tokens"])
    print("Output tokens:", usage["output_tokens"])
    print("Total tokens:", usage["total_tokens"])
    print(
        f"Estimated cost: "
        f"${usage['estimated_cost_usd']:.6f}"
    )


if __name__ == "__main__":
    main()

