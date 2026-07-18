CRITIC_PROMPT = """
You are an expert AI Critic.

User Question:
{query}

Research Summary:
{summary}

Generated Report:
{report}

Evaluate:

1. Accuracy
2. Completeness
3. Clarity
4. Helpfulness
5. Evidence

Return ONLY valid JSON.

{{
    "overall_score":0,
    "decision":"Approved",
    "strengths":[],
    "weaknesses":[],
    "recommended_changes":[]
}}

Rules

- Score 1-10.
- If score < 8
decision = Revise

Otherwise

Approved
"""