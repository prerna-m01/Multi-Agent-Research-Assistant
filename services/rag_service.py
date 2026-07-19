from pathlib import Path
from typing import List, Tuple

from langchain_community.document_loaders import PyMuPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings

from services.llm_service import LLMService
from sentence_transformers import CrossEncoder

reranker = CrossEncoder(
    "cross-encoder/ms-marco-MiniLM-L-6-v2"
)

VECTORSTORE_DIR = "vectorstore"

llm = LLMService()

_embedding_model = None


# -------------------------------------------------------
# Embedding Model
# -------------------------------------------------------

def get_embedding_model():
    """
    Load embedding model only once.

    BAAI/bge-base-en-v1.5 provides much better retrieval
    quality than MiniLM for research papers.
    """

    global _embedding_model

    if _embedding_model is None:

        _embedding_model = HuggingFaceEmbeddings(
            model_name="BAAI/bge-base-en-v1.5",
            model_kwargs={
                "device": "cpu"
            },
            encode_kwargs={
                "normalize_embeddings": True
            }
        )

    return _embedding_model


# -------------------------------------------------------
# Chroma Vector Store
# -------------------------------------------------------

def get_vectorstore():

    return Chroma(
        persist_directory=VECTORSTORE_DIR,
        embedding_function=get_embedding_model()
    )


# -------------------------------------------------------
# PDF Processing
# -------------------------------------------------------

def process_pdf(file_path: str):

    loader = PyMuPDFLoader(file_path)

    documents = loader.load()

    filtered_docs = []

    for doc in documents:

        text = doc.page_content.lower()

        # Skip References/Bibliography pages
        filtered_docs = []

    skip = False

    for doc in documents:

        text = doc.page_content.lower()

        if (
            "references" in text
            or "bibliography" in text
            or "works cited" in text
        ):
            skip = True

        if skip:
            continue

        filtered_docs.append(doc)

        if "bibliography" in text:
            continue

        if "works cited" in text:
            continue

        filtered_docs.append(doc)

    splitter = RecursiveCharacterTextSplitter(

        chunk_size=700,
        chunk_overlap=150,

        separators=[
            "\n\n",
            "\n",
            ". ",
            " ",
            ""
        ]

    )

    chunks = splitter.split_documents(filtered_docs)

    chunks = [

    chunk

    for chunk in chunks

    if len(chunk.page_content.split()) > 40

]
    
    filename = Path(file_path).name

    for chunk in chunks:

        text = chunk.page_content.lower()

        section = "body"

        if "abstract" in text:
            section = "abstract"

        elif "introduction" in text:
            section = "introduction"

        elif "method" in text:
            section = "methodology"

        elif "experiment" in text:
            section = "experiments"

        elif "result" in text:
            section = "results"

        elif "conclusion" in text:
            section = "conclusion"

        chunk.metadata["section"] = section
        chunk.metadata["source"] = filename
        chunk.metadata["page"] = chunk.metadata.get("page", 0)

    db = get_vectorstore()

    db.add_documents(chunks)

    print(f"Indexed {len(chunks)} chunks")

    return True
# -------------------------------------------------------
# Query Expansion
# -------------------------------------------------------

def expand_query(query: str):

    q = query.lower()

    if "title" in q:

        return query + """
        paper title
        first page
        abstract
        authors
        """

    if "author" in q:

        return query + """
        authors
        affiliation
        first page
        """

    if "method" in q:

        return query + """
        methodology
        approach
        architecture
        training
        """

    if "dataset" in q:

        return query + """
        dataset
        data
        corpus
        benchmark
        """

    if "result" in q:

        return query + """
        results
        evaluation
        accuracy
        benchmark
        """

    return query + """
        research paper
        abstract
        introduction
        methodology
        results
        discussion
        conclusion
        """
            
# -------------------------------------------------------
# Remove Duplicate Chunks
# -------------------------------------------------------

def remove_duplicates(documents):

    unique = []

    seen = set()

    for doc in documents:

        key = (

            doc.metadata.get("source"),

            doc.metadata.get("page"),

            doc.page_content[:150]

        )

        if key not in seen:

            seen.add(key)

            unique.append(doc)

    return unique

# -------------------------------------------------------
# RAG Question Answering
# -------------------------------------------------------

