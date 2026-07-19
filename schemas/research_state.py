from pydantic import BaseModel, Field
from typing import Optional

from schemas.review import Review


class ResearchState(BaseModel):

    query: str

    context: str = ""

    search_results: list = Field(default_factory=list)

    research: str = ""

    summary: str = ""

    feedback: str = ""

    review: Optional[Review] = None

    final_report: str = ""