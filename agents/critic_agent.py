import json

from services.llm_service import LLMService
from prompts.critic_prompt import CRITIC_PROMPT
from schemas.review import Review


class CriticAgent:

    def __init__(self):
        self.llm = LLMService()

    def run(self, state):

        prompt = CRITIC_PROMPT.format(
            query=state.query,
            summary=state.summary,
            report=state.final_report
        )

        response = self.llm.generate(prompt)

        try:

            review = json.loads(response)

            state.review = Review(**review)

        except Exception:

            state.review = Review(
                overall_score=5,
                decision="Revise",
                strengths=[],
                weaknesses=["Unable to parse critic response."],
                recommended_changes=[
                    "Rewrite the report with better structure."
                ]
            )

        return state