import ast
import math
import os
import re
import zlib
from contextlib import asynccontextmanager

import chromadb
from chromadb.config import Settings
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

# Day 32: a small web API around the RAG pipeline from Days 28-30.
#   GET  /health  -> {"status": "ok"}
#   POST /ask     -> {"answer": "...", "citations": [...]}
#
# It CALLS the existing RAG code; it doesn't rewrite it. The day files are scripts (importing
# day30.py would rebuild ./chroma_db, run its evals and exit), so day30.py's own
# `load_definitions` -- which reads chosen functions out of a file WITHOUT running it -- is used
# to borrow them:
#   from day28.py: split_into_chunks (same ~500/~50 chunking)
#   from day29.py: stub_embed, retrieve, stub_answer, call_llm, validate (the STUB pipeline)
# Day 30's own retrieve() uses the real embedding model; the API uses the stub by default, as asked.
#
# Limits: answers come only from the 3 synthetic documents in docs/; the stub embedding matches
# exact words only; with no LLM_API_KEY in .env nothing is sent anywhere. If a key is ever added,
# call_llm() makes a real, billed call and sends the retrieved chunks to the provider.

docs_folder = "docs"
doc_names = ["boston_offer.md", "burlington_offer.md", "cleveland_offer.md"]
collection_name = "contract_docs"


#1 example Day 32: borrow day30.py's loader, then use it to borrow the RAG functions.
def borrow_loader(file_name):
    with open(file_name, "r") as file:
        tree = ast.parse(file.read())
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "load_definitions")
    namespace = {"ast": ast, "re": re, "math": math, "zlib": zlib, "sys": __import__("sys")}
    exec(compile(ast.Module(body=[node], type_ignores=[]), file_name, "exec"), namespace)
    return namespace["load_definitions"]


load_definitions = borrow_loader("day30.py")
day28 = load_definitions("day28.py", ["chunk_size", "chunk_overlap", "split_into_chunks"])
rag = load_definitions("day29.py", [
    # retrieval (stub embedding)
    "dimensions", "stop_words", "key_words", "stub_embed", "top_k", "min_coverage", "retrieve",
    # answering (stub first; real call only if LLM_API_KEY is in .env) and checking
    "env_name", "model_name", "timeout_seconds", "dont_know", "label", "build_prompt",
    "read_env_key", "stub_answer", "call_llm", "citation_pattern", "number_pattern", "anchor",
    "money", "validate"])


#2 example Day 32: at startup, rebuild the collection from docs/ -- IN MEMORY only.
# chromadb.EphemeralClient never reads or writes ./chroma_db, so a saved (or stale, or Day 30
# real-embedding) folder can't change the answers, and the API can't change it either.
def build_collection():
    client = chromadb.EphemeralClient(settings=Settings(anonymized_telemetry=False))
    collection = client.get_or_create_collection(
        name=collection_name, embedding_function=None, configuration={"hnsw": {"space": "cosine"}})
    if collection.count():  # a reload in the same process: start clean, never add twice
        client.delete_collection(collection_name)
        collection = client.create_collection(
            name=collection_name, embedding_function=None, configuration={"hnsw": {"space": "cosine"}})
    ids, texts, metadatas = [], [], []
    for name in doc_names:
        with open(os.path.join(docs_folder, name), "r") as file:
            text = file.read()
        if f"${rag['anchor'][name]:,.2f}" not in text:  # each doc must still hold its anchor total
            raise RuntimeError(f"{name} no longer contains its anchor weekly total")
        for index, piece in enumerate(day28["split_into_chunks"](text)):
            ids.append(f"{name}#{index}")
            texts.append(piece)
            metadatas.append({"source": name, "chunk_index": index})
    collection.add(ids=ids, documents=texts, metadatas=metadatas,
                   embeddings=[rag["stub_embed"](text) for text in texts])
    rag["collection"] = collection  # day29's retrieve() looks up a global named `collection`
    return collection


@asynccontextmanager
async def lifespan(app):
    collection = build_collection()
    print(f"api: built '{collection_name}' in memory from {len(doc_names)} docs -> {collection.count()} chunks")
    yield


app = FastAPI(title="Contract offers Q&A (synthetic docs)", lifespan=lifespan)


#3 example Day 32: request and response shapes. FastAPI checks the request against Question
# and answers 422 on its own if "question" is missing, not text, or longer than 1,000 characters.
class Question(BaseModel):
    question: str = Field(max_length=1000)


class Citation(BaseModel):
    source: str
    chunk: int


class Answer(BaseModel):
    answer: str
    citations: list[Citation]


@app.get("/health")
def health():
    return {"status": "ok"}


#4 example Day 32: /ask runs the Day 29 steps in order -- retrieve, answer (or "I don't know"),
# validate -- and only returns an answer that passed every check.
@app.post("/ask", response_model=Answer)
def ask(body: Question):
    chunks, confident = rag["retrieve"](body.question)
    if not confident:
        return {"answer": rag["dont_know"], "citations": []}  # no guessed number, no citation
    answer, source = rag["call_llm"](body.question, chunks)
    problems = rag["validate"](answer, chunks, confident)
    if problems:
        # never pass on an answer that failed a check (wrong number, unretrieved citation, ...)
        raise HTTPException(status_code=502, detail={"error": "answer failed validation",
                                                     "answered_by": source, "problems": problems})
    citations = []
    for file_name, number in rag["citation_pattern"].findall(answer):
        citation = {"source": file_name, "chunk": int(number)}
        if citation not in citations:
            citations.append(citation)
    return {"answer": answer, "citations": citations}
