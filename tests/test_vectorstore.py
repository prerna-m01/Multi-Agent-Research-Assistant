from services.rag_service import get_vectorstore

db = get_vectorstore()

print("Collection count:", db._collection.count())