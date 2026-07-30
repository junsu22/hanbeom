"""hanbeom 청크 삭제 스크립트"""
import os
from pathlib import Path

import chromadb

client = chromadb.PersistentClient(path="./chroma_data")
col = client.get_collection("knowledge")

results = col.get(where={"company_code": "hanbeom"})
ids = results.get("ids", [])
print(f"삭제 대상: {len(ids)}청크")

if ids:
    col.delete(ids=ids)
    print("삭제 완료")

bm25_path = Path("./chroma_data/bm25_cache/hanbeom.json")
if bm25_path.exists():
    os.remove(bm25_path)
    print("BM25 캐시 삭제 완료")

after = col.get(where={"company_code": "hanbeom"})
remaining = len(after.get("ids", []))
print(f"남은 hanbeom 청크: {remaining}")
