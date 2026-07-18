from datetime import datetime

from schemas.research_state import ResearchState


class ReportAgent:

    def run(self, state: ResearchState):

        review = state.review

        report = {
            "query": state.query,

            "generated_at": datetime.utcnow().isoformat(),

            "research": state.research,

            "summary": state.summary,

            "final_report": state.final_report,

            "review": {
                "overall_score": review.overall_score,
                "decision": review.decision,
                "strengths": review.strengths,
                "weaknesses": review.weaknesses,
                "recommended_changes": review.recommended_changes
            },

            "approved": review.decision == "Approved"
        }

        return report