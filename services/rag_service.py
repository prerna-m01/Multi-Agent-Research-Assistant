import hashlib
import json
import re
from pathlib import Path
from typing import List, Optional, Tuple

import numpy as np
from langchain_community.document_loaders import PyMuPDFLoader
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings

from services.llm_service import LLMService
from sentence_transformers import CrossEncoder

try:
    from rank_bm25 import BM25Okapi
    BM25_AVAILABLE = True
except ImportError:
    # BM25 is optional (`pip install rank_bm25`). If missing, lexical
    # search is skipped rather than crashing the app.
    BM25_AVAILABLE = False

try:
    import fitz  # PyMuPDF
except ImportError:
    try:
        import pymupdf as fitz
    except ImportError:
        fitz = None

try:
    import pytesseract
    from PIL import Image
    OCR_AVAILABLE = True
except ImportError:
    # OCR needs the pytesseract binding *and* the system-level
    # tesseract binary installed. If either is missing, we fall back
    # to a warning instead of crashing.
    OCR_AVAILABLE = False

reranker = CrossEncoder(
    "cross-encoder/ms-marco-MiniLM-L-6-v2"
)

VECTORSTORE_DIR = "vectorstore"
METADATA_CACHE_PATH = Path(VECTORSTORE_DIR) / "metadata.json"

# --- Retrieval tuning constants -------------------------------------

# Parent Document Retriever pattern: small child chunks for precise
# retrieval, expanded back to their full parent page for completeness.
CHILD_CHUNK_SIZE = 300
CHILD_CHUNK_OVERLAP = 50

SIMILARITY_K = 60
MMR_K = 15
MMR_FETCH_K = 40
BM25_K = 30

# Rerank cutoff: keep everything within this margin of the top score,
# unless the top score itself is below MIN_ACCEPT (nothing relevant
# was found at all).
RERANK_TOP_MARGIN = 1.5
RERANK_MIN_ACCEPT = -3.0

SEMANTIC_DUP_THRESHOLD = 0.98
SEMANTIC_DUP_MAX_CANDIDATES = 120  # skip pairwise check above this size

REFERENCES_CUTOFF_RATIO = 0.85
CITATION_LINE_RATIO_THRESHOLD = 0.6

MAX_CONTEXT_WORDS = 3500
MAX_PARENT_BLOCKS_WHEN_COMPRESSED = 6
DEFAULT_TOP_K = 12

MULTI_QUERIES = [
    "paper title and authors",
    "abstract summary",
    "research objective and contribution",
    "methodology framework architecture",
    "dataset benchmark corpus used",
    "experimental setup",
    "results and evaluation accuracy",
    "advantages and limitations",
    "future work and conclusion",
]
MULTI_QUERY_K = 6

QUERY_EXPANSION_MAP = {
    "title": "paper title authors",
    "author": "paper title authors",
    "abstract": "abstract summary",
    "objective": "research objective contribution",
    "method": "method methodology framework architecture",
    "dataset": "dataset benchmark corpus",
    "result": "results evaluation accuracy",
    "future": "future work conclusion",
    "limitation": "limitations weaknesses",
}

llm = LLMService()

_embedding_model = None
_vectorstore = None

_bm25 = None
_bm25_texts = None
_bm25_metadatas = None

_REFERENCES_HEADING_RE = re.compile(
    r"\b(references|bibliography|works cited)\b",
    re.IGNORECASE,
)

_SECTION_HEADING_RE = re.compile(
    r"^\s*(?:[ivxlcdm]+\.?|\d+(?:\.\d+)*\.?)?\s*"
    r"(abstract|introduction|related work|methodology|methods?|"
    r"experiments?|experimental setup|results?|discussion|"
    r"conclusions?|future work|limitations?|appendix)\s*$",
    re.IGNORECASE,
)

_SECTION_MAP = {
    "abstract": "abstract",
    "introduction": "introduction",
    "related work": "introduction",
    "methodology": "methodology",
    "method": "methodology",
    "methods": "methodology",
    "experiment": "experiments",
    "experiments": "experiments",
    "experimental setup": "experiments",
    "result": "results",
    "results": "results",
    "discussion": "results",
    "conclusion": "conclusion",
    "conclusions": "conclusion",
    "future work": "conclusion",
    "limitations": "conclusion",
    "limitation": "conclusion",
    "appendix": "appendix",
}

