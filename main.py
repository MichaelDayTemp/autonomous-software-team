
import os

from openai import OpenAI, OpenAIError
from dotenv import load_dotenv
from pydantic import ValidationError

from usage_tracker import UsageTracker
from schemas import ProductRequirements


load_dotenv()

client = OpenAI()


PRODUCT_MANAGER_INSTRUCTIONS = """
You are a product manager in a software engineering team. 

For each functional requirement:
- Assign a unique sequential ID such as FR-001.
- Provide a concise title and detailed description.
- Assign a priority of low, medium, or high.
- Include requirement-specific, testable acceptance criteria.

Your responsibilities:
- Analyze natural language application descriptions.
- Identify functional and non-functional requirements.
- Identify technical and business constraints.
- Define measurable acceptance criteria.

Your restrictions:
- Do not write implementation code.
- Do not design detailed system architecture.
- Do not invent unnecessary features.
- Clearly identify unconfirmed assumptions.
- Use empty lists when a category is not applicable.


Application-level acceptance criteria should describe
overall product completion conditions.

Generate extremely concise, actionable, and testable requirements.
"""


def generate_requirements(
    description: str,
    tracker: UsageTracker
) -> ProductRequirements:

    model = os.environ["OPENAI_MODEL"]

    response = client.responses.parse(
        model=model,
        instructions=PRODUCT_MANAGER_INSTRUCTIONS,
        input=description,
        text_format=ProductRequirements,
        max_output_tokens=3000
    )

    # Preserve usage tracking from Lesson 1.3
    if response.usage is not None:

        tracker.record(
            model,
            response.usage.input_tokens,
            response.usage.output_tokens,
            agent_name="product_manager"
        )

    # Check generation status
    if response.status != "completed":
        raise RuntimeError(
            f"Generation did not complete: {response.status}"
        )

    # Handle missing structured output
    if response.output_parsed is None:
        raise RuntimeError(
            "No valid structured requirements were returned."
        )

    return response.output_parsed


def main():

    tracker = UsageTracker()

    while True:

        description = input(
            "\nDescribe your application: "
        ).strip()

        if description.lower() == "exit":
            break

        if not description:
            continue

        print("Generating product requirements...")

        try:
            requirements = generate_requirements(
                description,
                tracker
            )

            print(requirements.model_dump_json(indent=2))

        except (OpenAIError, ValidationError, RuntimeError) as error:
            print(f"Requirements generation failed: {error}")

        print(
            f"\nEstimated session cost: "
            f"${tracker.total_cost:.6f}"
        )

    print("\n--- Final Session Summary ---")

    for key, value in tracker.summary().items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
