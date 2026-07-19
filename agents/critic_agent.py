import json
import re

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

        print("\n" + "=" * 80)
        print("RAW CRITIC RESPONSE")
        print("=" * 80)
        print(response)
        print("=" * 80)

        try:

            # Remove markdown fences
            response = response.strip()

            response = response.replace("```json", "")
            response = response.replace("```", "")

            # Extract JSON object
            match = re.search(r"\{.*\}", response, re.DOTALL)

            if not match:
                raise ValueError("No JSON object found.")

            json_string = match.group(0)

            print("\nCLEANED JSON\n")
            print(json_string)

            review = json.loads(json_string)
            print("\nPARSED REVIEW")
            print(json.dumps(review, indent=4))

            state.review = Review(**review)
            print("\nPYDANTIC REVIEW")
            print(state.review.model_dump_json(indent=4))

        except Exception as e:

            print("\nJSON PARSE ERROR")
            print(e)

            state.review = Review(
            paper_type="Unknown",
            overall_score=5,
            decision="Revise",
            strengths=[],
            weaknesses=[
                f"Unable to parse critic response: {e}"
            ],
            recommended_changes=[
                "Rewrite the report with better structure."
            ],
        )

        return state