import ast
import json
import math
import re
import sys
import zlib

import chromadb
from chromadb.config import Settings
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

# Day 31: RAG close-out. Day 30's real embedding model scored 1/3 (retrieval) and 3/5 (Q&A),
# because it barely tells "$3,900.00" from "$3,412.00" in otherwise identical sentences.
# Diagnosis (real_embeddings_eval.json): in both misses the RIGHT chunk was 2nd or 3rd, and it
# was the only chunk holding the asked number -- word overlap 67% vs 33% for the wrong top-1.
#
# ONE fix: let the real model shortlist the top 5 chunks, then re-rank that shortlist by word
# overlap with the question (Day 28's key words) and take the top 1. Nothing else changes:
# same docs, chunking, confidence rule, answerer and answer checker (borrowed from day28/day29).
#
# This file can be imported (api.py does): the evals only run under `if __name__ == "__main__":`,
# Python's way of saying "only when this file is run directly, not when it's imported".
#
# Limits: the model runs locally (free, no key; downloaded once, ~80 MB); synthetic docs only;
# the re-rank leans on exact words again, so a question in different words can still miss.

docs_folder = "docs"
doc_names = ["boston_offer.md", "burlington_offer.md", "cleveland_offer.md"]
collection_name = "contract_docs"
output_name = "rag_closeout_eval.json"
shortlist_size = 5      # how many chunks the real model hands to the re-rank
model_label = "all-MiniLM-L6-v2 (local) shortlist of 5, re-ranked by word overlap"


#1 example Day 31: borrow day30.py's loader, then the exact Day 28/29 pieces (no copies).
def borrow_loader(file_name):
    with open(file_name, "r") as file:
        tree = ast.parse(file.read())
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "load_definitions")
    namespace = {"ast": ast, "re": re, "math": math, "zlib": zlib, "sys": sys}
    exec(compile(ast.Module(body=[node], type_ignores=[]), file_name, "exec"), namespace)
    return namespace["load_definitions"]


load_definitions = borrow_loader("day30.py")
day28 = load_definitions("day28.py", ["chunk_size", "chunk_overlap", "split_into_chunks"])
day29 = load_definitions("day29.py", [
    "stop_words", "key_words", "top_k", "min_coverage", "dont_know", "label", "money", "validate",
    "citation_pattern", "number_pattern", "anchor", "anchor_grand_total",
    "env_name", "model_name", "timeout_seconds", "build_prompt", "read_env_key", "stub_answer", "call_llm"])
key_words, label, dont_know = day29["key_words"], day29["label"], day29["dont_know"]
top_k, min_coverage, anchor = day29["top_k"], day29["min_coverage"], day29["anchor"]
citation_pattern = day29["citation_pattern"]

collection = None  # set by build_collection()


#2 example Day 31: build the collection in memory with the real model (never ./chroma_db).
def build_collection():
    global collection
    client = chromadb.EphemeralClient(settings=Settings(anonymized_telemetry=False))
    if collection_name in [c.name for c in client.list_collections()]:
        client.delete_collection(collection_name)  # rebuilt from scratch, never added to twice
    collection = client.create_collection(name=collection_name, embedding_function=DefaultEmbeddingFunction(),
                                          configuration={"hnsw": {"space": "cosine"}})
    ids, texts, metadatas = [], [], []
    for name in doc_names:
        with open(f"{docs_folder}/{name}", "r") as file:
            text = file.read()
        if f"${anchor[name]:,.2f}" not in text:
            raise RuntimeError(f"{name} no longer contains its anchor weekly total")
        for index, piece in enumerate(day28["split_into_chunks"](text)):
            ids.append(f"{name}#{index}")
            texts.append(piece)
            metadatas.append({"source": name, "chunk_index": index})
    collection.add(ids=ids, documents=texts, metadatas=metadatas)  # the model embeds each chunk
    return collection


#3 example Day 31: THE fix. The real model shortlists 5; the shortlist is re-ranked by word
# overlap (most key words of the question first), real similarity only breaking ties.
def rank_candidates(question):
    asked = key_words(question)
    result = collection.query(query_texts=[question], n_results=min(shortlist_size, collection.count()),
                              include=["documents", "metadatas", "distances"])
    shortlist = []
    for text, metadata, distance in zip(result["documents"][0], result["metadatas"][0], result["distances"][0]):
        shortlist.append({"source": metadata["source"], "chunk": metadata["chunk_index"], "text": text,
                          "similarity": round(1 - distance, 4),
                          "coverage": round(len(asked & key_words(text)) / len(asked), 4) if asked else 0.0})
    by_model = sorted(shortlist, key=lambda c: (-c["similarity"], c["source"], c["chunk"]))
    reranked = sorted(shortlist, key=lambda c: (-c["coverage"], -c["similarity"], c["source"], c["chunk"]))
    return by_model, reranked


