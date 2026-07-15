from pathlib import Path

from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings

from services.llm_service import LLMService


VECTORSTORE_DIR = "vectorstore"

llm = LLMService()

_embedding_model = None


def get_embedding_model():
    """
    Lazy load the embedding model.
    """

    global _embedding_model

    if _embedding_model is None:
        _embedding_model = HuggingFaceEmbeddings(
            model_name="sentence-transformers/all-MiniLM-L6-v2"
        )

    return _embedding_model


def get_vectorstore():
    """
    Return persistent Chroma vector database.
    """

    return Chroma(
        persist_directory=VECTORSTORE_DIR,
        embedding_function=get_embedding_model(),
    )


def process_pdf(file_path: str):
    """
    Process uploaded PDF and store embeddings.
    """

    loader = PyPDFLoader(file_path)

    documents = loader.load()

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=800,
        chunk_overlap=150,
        separators=[
            "\n\n",
            "\n",
            ". ",
            " ",
            "",
        ],
    )

    chunks = splitter.split_documents(documents)

    db = get_vectorstore()

    db.add_documents(chunks)

    return True


def answer_question(question: str):
    """
    Retrieve relevant chunks and answer user question.
    """

    try:

        db = get_vectorstore()

        docs = db.max_marginal_relevance_search(
            question,
            k=15,
            fetch_k=30,
        )

        if not docs:

            return {
                "answer": "No information found in the uploaded document.",
                "sources": [],
            }

        context = "\n\n".join(
            doc.page_content
            for doc in docs
        )

        sources = []

        seen = set()

        for doc in docs:

            source = (
                Path(
                    doc.metadata.get(
                        "source",
                        "Unknown",
                    )
                ).name
            )

            page = doc.metadata.get(
                "page",
                "N/A",
            )

            key = (source, page)

            if key not in seen:

                seen.add(key)

                sources.append(
                    {
                        "source": source,
                        "page": page,
                    }
                )

        prompt = f"""
You are an expert AI Research Assistant.

Answer ONLY using the supplied context.

Never invent information.

If the answer cannot be found in the context,
reply exactly:

"I could not find the answer in the uploaded document."

----------------------------
CONTEXT
----------------------------

{context}

----------------------------
QUESTION
----------------------------

{question}

Instructions:

If the user asks:

"Summarize the paper"

Provide:

1. Paper title (if available)

2. Research objective

3. Problem statement

4. Proposed approach

5. Dataset used

6. Machine Learning / Deep Learning methods

7. Key findings

8. Advantages

9. Limitations

10. Future work

11. Conclusion

Write a detailed summary using paragraphs and bullet points where appropriate.

Do NOT add external knowledge.

Always answer from the context only.
"""

        answer = llm.generate(prompt)

        return {
            "answer": answer,
            "sources": sources,
        }

    except Exception as e:

        return {
            "answer": f"Error: {str(e)}",
            "sources": [],
        }