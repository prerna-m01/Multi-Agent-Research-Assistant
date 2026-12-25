import json
import os
import time

from schemas.research_state import ResearchState

from agents.search_agent import SearchAgent
from agents.research_agent import ResearchAgent
from agents.summarizer_agent import SummarizerAgent
from agents.writer_agent import WriterAgent
from agents.critic_agent import CriticAgent
from agents.report_agent import ReportAgent

from database.db import SessionLocal
from database.crud import update_report, update_status

from core.logger import logger


class ResearchWorkflow:
    """
    Multi-Agent Research Workflow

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
    Reflection Loop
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

            logger.info("=" * 70)
            logger.info("RESEARCH WORKFLOW STARTED")
            logger.info(f"Query : {query}")
            logger.info("=" * 70)

            state = ResearchState(
                query=query
            )

            # ======================================================
            # STEP 1 : SEARCH
            # ======================================================

            logger.info("[1/6] Search Agent")

            state = self.search_agent.run(state)

            logger.info(
                f"Retrieved {len(state.search_results)} search results."
            )

            # ======================================================
            # STEP 2 : RESEARCH
            # ======================================================

            logger.info("[2/6] Research Agent")

            state = self.research_agent.run(state)

            # ======================================================
            # STEP 3 : SUMMARIZER
            # ======================================================

            logger.info("[3/6] Summarizer Agent")

            state = self.summarizer_agent.run(state)

            # ======================================================
            # STEP 4 : WRITER
            # ======================================================

            logger.info("[4/6] Writer Agent")

            state = self.writer_agent.run(state)

            # ======================================================
            # STEP 5 : CRITIC
            # ======================================================

            logger.info("[5/6] Critic Agent")

            state = self.critic_agent.run(state)
            print("=" * 80)
            print("CRITIC REVIEW")
            print("=" * 80)
            print(state.review.model_dump_json(indent=4))

            logger.info("=" * 60)
            logger.info("CRITIC REVIEW")
            logger.info("=" * 60)

            logger.info(f"Score     : {state.review.overall_score}")
            logger.info(f"Decision  : {state.review.decision}")

            logger.info("Strengths:")
            for item in state.review.strengths:
                logger.info(f"  + {item}")

            logger.info("Weaknesses:")
            for item in state.review.weaknesses:
                logger.info(f"  - {item}")

            logger.info("Recommended Changes:")
            for item in state.review.recommended_changes:
                logger.info(f"  * {item}")

            logger.info("=" * 60)

            self.log_critic_review(state)

            self.save_critic_review(state)

            # ======================================================
            # REFLECTION LOOP
            # ======================================================

            for attempt in range(self.MAX_RETRIES):

                if state.review.decision == "Approved":

                    logger.info(
                        "Critic approved the report."
                    )

                    break

                logger.info(
                    f"Revision requested "
                    f"({attempt + 1}/{self.MAX_RETRIES})"
                )

                state.feedback = "\n".join(
                    state.review.recommended_changes
                )

                logger.info("Writer revising report...")

                state = self.writer_agent.run(state)

                logger.info("Critic reviewing revised report...")

                state = self.critic_agent.run(state)

                self.log_critic_review(state)

                self.save_critic_review(state)

            # ======================================================
            # STEP 6 : REPORT
            # ======================================================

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

            logger.info("=" * 70)
            logger.info("WORKFLOW COMPLETED")
            logger.info(f"Execution Time : {execution_time} sec")
            logger.info(
                f"Critic Score : {result['review']['overall_score']}"
            )
            logger.info(
                f"Decision : {result['review']['decision']}"
            )
            logger.info("=" * 70)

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

    # ==========================================================
    # LOG CRITIC REVIEW
    # ==========================================================

    def log_critic_review(self, state):

        review = state.review

        logger.info("")
        logger.info("=" * 70)
        logger.info("CRITIC AGENT REVIEW")
        logger.info("=" * 70)

        logger.info(f"Overall Score : {review.overall_score}")
        logger.info(f"Decision      : {review.decision}")

        logger.info("")

        logger.info("Strengths")

        for strength in review.strengths:
            logger.info(f"   + {strength}")

        logger.info("")

        logger.info("Weaknesses")

        for weakness in review.weaknesses:
            logger.info(f"   - {weakness}")

        logger.info("")

        logger.info("Recommended Changes")

        for change in review.recommended_changes:
            logger.info(f"   * {change}")

        logger.info("=" * 70)
        logger.info("")

    # ==========================================================
    # SAVE REVIEW
    # ==========================================================

    def save_critic_review(self, state):

        review = state.review

        review_json = {

            "query": state.query,

            "overall_score": review.overall_score,

            "decision": review.decision,

            "strengths": review.strengths,

            "weaknesses": review.weaknesses,

            "recommended_changes": review.recommended_changes

        }

        os.makedirs("reports", exist_ok=True)

        with open(
            "reports/critic_reviews.jsonl",
            "a",
            encoding="utf-8"
        ) as file:

            file.write(
                json.dumps(
                    review_json,
                    ensure_ascii=False
                )
                + "\n"
            )