_ABSTRACT_RE = re.compile(
    r"abstract[\s:—-]*\n?(.*?)"
    r"(?:\n\s*(?:1\s*\.?\s*)?introduction\b|\n\s*index terms\b|\n\s*keywords\b)",
    re.IGNORECASE | re.DOTALL,
)

_CITATION_LINE_RE = re.compile(r"^\s*(\[\d+\]|\(\d+\)|\d+\.)\s+\S")


# -------------------------------------------------------
# Embedding Model
# -------------------------------------------------------

def get_embedding_model():
    """
    Load embedding model only once.
    """

    global _embedding_model

    if _embedding_model is None:

        _embedding_model = HuggingFaceEmbeddings(
            model_name="BAAI/bge-m3",
            model_kwargs={"device": "cpu"},
            encode_kwargs={"normalize_embeddings": True},
        )

    return _embedding_model


# -------------------------------------------------------
# Chroma Vector Store (singleton)
# -------------------------------------------------------

def get_vectorstore():

    global _vectorstore

    if _vectorstore is None:
        _vectorstore = Chroma(
            persist_directory=VECTORSTORE_DIR,
            embedding_function=get_embedding_model(),
        )

    return _vectorstore


def clear_vectorstore():
    """
    Wipe everything currently indexed. This app is a single-paper-at-a-
    time RAG tool - without this, uploading a 2nd/3rd/... paper just
    keeps stacking chunks in the same collection forever, and
    retrieval eventually starts pulling in unrelated papers.
    """

    db = get_vectorstore()

    try:
        existing = db.get()
        ids = existing.get("ids", [])
        if ids:
            db.delete(ids)
    except Exception:
        pass

    _invalidate_bm25()

    try:
        if METADATA_CACHE_PATH.exists():
            METADATA_CACHE_PATH.unlink()
    except Exception:
        pass


# -------------------------------------------------------
# BM25 (cached, not rebuilt per query)
# -------------------------------------------------------

def _build_bm25_index(db):

    global _bm25, _bm25_texts, _bm25_metadatas

    if not BM25_AVAILABLE:
        return

    try:
        raw = db.get(include=["documents", "metadatas"])
    except Exception:
        return

    _bm25_texts = raw.get("documents", []) or []
    _bm25_metadatas = raw.get("metadatas", []) or []

    if not _bm25_texts:
        _bm25 = None
        return

    tokenized_corpus = [t.lower().split() for t in _bm25_texts]
    _bm25 = BM25Okapi(tokenized_corpus)


def _invalidate_bm25():
    global _bm25, _bm25_texts, _bm25_metadatas
    _bm25 = None
    _bm25_texts = None
    _bm25_metadatas = None


def _bm25_search(query: str, k: int) -> List[Document]:

    if not BM25_AVAILABLE or _bm25 is None:
        return []

    tokenized_query = query.lower().split()
    scores = _bm25.get_scores(tokenized_query)

    ranked_idx = np.argsort(scores)[::-1][:k]

    docs = []
    for idx in ranked_idx:
        if scores[idx] <= 0:
            continue
        docs.append(Document(page_content=_bm25_texts[idx], metadata=_bm25_metadatas[idx]))

    return docs


# -------------------------------------------------------
# Metadata extraction (title / authors / abstract)
# -------------------------------------------------------

def _extract_title_by_font(file_path: str) -> Optional[str]:
    """
    The first line of page 1 is often a journal header, "Published by
    IEEE", or an arXiv ID - not the title. Instead, find the text
    rendered in the largest font on the page, which is reliably the
    title in the vast majority of paper layouts.
    """

    if fitz is None:
        return None

    try:
        pdf = fitz.open(file_path)
        page_dict = pdf[0].get_text("dict")
    except Exception:
        return None

    max_size = 0.0
    spans = []

    for block in page_dict.get("blocks", []):
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                text = span.get("text", "").strip()
                if not text:
                    continue
                size = span.get("size", 0)
                max_size = max(max_size, size)
                spans.append((size, text))

    if max_size <= 0:
        return None

    title_parts = [text for size, text in spans if size >= max_size - 0.5]
    title = " ".join(title_parts).strip()

    return title or None


