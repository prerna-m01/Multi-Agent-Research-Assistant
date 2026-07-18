from agents.search_agent import SearchAgent
from agents.research_agent import ResearchAgent
from agents.summarizer_agent import SummarizerAgent
from agents.writer_agent import WriterAgent
from agents.critic_agent import CriticAgent


class PlannerAgent:
    """
    Planner Agent

    Orchestrates the complete research workflow.

    Workflow:

    User Query
        ↓
    Search
        ↓
    Research
        ↓
    Summarize
        ↓
    Write
        ↓
    Critic
        ↓
    Revise (if needed)
        ↓
    Final Report
    """

    def __init__(self):

        self.search_agent = SearchAgent()
        self.research_agent = ResearchAgent()
        self.summarizer_agent = SummarizerAgent()
        self.writer_agent = WriterAgent()
        self.critic_agent = CriticAgent()

    async def run(self, query: str):

        state = {
            "query": query
        }

        # -----------------------------
        # Step 1 : Search
        # -----------------------------
        state = self.search_agent.run(state)

        # -----------------------------
        # Step 2 : Research
        # -----------------------------
        state = self.research_agent.run(state)

        # -----------------------------
        # Step 3 : Summarize
        # -----------------------------
        state = self.summarizer_agent.run(state)

        # -----------------------------
        # Step 4 : Write First Draft
        # -----------------------------
        state = self.writer_agent.run(state)

        # -----------------------------
        # Step 5 : Critic Review
        # -----------------------------
        state = self.critic_agent.run(state)

        max_iterations = 2
        iteration = 0

        while (
            state.review.decision == "Revise"
            and iteration < max_iterations
        ):

            state.feedback = "\n".join(
                state.review.recommended_changes
            )

            # Rewrite
            state = self.writer_agent.run(state)

            # Review Again
            state = self.critic_agent.run(state)

            iteration += 1

        return state