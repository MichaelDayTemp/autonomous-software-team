from pathlib import Path
from core.schemas import ProductRequirements


def save_requirements(
    requirements: ProductRequirements,
    filename: str
) -> None:

    Path(filename).write_text(
        requirements.model_dump_json(indent=2),
        encoding="utf-8"
    )


def load_requirements(
    filename: str
) -> ProductRequirements:

    data = Path(filename).read_text(
        encoding="utf-8"
    )

    return ProductRequirements.model_validate_json(data)
    