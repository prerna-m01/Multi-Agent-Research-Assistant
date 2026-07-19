from services.llm_service import LLMService


class SummarizerAgent:
    """
    Summarizer Agent

    Responsibilities:
    - Read the structured research notes.
    - Preserve important facts and statistics.
    - Remove unnecessary details.
    - Create a concise summary for the Writer Agent.
    """

    def __init__(self):
        self.llm = LLMService()

    def run(self, state):
        research = state.research

        prompt = f"""
You are an expert Research Summarizer.

Your job is to summarize research findings into concise notes for another AI writer.

Research Notes:

{research}

Instructions:

- Keep only the most important information.
- Preserve statistics and numbers.
- Preserve important facts.
- Preserve conflicting viewpoints.
- Mention any uncertainty.
- Keep the summary under 400 words.
- Do NOT introduce new information.
- Do NOT answer the user's question.

Return Markdown using this format.

# Executive Summary

## Main Findings
- ...

## Key Statistics
- ...

## Important Insights
- ...

## Risks / Limitations
- ...
"""

        summary = self.llm.generate(prompt)

        state.summary = summary

        print("=" * 80)
        print("SUMMARY OUTPUT")
        print("=" * 80)
        print(state.summary)

        return state

