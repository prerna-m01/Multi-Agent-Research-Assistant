from pydantic import BaseModel, Field


class Review(BaseModel):
    overall_score: float = Field(default=0.0)
    decision: str = "Pending"

    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)

    recommended_changes: list[str] = Field(default_factory=list)