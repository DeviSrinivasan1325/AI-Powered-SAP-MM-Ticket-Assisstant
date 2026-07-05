"""
Build and manage the FAISS vector store for SAP MM knowledge retrieval.
"""

import os
import pickle
import pandas as pd
from pathlib import Path

DATA_DIR = Path(__file__).parent.parent / "data"
STORE_PATH = DATA_DIR / "faiss_store.pkl"


def load_documents():
    docs = []
    kb_path = DATA_DIR / "knowledge_base.csv"
    if kb_path.exists():
        kb_df = pd.read_csv(kb_path)
        for _, row in kb_df.iterrows():
            text = f"[KB ARTICLE] Category: {row['category']}\nTitle: {row['title']}\nContent: {row['content']}"
            docs.append({
                "text": text,
                "source": "knowledge_base",
                "article_id": str(row["article_id"]),
                "category": str(row["category"]),
                "title": str(row["title"]),
            })

    tickets_path = DATA_DIR / "historical_tickets.csv"
    if tickets_path.exists():
        tickets_df = pd.read_csv(tickets_path)
        for _, row in tickets_df.iterrows():
            text = (
                f"[HISTORICAL TICKET] ID: {row['ticket_id']}\n"
                f"Category: {row['category']} | Subcategory: {row['subcategory']}\n"
                f"Issue: {row['description']}\n"
                f"Resolution: {row['resolution']}"
            )
            docs.append({
                "text": text,
                "source": "historical_tickets",
                "ticket_id": str(row["ticket_id"]),
                "category": str(row["category"]),
                "subcategory": str(row["subcategory"]),
                "description": str(row["description"]),
                "resolution": str(row["resolution"]),
            })
    return docs


def build_vector_store():
    try:
        from langchain_community.vectorstores import FAISS
        from langchain_community.embeddings import HuggingFaceEmbeddings
        from langchain_core.documents import Document
    except ImportError as e:
        print(f"Import error: {e}")
        return None

    print("Loading documents...")
    raw_docs = load_documents()
    print(f"Loaded {len(raw_docs)} documents.")

    lc_docs = [
        Document(
            page_content=d["text"],
            metadata={k: v for k, v in d.items() if k != "text"}
        )
        for d in raw_docs
    ]

    print("Loading embedding model...")
    embeddings = HuggingFaceEmbeddings(
        model_name="all-MiniLM-L6-v2",
        model_kwargs={"device": "cpu"},
    )

    print("Building FAISS index...")
    vector_store = FAISS.from_documents(lc_docs, embeddings)

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(STORE_PATH, "wb") as f:
        pickle.dump(vector_store, f)

    print(f"Vector store saved to {STORE_PATH}")
    return vector_store


def load_vector_store():
    if STORE_PATH.exists():
        try:
            with open(STORE_PATH, "rb") as f:
                return pickle.load(f)
        except Exception:
            pass
    return build_vector_store()


if __name__ == "__main__":
    build_vector_store()