def retrieve(question):
    # same shape as day29's retrieve(): (top 3 chunks, confident?) -- so api.py can swap it in
    if not key_words(question):  # empty or filler only: nothing to search for
        return [], False
    _, reranked = rank_candidates(question)
    chunks = [c for c in reranked if c["similarity"] > 0][:top_k]
    if not chunks or chunks[0]["coverage"] < min_coverage:
        return chunks, False
    # Day 38 fix: a name in the question (Denver, Miami) must be in the top chunk's document.
    # Word overlap alone let "hourly rate in Miami" match Cleveland's "hourly rate" sentence.
    return chunks, not names_missing(question, chunks[0]["source"])


def names_missing(question, source):
    # A "name" = a capitalized word that doesn't start a sentence ("What", "You" are skipped).
    names = []
    for sentence in re.split(r"(?<=[.!?:])\s+", question.strip()):
        names += [w for w in re.findall(r"[A-Za-z]+", sentence)[1:] if w[0].isupper() and len(w) > 1]
    # Day 39 fix: a lowercase name has no capital to spot ("in denver"), so the word right
    # after in/at/near/from also counts as a place. Compared ignoring case.
    names += re.findall(r"\b(?:in|at|near|from)\s+([a-z]+)", question.lower())
    with open(f"{docs_folder}/{source}") as doc_file:
        doc_words = set(re.findall(r"[a-z]+", doc_file.read().lower()))
    return [name for name in names if name.lower() not in doc_words]


#4 example Day 31: the retrieve-and-answer seam api.py calls: retrieve -> answer (or
# "I don't know") -> Day 29's checker. Returns the problems too; the caller must not show an
# answer that has any.
def answer_question(question):
    chunks, confident = retrieve(question)
    if not confident:
        answer, source = dont_know, "rule"  # no guessed number, no citation, no model call
    else:
        answer, source = day29["call_llm"](question, chunks)
    problems = day29["validate"](answer, chunks, confident)
    citations = []
    for file_name, number in citation_pattern.findall(answer or ""):
        citation = {"source": file_name, "chunk": int(number)}
        if citation not in citations:
            citations.append(citation)
    return {"answer": answer, "citations": citations, "problems": problems, "answered_by": source,
            "retrieved": [label(c) for c in chunks]}


