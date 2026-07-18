from pydantic import BaseModel, Field

from schemas.review import Review


class ResearchState(BaseModel):

    query: str

    search_results: list = Field(default_factory=list)

    research: str = ""

    summary: str = ""

    feedback: str = ""

    review: Review = Field(default_factory=Review)

    final_report: str = ""