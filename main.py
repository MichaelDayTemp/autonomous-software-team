
import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

client = OpenAI()

description = input("Describe your application: ")

print("Generating a response")

PRODUCT_MANAGER_INSTRUCTIONS = """
You are a product manager in a software engineering team.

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


def generate_requirements(description: str) -> str:
    response = client.responses.create(
        model=os.environ["OPENAI_MODEL"],
        instructions=PRODUCT_MANAGER_INSTRUCTIONS,
        input=description
    )

    return response.output_text
    
 


def main():
    description = input("Describe your application: ")
    requirements = generate_requirements(description)
    print(requirements)


if __name__ == "__main__":
    main()

print("\n--- API Metadata ---")
print("Model:", response.model)
print("Total tokens:", response.usage.total_tokens)