#5 example Day 31: the evals -- only when this file is run directly.
if __name__ == "__main__":
    build_collection()
    print(f"built '{collection_name}' in memory with the real model: {collection.count()} chunks")

    with open("real_embeddings_eval.json") as file:
        day30 = json.load(file)
    day30_retrieval = {c["question"]: c for c in day30["retrieval"]["cases"]}
    day30_qa = {c["question"]: c for c in day30["qa"]["cases"]}

    print("\n=== retrieval eval (Day 28 questions): top-1 from the correct document, confident")
    retrieval_rows = []
    for question, expected in [("Which city pays $3,900.00?", "boston_offer.md"),
                               ("Which city pays $3,412.00?", "burlington_offer.md"),
                               ("Which city pays $3,123.08?", "cleveland_offer.md")]:
        by_model, reranked = rank_candidates(question)
        chunks, confident = retrieve(question)
        top = chunks[0] if chunks else None
        passed = bool(top) and confident and top["source"] == expected
        before = day30_retrieval[question]
        retrieval_rows.append({
            "question": question, "expected_source": expected, "passed": passed,
            "day31_top1": label(top) if top else None, "day31_coverage": top and top["coverage"],
            "day30_top1": before["real"]["top1"], "day30_passed": before["passed"],
            "shortlist_by_model": [f"{label(c)} sim {c['similarity']:.3f} words {c['coverage']:.0%}" for c in by_model],
            "after_rerank": [f"{label(c)} words {c['coverage']:.0%} sim {c['similarity']:.3f}" for c in reranked]})
        print(f"  {'PASS' if passed else 'FAIL'}  {question} -> {label(top) if top else 'nothing'} "
              f"(model's top-1 was {label(by_model[0])}; Day 30: {'PASS' if before['passed'] else 'FAIL'})")
    retrieval_score = sum(r["passed"] for r in retrieval_rows)
    print(f"retrieval eval: {retrieval_score}/3  (Day 30 real model: {day30['retrieval']['score']})")

    print("\n=== Q&A eval (Day 29 questions, Day 29 answerer and checker)")
    qa_rows = []
    for question, expected in [("Which city pays $3,900.00?", {"amount": 3900.00, "source": "boston_offer.md"}),
                               ("Which city pays $3,412.00?", {"amount": 3412.00, "source": "burlington_offer.md"}),
                               ("Which city pays $3,123.08?", {"amount": 3123.08, "source": "cleveland_offer.md"}),
                               ("Which offer pays a completion bonus, and how much is it?",
                                {"amount": 1000.00, "source": "burlington_offer.md"}),
                               ("What is the signing bonus in Miami?", {"dont_know": True})]:
        result = answer_question(question)
        answer = None if result["problems"] else result["answer"]  # rejected answers aren't kept
        if expected.get("dont_know"):
            passed = answer == dont_know and not result["citations"]
        else:
            cited = {c["source"] for c in result["citations"]}
            passed = (answer not in (None, dont_know) and expected["source"] in cited
                      and expected["amount"] in day29["money"](citation_pattern.sub("", answer)))
        qa_rows.append({"question": question, "expected": expected, "passed": passed, "answer": answer,
                        "citations": result["citations"], "answered_by": result["answered_by"],
                        "rejected_because": result["problems"], "retrieved": result["retrieved"],
                        "day30_passed": day30_qa[question]["passed"]})
        print(f"  {'PASS' if passed else 'FAIL'}  {question}\n        {answer}")
    qa_score = sum(r["passed"] for r in qa_rows)
    city_totals = [v for r in qa_rows[:3] if r["passed"]
                   for v in day29["money"](citation_pattern.sub("", r["answer"])) if v >= 1000]
    grand_total = round(sum(city_totals), 2)
    print(f"Q&A eval: {qa_score}/5  (Day 30 real model: {day30['qa']['score']}) | "
          f"grand total from answers ${grand_total:,.2f}")

    #6 example Day 31: findings -- including the known weakness the fix does NOT address.
    findings = []
    for row in retrieval_rows:
        if row["passed"] and not row["day30_passed"]:
            findings.append(f"FIXED (retrieval): '{row['question']}' -- model's top-1 {row['day30_top1']} "
                            f"re-ranked to {row['day31_top1']} (word overlap {row['day31_coverage']:.0%})")
        elif not row["passed"]:
            findings.append(f"STILL FAILING (retrieval): '{row['question']}' -> {row['day31_top1']}")
    for row in qa_rows:
        if row["passed"] != row["day30_passed"]:
            findings.append(f"{'FIXED' if row['passed'] else 'WORSE'} (Q&A): '{row['question']}'")
    wrong = [r["question"] for r in qa_rows if not r["passed"] and r["answer"] not in (None, dont_know)]
    findings.append(f"safety: {len(wrong)} wrong answer(s) given" + (f": {wrong}" if wrong else ""))
    probes = []
    for probe in ["What is the completion bonus in Miami?", "What is the hourly rate in Miami?",
                  "What is the weekly total in denver?"]:  # Day 39: lowercase name
        result = answer_question(probe)
        confident_wrong = result["answer"] != dont_know  # neither Miami nor Denver is in any document
        probes.append({"question": probe, "answer": result["answer"], "citations": result["citations"],
                       "confident_wrong_answer": confident_wrong})
        findings.append(f"{'NOT FIXED' if confident_wrong else 'FIXED (name check, Days 38–39)'}: '{probe}' -> "
                        + (f"a confident answer from {result['citations']} although that city is in no document"
                           if confident_wrong else "'I don't know'"))
    print("\n=== findings")
    for finding in findings:
        print(f"  - {finding}")

    with open(output_name, "w") as file:  # no timestamp: an unchanged result gives an identical file
        json.dump({"retriever": model_label, "the_one_fix": "real-model top 5 -> re-rank by word overlap -> top 1",
                   "unchanged_from_day28_29": "docs, chunking, top_k 3, confidence rule, answerer, checker",
                   "retrieval": {"score": f"{retrieval_score}/3", "passed": retrieval_score, "total": 3,
                                 "day30_score": day30["retrieval"]["score"], "cases": retrieval_rows},
                   "qa": {"score": f"{qa_score}/5", "passed": qa_score, "total": 5,
                          "day30_score": day30["qa"]["score"], "grand_total_from_answers": grand_total,
                          "cases": qa_rows},
                   "probes_not_in_targets": probes, "findings": findings}, file, indent=2, ensure_ascii=False)
        file.write("\n")
    print(f"\nsaved {output_name}")

    if retrieval_score != 3 or qa_score != 5 or grand_total != day29["anchor_grand_total"]:
        print("exit code: 1 (a target was missed -- see findings)")
        sys.exit(1)
    print("exit code: 0 (all targets met)")
