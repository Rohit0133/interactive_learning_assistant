from backend.faiss_store import FaissStore
import os
from glob import glob

base = os.path.dirname(os.path.abspath(__file__))
sample_dir = os.path.join(base, "..", "sample_docs")
texts = []
for p in glob(os.path.join(sample_dir, "*.txt")):
    with open(p, "r", encoding="utf-8") as f:
        texts.append(f.read())
fs = FaissStore()
fs.build_from_texts(texts)
print("Built FAISS index from sample_docs.")

