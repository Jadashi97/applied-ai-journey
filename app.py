import requests
import streamlit as st

# Day 33: a small web page in front of the Day 32 API.
# Every answer comes THROUGH the API (POST /ask); this file never touches the RAG code, the
# documents or Chroma. Start the API first:  uvicorn api:app --reload
# Then:                                      streamlit run app.py
#
# Limits: answers only from the 3 synthetic offer documents; the stub search matches exact words.

api_url = "http://127.0.0.1:8000/ask"
timeout_seconds = 30
start_command = "uvicorn api:app --reload"

st.title("Contract offers Q&A")
st.caption("Answers come only from 3 synthetic offer documents, with the chunk each fact came from.")

#1 example Day 33: the question box and the Ask button.
question = st.text_input("Your question", placeholder="Which city pays $3,900.00?")
asked = st.button("Ask")

#2 example Day 33: send the question to the API and show what comes back.
if asked:
    try:
        response = requests.post(api_url, json={"question": question}, timeout=timeout_seconds)
    except requests.exceptions.ConnectionError:
        # the API isn't running (or not on port 8000) -- a clear next step, not a traceback
        st.warning(f"The Q&A API isn't running. Start it in another terminal with "
                   f"`{start_command}`, then press Ask again.")
        st.stop()
    except requests.exceptions.Timeout:
        st.warning(f"The API didn't answer within {timeout_seconds} seconds. Try again.")
        st.stop()

    if response.status_code == 422:
        # the API rejected the request itself, e.g. a question over 1,000 characters
        st.warning("The API couldn't accept that question (it must be text, up to 1,000 characters).")
    elif response.status_code == 502:
        # the API refused an answer that failed its checks -- show that, never a bad answer
        st.warning("The API found a problem with the answer it produced, so it didn't return one.")
    elif response.status_code != 200:
        st.warning(f"The API answered with status {response.status_code}. Check the terminal running the API.")
    else:
        result = response.json()
        # shown as plain text in every case -- "I don't know — not in the documents" is a
        # normal, honest answer, not an error
        st.write(result["answer"])
        #3 example Day 33: the citations underneath, one per line. An answer without
        # citations (like "I don't know") simply shows none.
        if result["citations"]:
            st.markdown("**Citations**")
            st.text("\n".join(f"{c['source']}, chunk {c['chunk']}" for c in result["citations"]))