def answer_question(question: str):
    """
    Answer questions using the uploaded document only.

    Features
    --------
    ✔ Hybrid Retrieval
    ✔ Better Prompt
    ✔ Anti-Hallucination
    ✔ Source Citations
    """

    try:

        context, sources = retrieve_context(
            question,
            k=8
        )

        if not context:

            return {

                "answer": "No relevant information found in the uploaded document.",

                "sources": []

            }

        prompt = f"""
You are an expert AI Research Assistant.

You MUST answer ONLY from the retrieved document context.

---------------------------------------------------------
STRICT RULES
---------------------------------------------------------

1. NEVER use external knowledge.

2. NEVER guess.

3. NEVER infer missing facts.

4. NEVER fabricate:
   • Title
   • Authors
   • Dataset
   • Results
   • Accuracy
   • Conclusions

5. Every statement MUST come from the retrieved context.

6. If information is absent, write exactly:

"Not found in the retrieved document."

7. If two retrieved chunks disagree,
mention the inconsistency.

8. At the end of every section include:

(Source: Page X)

using the page numbers provided.

---------------------------------------------------------
QUESTION
---------------------------------------------------------

{question}

---------------------------------------------------------
RETRIEVED CONTEXT
---------------------------------------------------------

{context}

---------------------------------------------------------
OUTPUT FORMAT
---------------------------------------------------------

# Paper Title

# Research Objective

# Problem Statement

# Methodology

# Dataset

# Machine Learning / Deep Learning Methods

# Experimental Setup

# Results

# Advantages

# Limitations

# Future Work

# Conclusion

# Missing Information

Rules for Missing Information

For every missing section write

"Not found in the retrieved document."

Never invent information.
"""

        answer = llm.generate(prompt)

        return {

            "answer": answer,

            "sources": sources

        }

    except Exception as e:

        return {

            "answer": f"Error: {str(e)}",

            "sources": []

        }
    
# -------------------------------------------------------
# Hybrid Retrieval
# -------------------------------------------------------

def retrieve_context(
    query: str,
    k: int = 8
):
    """
    Hybrid Retrieval

    1. Query Expansion
    2. Similarity Search
    3. MMR Search
    4. Remove Duplicates
    5. Return Context + Sources
    """

    db = get_vectorstore()

    expanded_query = expand_query(query)

    # ------------------------------------
    # Similarity Search
    # ------------------------------------

    results = db.similarity_search_with_score(
        expanded_query,
        k=30
    )

    similarity_docs = []

    print("\nSimilarity Scores")
    print("=" * 80)

    for doc, score in results:

        print(f"Page : {doc.metadata.get('page')}")

        print(f"Score: {score}")

        print(doc.page_content[:250])

        print("=" * 80)

        similarity_docs.append(doc)

    # ------------------------------------
    # Maximum Marginal Relevance Search
    # ------------------------------------

    mmr_docs = db.max_marginal_relevance_search(
        expanded_query,
        k=20,
        fetch_k=50
    )

    # ------------------------------------
    # Merge Results
    # ------------------------------------

    docs = similarity_docs + mmr_docs

    docs = remove_duplicates(docs)

    if "title" in query.lower():

        docs = sorted(

            docs,

            key=lambda d: d.metadata.get("page", 999)

        )

    #docs = rerank_documents(
    #    query,
     #   docs
    #)

    docs = docs[:8]
    print("\n" + "=" * 80)
    print("TOP RETRIEVED CHUNKS")
    print("=" * 80)

    for i, doc in enumerate(docs):

        print(f"\nChunk {i+1}")
        print(f"Source : {doc.metadata.get('source')}")
        print(f"Page   : {doc.metadata.get('page')}")

        print(doc.page_content[:800])

    print("=" * 80)
    if not docs:

        return "", []

    # ------------------------------------
    # Build Context
    # ------------------------------------

    context_parts = []

    sources = []

    seen_sources = set()

    for doc in docs:

        source = Path(
            doc.metadata.get(
                "source",
                "Unknown"
            )
        ).name

        page = doc.metadata.get(
            "page",
            "N/A"
        )

        context_parts.append(
    f"""
### DOCUMENT

Source : {source}

Page : {page}

Content:

{doc.page_content}
"""
)

        key = (source, page)

        if key not in seen_sources:

            seen_sources.add(key)

            sources.append(

                {
                    "source": source,
                    "page": page,
                    "content": doc.page_content
                }

            )

    context = "\n\n".join(context_parts)

    return context, sources


def rerank_documents(query, docs):

    pairs = [
        (query, doc.page_content)
        for doc in docs
    ]

    scores = reranker.predict(pairs)

    ranked = sorted(

        zip(scores, docs),

        key=lambda x: x[0],

        reverse=True

    )

    return [doc for _, doc in ranked]