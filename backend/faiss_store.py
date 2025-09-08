import os, pickle
from typing import List
from sentence_transformers import SentenceTransformer
import numpy as np
import faiss

MODEL_NAME = os.environ.get("SENT_EMBED_MODEL","all-MiniLM-L6-v2")

class FaissStore:
    def __init__(self, dim:int=384, index_path:str="backend/faiss.index", meta_path:str="backend/faiss_meta.pkl"):
        self.dim = dim
        self.index_path = index_path
        self.meta_path = meta_path
        self.model = SentenceTransformer(MODEL_NAME)
        self.index = None
        self.meta = []

    def build_from_texts(self, texts:List[str]):
        embs = self.model.encode(texts, show_progress_bar=False, convert_to_numpy=True)
        # build FAISS index
        self.index = faiss.IndexFlatL2(embs.shape[1])
        self.index.add(embs)
        self.meta = texts
        # save
        faiss.write_index(self.index, self.index_path)
        with open(self.meta_path, "wb") as f:
            pickle.dump(self.meta, f)

    def load(self):
        if os.path.exists(self.index_path) and os.path.exists(self.meta_path):
            self.index = faiss.read_index(self.index_path)
            import pickle
            with open(self.meta_path, "rb") as f:
                self.meta = pickle.load(f)
            return True
        return False

    def query(self, q:str, top_k:int=3):
        q_emb = self.model.encode([q], show_progress_bar=False, convert_to_numpy=True)
        D, I = self.index.search(q_emb, top_k)
        results = []
        for idx in I[0]:
            results.append(self.meta[idx])
        return results
