from prompts.research_prompt import RESEARCH_PROMPT
from services.llm_service import LLMService


class ResearchAgent:

    def __init__(self):
        self.llm = LLMService()

    def run(self, state):

        prompt = RESEARCH_PROMPT.format(

            query=state.query,

            context=state.context

        )

        state.research = self.llm.generate(prompt)

        print("=" * 80)
        print("RESEARCH OUTPUT")
        print("=" * 80)
        print(state.research)

        return state
    
    