def _extract_title_authors_abstract(documents: List[Document], file_path: str) -> Tuple[str, str, str]:

    if not documents:
        return "Unknown", "", ""

    first_page = documents[0].page_content

    title = _extract_title_by_font(file_path)

    lines = [line.strip() for line in first_page.split("\n") if line.strip()]

    if not title:
        title = lines[0] if lines else "Unknown"

    stop_markers = ("abstract", "index terms", "keywords", "introduction")
    ignore_markers = ("university", "department", "@", "arxiv", "received", "school of", "institute")

    authors = []
    for line in lines[1:12]:
        low = line.lower()
        if any(m in low for m in stop_markers):
            break
        if any(m in low for m in ignore_markers):
            continue
        authors.append(line)
    authors = " ".join(authors).strip()

    abstract = ""
    match = _ABSTRACT_RE.search(first_page)
    if match:
        abstract = match.group(1).strip()

    return title, authors, abstract


def _save_metadata_cache(title: str, authors: str, abstract: str):
    try:
        Path(VECTORSTORE_DIR).mkdir(parents=True, exist_ok=True)
        with open(METADATA_CACHE_PATH, "w", encoding="utf-8") as f:
            json.dump({"title": title, "authors": authors, "abstract": abstract}, f)
    except Exception:
        pass


