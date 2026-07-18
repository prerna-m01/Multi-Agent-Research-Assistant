from tavily import TavilyClient
import os


class SearchAgent:

    def __init__(self):
        self.client = TavilyClient(api_key=os.getenv("TAVILY_API_KEY"))

    def run(self, state):

        query = state.query

        response = self.client.search(
            query=query,
            search_depth="advanced",
            max_results=5
        )

        search_results = []

        for result in response["results"]:
            search_results.append({
                "title": result["title"],
                "url": result["url"],
                "content": result["content"]
            })

        state.search_results = search_results

        return state