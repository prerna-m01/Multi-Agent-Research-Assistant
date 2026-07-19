from services.llm_service import LLMService

from prompts.writer_prompt import WRITER_PROMPT
from schemas.research_state import ResearchState


class WriterAgent:
    """
    Writer Agent

    Responsibilities:
    -----------------
    - Generate the final research report.
    - Rewrite the report using Critic feedback if available.
    """

    def __init__(self):
        self.llm = LLMService()

    def run(self, state: ResearchState) -> ResearchState:

        prompt = WRITER_PROMPT.format(
            query=state.query,
            summary=state.summary,
            feedback=state.feedback
        )

        report = self.llm.generate(prompt)

        state.final_report = report

        print("=" * 80)
        print("WRITER OUTPUT")
        print("=" * 80)
        print(state.final_report)

        return state
    
