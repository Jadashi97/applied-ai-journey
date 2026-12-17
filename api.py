from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

import day31  # the RAG pipeline; importing it builds nothing and runs no evals

# Day 32 web API, wired to the Day 31 retriever (Day 31 close-out).
#   GET  /health  -> {"status": "ok"}
#   POST /ask     -> {"answer": "...", "citations": [...]}
#
# The retrieve-and-answer seam is ONE call: day31.answer_question(question). It retrieves with
# the real local embedding model (top 5, re-ranked by word overlap), answers from the top 3
# chunks (Day 29's stub answer with no key) or says "I don't know", and runs Day 29's checker.
# This file adds only the web layer: request checks, the 502 refusal and the response shape.
#
# Limits: answers come only from the 3 synthetic documents in docs/. The embedding model runs
# on this machine (downloaded once from Chroma's model host, ~80 MB); no question or document
# text is sent anywhere. With no LLM_API_KEY in .env there is no model call and no cost; if a
# key is ever added, call_llm() makes a real, billed call and sends the retrieved chunks.


#1 example Day 32/31: at startup, rebuild the collection from docs/ -- IN MEMORY only
# (day31.build_collection uses chromadb.EphemeralClient: it never reads or writes ./chroma_db).
@asynccontextmanager
async def lifespan(app):
    collection = day31.build_collection()
    print(f"api: built '{day31.collection_name}' in memory from {len(day31.doc_names)} docs "
          f"-> {collection.count()} chunks (retriever: {day31.model_label})")
    yield


app = FastAPI(title="Contract offers Q&A (synthetic docs)", lifespan=lifespan)


#2 example Day 32: request and response shapes. FastAPI checks the request against Question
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


#3 example Day 32/31: /ask calls the seam and only returns an answer that passed every check.
@app.post("/ask", response_model=Answer)
def ask(body: Question):
    result = day31.answer_question(body.question)
    if result["problems"]:
        # never pass on an answer that failed a check (wrong number, unretrieved citation, ...)
        raise HTTPException(status_code=502, detail={"error": "answer failed validation",
                                                     "answered_by": result["answered_by"],
                                                     "problems": result["problems"]})
    return {"answer": result["answer"], "citations": result["citations"]}