def get_paper_metadata() -> dict:
    """
    Metadata-first lookup for title/authors/abstract. Reads from a
    small JSON cache written at indexing time (fast, no DB hit); falls
    back to scanning Chroma metadata only if the cache is missing.

    NOTE: assumes a single-paper-per-vectorstore workflow.
    """

    if METADATA_CACHE_PATH.exists():
        try:
            with open(METADATA_CACHE_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass

    db = get_vectorstore()

    try:
        result = db.get(include=["metadatas"], limit=50)
    except Exception:
        return {"title": "Unknown", "authors": "", "abstract": ""}

    for meta in result.get("metadatas", []) or []:
        if meta.get("title") and meta["title"] != "Unknown":
            data = {
                "title": meta.get("title", "Unknown"),
                "authors": meta.get("authors", ""),
                "abstract": meta.get("abstract", ""),
            }
            _save_metadata_cache(**data)
            return data

    return {"title": "Unknown", "authors": "", "abstract": ""}


def _metadata_only_answer(question: str) -> Optional[str]:
    """
    For a bare "what's the title / who are the authors / what's the
    abstract" question, answer straight from extracted metadata with
    no vector search and no LLM call at all - zero hallucination risk
    for the one class of question we can answer with total certainty.
    Only fires for short, single-topic questions; anything mixed with
    other section keywords still goes through the full report path.
    """

    q = question.lower().strip()

    field = None
    if re.search(r"\btitle\b", q):
        field = "title"
    elif re.search(r"\bauthors?\b", q):
        field = "authors"
    elif re.search(r"\babstract\b", q):
        field = "abstract"

    if not field:
        return None

    other_keywords = ("method", "result", "dataset", "conclusion", "future", "limitation", "experiment")
    if any(k in q for k in other_keywords) or len(q.split()) > 12:
        return None

    meta = get_paper_metadata()
    value = meta.get(field) or "Not found in the retrieved document."

    return f"**{field.capitalize()}:** {value}\n\n_(Answered directly from extracted document metadata - no LLM used.)_"


# -------------------------------------------------------
# OCR fallback for scanned pages
# -------------------------------------------------------

def _ocr_page(file_path: str, page_no: int) -> str:

    if not OCR_AVAILABLE or fitz is None:
        return ""

    try:
        pdf = fitz.open(file_path)
        page = pdf[page_no]
        pix = page.get_pixmap(dpi=200)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        return pytesseract.image_to_string(img)
    except Exception:
        return ""


# -------------------------------------------------------
# Section / reference-page detection
# -------------------------------------------------------

def _is_references_heading(text: str) -> bool:
    return bool(_REFERENCES_HEADING_RE.search(text))


def _citation_line_ratio(text: str) -> float:
    lines = [l for l in text.split("\n") if l.strip()]
    if not lines:
        return 0.0
    hits = 0
    for l in lines:
        stripped = l.strip()
        if _CITATION_LINE_RE.match(stripped) or re.search(r"\(\d{4}\)", l) or " et al" in l.lower():
            hits += 1
    return hits / len(lines)


def _detect_heading(text: str) -> Optional[str]:
    for line in text.split("\n")[:40]:
        match = _SECTION_HEADING_RE.match(line.strip())
        if match:
            return _SECTION_MAP.get(match.group(1).lower(), "body")
    return None


# -------------------------------------------------------
# PDF Processing
# -------------------------------------------------------

def process_pdf(file_path: str, reset_previous: bool = True):
    """
    Process and index a single PDF.

    reset_previous=True clears any previously indexed paper first,
    since this pipeline is built around answering questions about
    one uploaded paper at a time.
    """

    if reset_previous:
        clear_vectorstore()

    # ------------------------------------------------------------------
    # Load PDF
    # ------------------------------------------------------------------
    loader = PyMuPDFLoader(file_path)
    documents = loader.load()

    # ------------------------------------------------------------------
    # OCR fallback for scanned/image-only pages
    # ------------------------------------------------------------------
    for page_no, doc in enumerate(documents):
        doc.metadata["page"] = page_no

        if len(doc.page_content.split()) < 20:
            ocr_text = _ocr_page(file_path, page_no)

            if ocr_text.strip():
                doc.page_content = ocr_text
            else:
                print(
                    f"Page {page_no + 1} looks scanned/image-only "
                    f"(little extractable text). OCR unavailable."
                )

    # ------------------------------------------------------------------
    # Extract metadata
    # ------------------------------------------------------------------
    title, authors, abstract = _extract_title_authors_abstract(
        documents,
        file_path,
    )

    total_pages = len(documents)

    filtered_docs = []
    current_section = "body"
    in_reference_run = False

    # ------------------------------------------------------------------
    # Detect sections & remove References
    # ------------------------------------------------------------------
    for page_idx, doc in enumerate(documents):

        text = doc.page_content

        heading = _detect_heading(text)

        # Debug (remove later)
        print(f"Page {page_idx}: heading={heading}")

        if heading:
            current_section = heading

        doc.metadata["section"] = current_section

        # References should only start near the end
        if (
            page_idx >= total_pages * REFERENCES_CUTOFF_RATIO
            and heading == "references"
        ):
            print(f"Skipping references starting at page {page_idx}")
            in_reference_run = True
            continue

        # Continue skipping while pages are citation-heavy
        if in_reference_run:
            ratio = _citation_line_ratio(text)

            print(
                f"Page {page_idx}: citation ratio={ratio:.2f}"
            )

            if ratio > CITATION_LINE_RATIO_THRESHOLD:
                continue

            print(f"References ended at page {page_idx}")
            in_reference_run = False

        filtered_docs.append(doc)

    print(f"Indexed pages after filtering: {len(filtered_docs)} / {total_pages}")

    # ------------------------------------------------------------------
    # Parent Document Retriever
    # ------------------------------------------------------------------
    child_splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHILD_CHUNK_SIZE,
        chunk_overlap=CHILD_CHUNK_OVERLAP,
        separators=[
            "\n\n",
            "\n",
            ". ",
            " ",
            "",
        ],
    )

    all_chunks = []

    for page_doc in filtered_docs:

        parent_text = page_doc.page_content

        children = child_splitter.split_documents([page_doc])

        for child in children:
            child.metadata["parent_text"] = parent_text

        all_chunks.extend(children)

    # Remove tiny chunks except first page
    chunks = [
        c
        for c in all_chunks
        if len(c.page_content.split()) > 5
        or c.metadata.get("page", 0) == 0
    ]

    filename = Path(file_path).name

    for idx, chunk in enumerate(chunks):
        chunk.metadata["source"] = filename
        chunk.metadata["title"] = title
        chunk.metadata["authors"] = authors
        chunk.metadata["abstract"] = abstract
        chunk.metadata.setdefault("section", "body")
        chunk.metadata["chunk_id"] = f"{filename}#{idx}"

    print("=" * 80)
    print("NUMBER OF CHUNKS:", len(chunks))
    print("=" * 80)

    db = get_vectorstore()
    db.add_documents(chunks)

    print("=" * 80)
    print("COUNT AFTER ADD:", db._collection.count())
    print("=" * 80)

    _build_bm25_index(db)

    _save_metadata_cache(
        title=title,
        authors=authors,
        abstract=abstract,
    )

    print(
        f"Indexed {len(chunks)} child chunks "
        "(parent-page expansion enabled)"
    )

    return True

