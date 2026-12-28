
from pydantic import BaseModel, ConfigDict, Field


class ProductRequirements(BaseModel):

    model_config = ConfigDict(extra="forbid")

    application_name: str = Field(
        description="A concise name for the application."
    )

    product_overview: str = Field(
        description="A brief description of the application."
    )

    functional_requirements: list[str] = Field(
        description="Features the application must implement."
    )

    non_functional_requirements: list[str] = Field(
        description="Quality, performance, and usability requirements."
    )

    constraints: list[str] = Field(
        description="Technical and business limitations."
    )

    acceptance_criteria: list[str] = Field(
        description="Conditions used to verify successful implementation."
    )

    assumptions: list[str] = Field(
        description="Unconfirmed assumptions about the application."
    )
