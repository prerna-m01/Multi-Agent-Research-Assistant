import time

from orchestration.state import ResearchState

from agents.search_agent import SearchAgent
from agents.research_agent import ResearchAgent
from agents.summarizer_agent import SummarizerAgent
from agents.writer_agent import WriterAgent
from agents.critic_agent import CriticAgent
from agents.report_agent import ReportAgent
from schemas.research_state import ResearchState

from database.db import SessionLocal
from database.crud import update_report, update_status

from core.logger import logger


class ResearchWorkflow:
    """
    Orchestrates the complete multi-agent research workflow.

    Flow:
        Search
            ↓
        Research
            ↓
        Summarizer
            ↓
        Writer
            ↓
        Critic
            ↓
      Approved?
      /       \
    Yes        No
     |          |
     |     Writer Revision
     |          |
     └──────────┘
            ↓
        Report
    """

    MAX_RETRIES = 2

    def __init__(self):

        self.search_agent = SearchAgent()
        self.research_agent = ResearchAgent()
        self.summarizer_agent = SummarizerAgent()
        self.writer_agent = WriterAgent()
        self.critic_agent = CriticAgent()
        self.report_agent = ReportAgent()

    async def run(
        self,
        query: str,
        report_id: int
    ):

        db = SessionLocal()

        start_time = time.time()

        try:

            update_status(
                db,
                report_id,
                "running"
            )

            logger.info("=" * 60)
            logger.info("Research Workflow Started")
            logger.info(f"Query: {query}")
            logger.info("=" * 60)

            state = ResearchState(
                query=query
            )

            # =====================================================
            # STEP 1 : SEARCH
            # =====================================================

            logger.info("[1/6] Search Agent")

            state = self.search_agent.run(state)

            # =====================================================
            # STEP 2 : RESEARCH
            # =====================================================

            logger.info("[2/6] Research Agent")

            state = self.research_agent.run(state)

            # =====================================================
            # STEP 3 : SUMMARIZE
            # =====================================================

            logger.info("[3/6] Summarizer Agent")

            state = self.summarizer_agent.run(state)

            # =====================================================
            # STEP 4 : WRITER
            # =====================================================

            logger.info("[4/6] Writer Agent")

            state = self.writer_agent.run(state)

            # =====================================================
            # STEP 5 : CRITIC
            # =====================================================

            logger.info("[5/6] Critic Agent")

            state = self.critic_agent.run(state)

            # =====================================================
            # REFLECTION LOOP
            # =====================================================

            for attempt in range(self.MAX_RETRIES):

                if state.review.decision == "Approved":

                    logger.info(
                        "Report approved by Critic Agent."
                    )

                    break

                logger.info(
                    f"Revision requested "
                    f"({attempt + 1}/{self.MAX_RETRIES})"
                )

                state.feedback = "\n".join(
                    state.review.recommended_changes
                    
                )

                logger.info("Writer Agent revising report...")

                state = self.writer_agent.run(state)

                logger.info("Critic Agent reviewing revised report...")

                state = self.critic_agent.run(state)

            # =====================================================
            # STEP 6 : REPORT
            # =====================================================

            logger.info("[6/6] Report Agent")

            result = self.report_agent.run(state)

            update_report(
                db,
                report_id,
                result["final_report"]
            )

            update_status(
                db,
                report_id,
                "completed"
            )

            execution_time = round(
                time.time() - start_time,
                2
            )

            logger.info("=" * 60)
            logger.info("Research Workflow Completed")
            logger.info(
                f"Execution Time : {execution_time} seconds"
            )
            logger.info(
                f"Critic Score   : "
                f"{result['review']['overall_score']}"
            )
            logger.info(
                f"Decision       : "
                f"{result['review']['decision']}"
            )
            logger.info("=" * 60)

            return result

        except Exception as e:

            update_status(
                db,
                report_id,
                "failed"
            )

            logger.exception(e)

            raise

        finally:

            db.close()