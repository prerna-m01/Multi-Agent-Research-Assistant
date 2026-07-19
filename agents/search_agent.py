from services.rag_service import retrieve_context


class SearchAgent:

    def run(self, state):

        context, sources = retrieve_context(
            state.query
        )

        state.context = context
        state.search_results = sources

        return state