def _detect_heading(text: str) -> Optional[str]:
    """
    Detect the logical section represented by a page.
    """

    if _is_references_heading(text):
        return "references"

    for line in text.split("\n")[:40]:
        match = _SECTION_HEADING_RE.match(line.strip())

        if match:
            return _SECTION_MAP.get(
                match.group(1).lower(),
                "body",
            )

    return None

# -------------------------------------------------------
# Query Expansion
# -------------------------------------------------------

def expand_query(query: str) -> str:
    q = query.strip()
    q_lower = q.lower()

    for keyword, expansion in QUERY_EXPANSION_MAP.items():
        if keyword in q_lower:
            return f"{q} {expansion}"

    return q


# -------------------------------------------------------
# Deduplication
# -------------------------------------------------------

def _doc_key(doc: Document) -> str:
    raw = f"{doc.metadata.get('source')}|{doc.metadata.get('page')}|{doc.page_content}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


def remove_duplicates(documents: List[Document]) -> List[Document]:

    unique = []
    seen = set()

    for doc in documents:
        key = _doc_key(doc)
        if key not in seen:
            seen.add(key)
            unique.append(doc)

    return unique


def _remove_semantic_duplicates(docs: List[Document], threshold: float = SEMANTIC_DUP_THRESHOLD) -> List[Document]:
    """
    Exact-hash dedup only catches identical text. Two chunks can be
    near-duplicates (same info, slightly different chunk boundary)
    and both survive - this catches those via embedding cosine
    similarity. Skipped above SEMANTIC_DUP_MAX_CANDIDATES to avoid
    O(n^2) cost blowing up on large candidate pools.
    """

    if len(docs) <= 1 or len(docs) > SEMANTIC_DUP_MAX_CANDIDATES:
        return docs

    try:
        vectors = np.array(get_embedding_model().embed_documents([d.page_content for d in docs]))
    except Exception:
        return docs

    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms[norms == 0] = 1e-9
    normalized = vectors / norms

    kept_idx = []
    kept_vectors = []

    for i, vec in enumerate(normalized):
        is_dup = any(float(np.dot(vec, kv)) > threshold for kv in kept_vectors)
        if not is_dup:
            kept_idx.append(i)
            kept_vectors.append(vec)

    return [docs[i] for i in kept_idx]


# -------------------------------------------------------
# Candidate Gathering (similarity + MMR + BM25 + multi-query)
# -------------------------------------------------------

def _gather_candidates(db, query: str, search_filter: Optional[dict], include_multi_query: bool) -> List[Document]:

    expanded_query = expand_query(query)

    similarity_results = db.similarity_search_with_score(
        expanded_query, k=SIMILARITY_K, filter=search_filter
    )
    similarity_docs = [doc for doc, _ in similarity_results]

    mmr_docs = db.max_marginal_relevance_search(
        expanded_query, k=MMR_K, fetch_k=MMR_FETCH_K, filter=search_filter
    )

    bm25_docs = _bm25_search(expanded_query, k=BM25_K)

    # Only run the fixed full-paper-coverage sweep for generic
    # questions (no section keyword matched). A targeted question
    # like "what optimizer was used?" shouldn't also pull in title/
    # abstract/future-work chunks it doesn't need.
    multi_query_docs = []
    if include_multi_query:
        for mq in MULTI_QUERIES:
            multi_query_docs.extend(db.similarity_search(mq, k=MULTI_QUERY_K))

    return similarity_docs + mmr_docs + bm25_docs + multi_query_docs


