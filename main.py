
import os

from openai import OpenAI, OpenAIError
from dotenv import load_dotenv
from pydantic import ValidationError

from core.usage_tracker import UsageTracker
from core.schemas import ProductRequirements

from core.conversation_state import compare_requirements

from core.conversation_state import (
    ConversationState,
    build_context
)

from core.ticket_manager import TicketManager
from tools.ticket_tools import TicketToolRegistry
from agents.agent import Agent

from agents.agent_profiles import (
    PRODUCT_MANAGER_INSTRUCTIONS,
    PRODUCT_MANAGER_TICKET_CONFIG
)

load_dotenv()

client = OpenAI()



def generate_requirements(
    description: str,
    tracker: UsageTracker,
    state: ConversationState
) -> ProductRequirements:

    model = os.environ["OPENAI_MODEL"]

    context = build_context(description, state)

    response = client.responses.parse(
        model=model,
        instructions=PRODUCT_MANAGER_INSTRUCTIONS,
        input=context,
        text_format=ProductRequirements,
        max_output_tokens=4000,
        store=False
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

    requirements = response.output_parsed

    if requirements is None:

        raise RuntimeError(
            "No valid structured requirements returned."
        )

    state.commit(
        user_request=description,
        requirements=requirements
    )

    return requirements



def main():

    tracker = UsageTracker()
    state = ConversationState()

    ticket_manager = TicketManager()

    registry = TicketToolRegistry(
        ticket_manager,
        state
    )

    product_manager = Agent(
        config=PRODUCT_MANAGER_TICKET_CONFIG,
        client=client,
        model=os.environ["OPENAI_MODEL"],
        tracker=tracker,
        registry=registry
    )

    print("Product Manager")

    print(
        "Commands: exit, reset, history, show, "
        "rollback VERSION, save, load, tickets, task OBJECTIVE"
    )

    while True:

        description = input(
            "\nDescribe or modify your application: "
        ).strip()

        command = description.lower()

        if command == "exit":
            break

        if not description:
            continue

        if command == "reset":

            state.reset()

            print("Project state reset.")

            continue

        if command == "history":

            for revision in state.revisions:

                print(
                    f"Version {revision.version}: "
                    f"{revision.user_request}"
                )

            continue

        if command == "show":

            current = state.current_requirements

            if current is None:

                print("No requirements generated yet.")

            else:

                print(current.model_dump_json(indent=2))

            continue


        if command.startswith("rollback"):

            try:

                parts = command.split()

                if len(parts) != 2:
                    raise ValueError(
                        "Usage: rollback VERSION"
                    )

                version = int(parts[1])

                state.rollback(version)

                print(
                    f"Restored version {version} "
                    f"as version {state.version}."
                )

            except ValueError as error:

                print(error)

            continue
    

        if command == "save":

            try:

                state.save(
                    "artifacts/conversation.json"
                )

                print("Project state saved.")

            except (OSError, ValidationError) as error:

                print(f"Save failed: {error}")

            continue


        if command == "load":

            try:

                state.load(
                    "artifacts/conversation.json"
                )

                print(
                    f"Restored project at version "
                    f"{state.version}."
                )

            except (OSError, ValidationError) as error:

                print(f"Load failed: {error}")

            continue
                  
        if command == "tickets":

            tickets = ticket_manager.list_tickets()

            if not tickets:
                print("No tickets have been created.")

            for ticket in tickets:

                print(
                    ticket.model_dump_json(indent=2)
                )

            continue
        
        if command.startswith("task "):

            current = state.current_requirements

            if current is None:

                print("Generate requirements before creating tickets.")

                continue

            objective = description[5:].strip()

            if not objective:
                continue

            approval = input(
                "Allow this task to create or assign tickets? [y/N]: "
            ).strip().lower()

            allow_writes = approval == "y"

            context = (
                "Current application requirements:\n"
                + current.model_dump_json(indent=2)
                + "\n\nRequested objective:\n"
                + objective
            )

            try:

                result = product_manager.run(
                    objective=context,
                    allow_writes=allow_writes
                )

                print(result)

            except (OpenAIError, RuntimeError, ValueError) as error:

                print(f"Agent execution failed: {error}")

                print(
                    "Inspect tickets to check for any actions "
                    "completed before the failure."
                )

            print(
                f"Estimated session cost: "
                f"${tracker.total_cost:.6f}"
            )

            continue

        
        try:


            previous = state.current_requirements

            requirements = generate_requirements(
                description,
                tracker,
                state
            )

            if previous is not None:

                changes = compare_requirements(
                    previous,
                    requirements
                )

                print("\n--- Requirement Changes ---")

                for category, ids in changes.items():
                    print(f"{category}: {ids}")

                # Exercise 3: Detect affected tickets
                affected = ticket_manager.find_affected_tickets(
                    changes
                )

                if affected:

                    print("\n--- Tickets Requiring Review ---")

                    for ticket in affected:

                        print(
                            f"{ticket.id}: {ticket.title}"
                        )

                

            print(f"\nRequirements version: {state.version}")

            print(
                requirements.model_dump_json(indent=2)
            )

        except (
            OpenAIError,
            ValidationError,
            RuntimeError
        ) as error:

            print(f"Generation failed: {error}")
            print("Previous requirements preserved.")

        print(
            f"\nEstimated session cost: "
            f"${tracker.total_cost:.6f}"
        )

    print("\n--- Final Session Summary ---")

    for key, value in tracker.summary().items():

        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
