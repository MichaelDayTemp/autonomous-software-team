
import json

from pathlib import Path

from core.schemas import (
    ProductRequirements,
    RequirementRevision,
    ConversationSnapshot
)


class ConversationState:

    def __init__(self):
        self.revisions: list[RequirementRevision] = []

    @property
    def current_requirements(
        self
    ) -> ProductRequirements | None:

        if not self.revisions:
            return None

        return self.revisions[-1].requirements.model_copy(
            deep=True
        )

    @property
    def version(self) -> int:
        return len(self.revisions)

    def commit(
        self,
        user_request: str,
        requirements: ProductRequirements
    ) -> None:

        revision = RequirementRevision(
            version=self.version + 1,
            user_request=user_request,
            requirements=requirements.model_copy(deep=True)
        )

        self.revisions.append(revision)

    def get_revision(
        self,
        version: int
    ) -> RequirementRevision:

        if version < 1 or version > self.version:
            raise ValueError(
                f"Invalid revision version: {version}"
            )

        return self.revisions[version - 1].model_copy(
            deep=True
        )

    def reset(self) -> None:
        self.revisions.clear()

    # Exercise 1: Non-destructive rollback

    def rollback(self, version: int) -> None:

        target = self.get_revision(version)

        self.commit(
            user_request=f"Rollback to version {version}",
            requirements=target.requirements
        )

    # Exercise 2: Persistent state

    def save(self, filename: str) -> None:

        snapshot = ConversationSnapshot(
            revisions=self.revisions
        )

        path = Path(filename)

        path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        temporary_path = path.with_suffix(
            path.suffix + ".tmp"
        )

        temporary_path.write_text(
            snapshot.model_dump_json(indent=2),
            encoding="utf-8"
        )

        temporary_path.replace(path)

    def load(self, filename: str) -> None:

        path = Path(filename)

        snapshot = ConversationSnapshot.model_validate_json(
            path.read_text(encoding="utf-8")
        )

        self.revisions = snapshot.revisions


# Standalone context-building function

def build_context(
    user_request: str,
    state: ConversationState
) -> str:

    current = state.current_requirements

    if current is None:

        return json.dumps({
            "task": "create_requirements",
            "user_request": user_request
        })

    return json.dumps({
        "task": "revise_requirements",
        "current_requirements": current.model_dump(
            mode="json"
        ),
        "user_request": user_request
    })


# Exercise 3: Requirement change detection

def compare_requirements(
    previous: ProductRequirements,
    current: ProductRequirements
) -> dict:

    old = {
        requirement.id: requirement
        for requirement in previous.functional_requirements
    }

    new = {
        requirement.id: requirement
        for requirement in current.functional_requirements
    }

    old_ids = set(old)
    new_ids = set(new)

    common_ids = old_ids & new_ids

    added = sorted(new_ids - old_ids)

    removed = sorted(old_ids - new_ids)

    modified = sorted(
        requirement_id
        for requirement_id in common_ids
        if old[requirement_id] != new[requirement_id]
    )

    unchanged = sorted(
        requirement_id
        for requirement_id in common_ids
        if old[requirement_id] == new[requirement_id]
    )

    return {
        "added": added,
        "removed": removed,
        "modified": modified,
        "unchanged": unchanged
    }
