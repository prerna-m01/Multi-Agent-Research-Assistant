from services.rag_service import retrieve_context
from core.logger import logger
import inspect

print("=" * 60)
print("SEARCH AGENT LOADED")
print(inspect.getfile(retrieve_context))
print("=" * 60)


class SearchAgent:

    def run(self, state):

        print("Running SearchAgent...")

        result = retrieve_context(state.query)

        print("Returned:", type(result))
        print("Length:", len(result))

        context, sources, confidence = result

        state.context = context
        state.search_results = sources

        logger.info(f"Confidence: {confidence}")

        return state