# -------------------------------------------------------
# Reranking
# -------------------------------------------------------

def _select_by_top_margin(ranked, margin: float = RERANK_TOP_MARGIN, min_accept: float = RERANK_MIN_ACCEPT):
    """
    Keep everything within `margin` of the top score, instead of a
    mean-relative cutoff (unstable: a pile of irrelevant candidates
    drags the mean down and can let junk through). If even the top
    score is below min_accept, nothing here is actually relevant.
    """

    if not ranked:
        return []

    top_score = ranked[0][0]

    if top_score < min_accept:
        return []

    threshold = top_score - margin

    return [(s, d) for s, d in ranked if s >= threshold]


def rerank_documents(query: str, docs: List[Document]):
    """
    Returns a list of (score, doc) tuples, sorted best-first.
    """

    if not docs:
        return []

    pairs = [(query, doc.page_content) for doc in docs]
    scores = reranker.predict(pairs, batch_size=32)

    ranked = sorted(zip(scores, docs), key=lambda x: x[0], reverse=True)

    for score, doc in ranked[:20]:
        print(
            f"Rerank Score: {score:.3f} | page={doc.metadata.get('page')} "
            f"section={doc.metadata.get('section')} chunk_id={doc.metadata.get('chunk_id')}"
        )

    selected = _select_by_top_margin(ranked)

    if not selected and ranked:
        selected = [ranked[0]]

    return selected


# -------------------------------------------------------
# Hybrid Retrieval
# -------------------------------------------------------

def retrieve_context(query: str, k: int = DEFAULT_TOP_K) -> Tuple[str, list, float]:
    """
    Returns (context, sources, confidence).
    """

    db = get_vectorstore()

    q = query.lower()

    search_filter = None
    if "title" in q or "author" in q:
        search_filter = {"page": 0}
    elif "abstract" in q:
        search_filter = {"section": "abstract"}
    elif "method" in q:
        search_filter = {"section": "methodology"}
    elif "result" in q:
        search_filter = {"section": "results"}
    elif "conclusion" in q or "future work" in q:
        search_filter = {"section": "conclusion"}

    include_multi_query = search_filter is None

    candidates = _gather_candidates(db, query, search_filter, include_multi_query)
    candidates = remove_duplicates(candidates)
    candidates = _remove_semantic_duplicates(candidates)

    if not candidates and search_filter is not None:
        print("Filtered search returned nothing, retrying without filter")
        candidates = _gather_candidates(db, query, None, True)
        candidates = remove_duplicates(candidates)
        candidates = _remove_semantic_duplicates(candidates)

    if "title" in q:
        candidates = sorted(candidates, key=lambda d: d.metadata.get("page", 999))

    scored = rerank_documents(query, candidates)

    if not scored:
        return "", [], 0.0

    # Expand child chunks -> unique parent pages, keeping the best
    # child score seen for each parent.
    parent_map = {}
    for score, doc in scored:
        parent_text = doc.metadata.get("parent_text", doc.page_content)
        existing = parent_map.get(parent_text)
        if existing is None or score > existing["score"]:
            parent_map[parent_text] = {"score": float(score), "doc": doc}

    ranked_parents = sorted(parent_map.values(), key=lambda p: p["score"], reverse=True)

    total_words = sum(
        len(p["doc"].metadata.get("parent_text", p["doc"].page_content).split())
        for p in ranked_parents
    )

    # Context compression: if the assembled parent blocks would be too
    # large for the LLM to use effectively, keep only the strongest few
    # rather than sending everything and diluting attention.
    if total_words > MAX_CONTEXT_WORDS:
        ranked_parents = ranked_parents[:MAX_PARENT_BLOCKS_WHEN_COMPRESSED]
    else:
        ranked_parents = ranked_parents[:k]

    confidence = float(1 / (1 + np.exp(-np.mean([p["score"] for p in ranked_parents]))))

    # Reorder for narrative flow: LLM reads the paper in page order.
    ranked_parents = sorted(ranked_parents, key=lambda p: p["doc"].metadata.get("page", 999))

    print("\n" + "=" * 80)
    print("TOP RETRIEVED PARENT BLOCKS")
    print("=" * 80)
    for p in ranked_parents:
        doc = p["doc"]
        print(
            f"chunk_id={doc.metadata.get('chunk_id')} page={doc.metadata.get('page')} "
            f"section={doc.metadata.get('section')} score={p['score']:.3f}"
        )

    context_parts = []
    sources = []

    for p in ranked_parents:

        doc = p["doc"]
        parent_text = doc.metadata.get("parent_text", doc.page_content)
        source = Path(doc.metadata.get("source", "Unknown")).name
        # PyMuPDF pages are 0-indexed; users think in 1-indexed pages.
        page_display = int(doc.metadata.get("page", 0)) + 1
        section = doc.metadata.get("section", "body")
        chunk_id = doc.metadata.get("chunk_id", "N/A")

        context_parts.append(
            f"<Page {page_display}>\n"
            f"<Section: {section}>\n"
            f"<ChunkID: {chunk_id}>\n"
            f"{parent_text}\n"
            f"</Page {page_display}>"
        )

        sources.append({
            "source": source,
            "page": page_display,
            "chunk_id": chunk_id,
            "content": parent_text,
        })

    context = "\n\n".join(context_parts)
    print("=" * 80)
    print("Context length:", len(context))
    print("Sources:", len(sources))
    print("Confidence:", confidence)
    print("=" * 80)

    return context, sources, confidence


