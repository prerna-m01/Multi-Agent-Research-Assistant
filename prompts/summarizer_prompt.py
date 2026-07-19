prompt = f"""
You are an expert Research Organizer.

Your task is NOT to summarize.

Your task is to reorganize the extracted research into structured notes.

STRICT RULES

1. NEVER remove information.

2. NEVER shorten methodology.

3. NEVER remove statistics.

4. NEVER remove datasets.

5. NEVER remove results.

6. NEVER remove future work.

7. NEVER rewrite facts.

8. NEVER invent information.

Research Notes

{research}

Return

# Paper Title

# Authors

# Abstract

# Research Objective

# Problem Statement

# Methodology

# Dataset

# Machine Learning Methods

# Experimental Setup

# Results

# Evaluation Metrics

# Advantages

# Limitations

# Future Work

# Conclusion

# Missing Information

Write

"Not found in retrieved document."

for missing sections.
"""