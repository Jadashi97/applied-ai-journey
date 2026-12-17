import os

import requests
import streamlit as st

# Day 33: a small web page in front of the Day 32 API. Day 36: it can also point at the
# deployed API (Render) instead of the one on this computer.
# Every answer comes THROUGH the API (POST /ask); this file never touches the RAG code, the
# documents or Chroma. Locally: start the API first (uvicorn api:app --reload), then
# streamlit run app.py.
#
# Limits: answers only from the 3 synthetic offer documents; exact-word re-ranking (Day 31).

local_api_url = "http://127.0.0.1:8000/ask"
start_command = "uvicorn api:app --reload"
# 90 s, not 30: a free Render service sleeps after 15 minutes idle and takes about a minute to wake
timeout_seconds = 90


#1 example Day 36: where is the API? Streamlit Community Cloud's secret API_URL first, then an
# API_URL environment variable, else this computer. API_URL is an address, not a password,
# but Streamlit's secrets box is where Community Cloud takes settings.
def find_api_url():
    try:
        if "API_URL" in st.secrets:
            return st.secrets["API_URL"]
    except Exception:  # no secrets file at all (normal when running locally)
        pass
    return os.environ.get("API_URL", local_api_url)


api_url = find_api_url()
is_local = api_url == local_api_url

st.title("Contract offers Q&A")
st.caption("Answers come only from 3 synthetic offer documents, with the chunk each fact came from.")

#2 example Day 33: the question box and the Ask button.
question = st.text_input("Your question", placeholder="Which city pays $3,900.00?")
asked = st.button("Ask")

#3 example Day 33/36: send the question to the API and show what comes back.
if asked:
    try:
        with st.spinner("Asking the API..." if is_local else
                        "Asking the API (if it was asleep, waking it takes about a minute)..."):
            response = requests.post(api_url, json={"question": question}, timeout=timeout_seconds)
    except requests.exceptions.ConnectionError:
        # a clear next step, not a traceback -- different for this computer and for a deployed API
        if is_local:
            st.warning(f"The Q&A API isn't running. Start it in another terminal with "
                       f"`{start_command}`, then press Ask again.")
        else:
            st.warning(f"Couldn't reach the Q&A API at {api_url}. Check the API_URL setting, "
                       f"or wait a minute for the service to wake up, then press Ask again.")
        st.stop()
    except requests.exceptions.Timeout:
        st.warning(f"The API didn't answer within {timeout_seconds} seconds. "
                   f"If it was asleep it may be awake now -- press Ask again.")
        st.stop()

    if response.status_code == 422:
        # the API rejected the request itself, e.g. a question over 1,000 characters
        st.warning("The API couldn't accept that question (it must be text, up to 1,000 characters).")
    elif response.status_code == 502:
        # the API refused an answer that failed its checks -- show that, never a bad answer
        st.warning("The API found a problem with the answer it produced, so it didn't return one.")
    elif response.status_code != 200:
        st.warning(f"The API answered with status {response.status_code}. "
                   + ("Check the terminal running the API." if is_local else "It may still be waking up -- try again."))
    else:
        result = response.json()
        # shown as plain text in every case -- "I don't know — not in the documents" is a
        # normal, honest answer, not an error
        st.write(result["answer"])
        #4 example Day 33: the citations underneath, one per line. An answer without
        # citations (like "I don't know") simply shows none.
        if result["citations"]:
            st.markdown("**Citations**")
            st.text("\n".join(f"{c['source']}, chunk {c['chunk']}" for c in result["citations"]))
