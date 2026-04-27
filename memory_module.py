import os
import chromadb
from chromadb.utils import embedding_functions
import config

class AchillesMemory:
    def __init__(self):
        self.client = chromadb.PersistentClient(path=config.DB_PATH)
        # Используем стандартную функцию эмбеддингов (или можно настроить Ollama)
        self.emb_fn = embedding_functions.DefaultEmbeddingFunction()
        self.collection = self.client.get_or_create_collection(
            name="achilles_memories",
            embedding_function=self.emb_fn
        )

    def add_event(self, user_name, text, role):
        """Запоминаем факт из беседы."""
        doc = f"{user_name} ({role}): {text}"
        doc_id = f"id_{os.urandom(4).hex()}"
        self.collection.add(
            documents=[doc],
            metadatas=[{"user": user_name, "role": role}],
            ids=[doc_id]
        )

    def search_memories(self, query, n=3):
        """Ищем похожие события в прошлом."""
        results = self.collection.query(
            query_texts=[query],
            n_results=n
        )
        return "\n".join(results['documents'][0]) if results['documents'] else ""