# -------------------------------------------------------
# RAG Question Answering
# -------------------------------------------------------

def answer_question(question: str):

    try:

        direct = _metadata_only_answer(question)
        if direct:
            return {"answer": direct, "sources": [], "confidence": 1.0}

        context, sources, confidence = retrieve_context(question, k=DEFAULT_TOP_K)

        print("=" * 100)
        print("Retrieved Context Length:", len(context))
        print("=" * 100)
        print(context[:5000])

        if not context:
            return {
                "answer": "No relevant information found in the uploaded document.",
                "sources": [],
                "confidence": 0.0,
            }

        metadata = get_paper_metadata()

        metadata_block = f"""### KNOWN PAPER METADATA (extracted directly, treat as authoritative)

Title   : {metadata.get('title', 'Unknown')}
Authors : {metadata.get('authors', 'Unknown')}
Abstract: {metadata.get('abstract', 'Not extracted')}
"""

        prompt = f"""
You are an expert AI Research Assistant.

You MUST answer ONLY from the retrieved document context and the
known paper metadata below.

---------------------------------------------------------
STRICT RULES
---------------------------------------------------------

1. NEVER use external knowledge.

2. NEVER guess.

3. NEVER infer missing facts.

4. NEVER fabricate:
   - Title
   - Authors
   - Dataset
   - Results
   - Accuracy
   - Conclusions

5. Every statement MUST come from the retrieved context or the
   known paper metadata.

6. Before concluding that something is missing, check ALL retrieved
   chunks below AND the known paper metadata block. Only if it is
   genuinely absent from both, write exactly:

"Not found in the retrieved document."

7. If two retrieved chunks disagree, mention the inconsistency.

8. At the end of every section include:

(Source: Page X, Chunk Y)

using the page numbers and chunk IDs provided.

---------------------------------------------------------
PROCESS (follow in order)
---------------------------------------------------------

Step 1 - Scan every retrieved chunk and the metadata block; note
         which facts are actually present.
Step 2 - Group the facts you found by section (objective, methods,
         dataset, results, etc.).
Step 3 - Write the report below using only grouped, verified facts.
Step 4 - For any section with no verified facts, write
         "Not found in the retrieved document." - do not skip it.

---------------------------------------------------------
QUESTION
---------------------------------------------------------

{question}

---------------------------------------------------------
{metadata_block}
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

        return {"answer": answer, "sources": sources, "confidence": round(confidence, 3)}

    except Exception as e:
        return {"answer": f"Error: {str(e)}", "sources": [], "confidence": 0.0}