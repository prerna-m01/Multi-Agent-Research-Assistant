from pydantic import BaseModel
from typing import List


class Review(BaseModel):

    paper_type: str

    overall_score: int

    decision: str

    strengths: List[str]

    weaknesses: List[str]

    recommended_changes: List[str]