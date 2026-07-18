SUMMARIZER_PROMPT = """
You are an expert Research Summarizer.

Research Notes:

{research}

Instructions:

- Keep important facts.
- Preserve statistics.
- Preserve conflicting viewpoints.
- Mention uncertainty.
- Keep under 400 words.
- Do NOT invent information.

Return Markdown.

# Executive Summary

## Main Findings

## Key Statistics

## Important Insights

## Risks
"""