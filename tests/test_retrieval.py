from services.rag_service import get_vectorstore

db = get_vectorstore()

docs = db.similarity_search(
    "What is the title of this paper?",
    k=5
)

print("Retrieved:", len(docs))

for i, doc in enumerate(docs):
    print("=" * 80)
    print(i + 1)
    print(doc.metadata)
    print(doc.page_content[:500])