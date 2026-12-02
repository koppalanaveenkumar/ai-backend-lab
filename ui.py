import time

import httpx
import streamlit as st

from config import API_URL  # use it instead of "http://localhost:8000"

st.set_page_config(page_title="Ask Your Docs", page_icon="📄")
st.title("📄 Ask Your Docs")

USERS = ["naveen@example.com", "hima@example.com", "admin@example.com"]

with st.sidebar:
    st.header("Login")
    email = st.selectbox("Log in as", USERS)
    if st.button("Log in"):
        try:
            r = httpx.post(f"{API_URL}/login", json={"email": email}, timeout=30)
            r.raise_for_status()
        except httpx.HTTPError as e:
            st.error(f"Login failed: {e!r}. Is the API busy or down?")
            st.stop()
        st.session_state.token = r.json()["access_token"]
        st.session_state.user = email
        st.session_state.messages = []  # clear the previous user's chat!

if not st.session_state.get("token"):
    st.info("Log in from the sidebar to start.")
    st.stop()

st.caption(f"Logged in as **{st.session_state.user}**")
HEADERS = {"Authorization": f"Bearer {st.session_state.token}"}

# ---------------- Sidebar: upload + document list ----------------
with st.sidebar:
    st.header("Documents")

    uploaded = st.file_uploader("Upload a PDF", type=["pdf"])
    visibility = st.radio("Visibility", ["private", "shared"], horizontal=True)
    if uploaded and st.button("Upload"):
        r = httpx.post(
            f"{API_URL}/documents",
            files={"file": (uploaded.name, uploaded.getvalue(), "application/pdf")},
            data={"visibility": visibility},
            headers=HEADERS,
            timeout=60,
        )
        if r.status_code != 202:
            st.error(f"Upload failed: {r.text}")
        else:
            doc_id = r.json()["document_id"]
            # Poll the status endpoint until the worker finishes
            doc = {"status": "queued"}
            with st.status("Queued...", expanded=False) as box:
                for _ in range(60):  # up to ~2 minutes
                    doc = httpx.get(f"{API_URL}/documents/{doc_id}", headers=HEADERS).json()
                    box.update(label=f"Status: {doc['status']}")
                    if doc["status"] in ("ready", "failed"):
                        break
                    time.sleep(2)
            if doc["status"] == "ready":
                st.success(f"Ready: {doc['chunk_count']} chunks")
            elif doc["status"] == "failed":
                st.error(f"Failed: {doc['error']}")
            else:
                st.warning("Still processing. Check the list below.")

    st.subheader("Your documents")
    icons = {
        "ready": "✅",
        "failed": "❌",
        "processing": "⏳",
        "queued": "🕒",
        "retrying": "🔁",
    }
    resp = httpx.get(f"{API_URL}/documents", headers=HEADERS)
    if resp.status_code != 200:  # e.g. an expired token: show it, don't crash
        st.error(f"Could not load documents ({resp.status_code}): {resp.text}")
        st.stop()
    docs = resp.json()
    for d in docs:
        st.write(f"{icons.get(d['status'], '•')} {d['filename']} ({d['status']})")

    ready_files = sorted({d["filename"] for d in docs if d["status"] == "ready"})
    search_in = st.selectbox("Search in", ["All documents"] + ready_files)

# ---------------- Main area: chat ----------------
if "messages" not in st.session_state:
    st.session_state.messages = []  # survives Streamlit's reruns


def show_sources(data: dict):
    if data.get("sources"):
        with st.expander("Sources"):
            for s in data["sources"]:
                st.write(
                    f"[{s['id']}] {s['source']}, page {s['page']} "
                    f"(similarity {s['similarity']})"
                )
    st.caption(f"{data['input_tokens']} input tokens · {data['latency_ms']} ms")


# Re-draw the conversation so far
for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])
        if m["role"] == "assistant":
            show_sources(m["data"])

# New question
if question := st.chat_input("Ask about your documents"):
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    payload = {"question": question}
    if search_in != "All documents":
        payload["source"] = search_in  # uses your Lesson 12 filter

    with st.chat_message("assistant"):
        with st.spinner("Searching and thinking..."):
            resp = httpx.post(
                f"{API_URL}/ask", json=payload, headers=HEADERS, timeout=120
            )
        if resp.status_code != 200:
            st.error(f"Ask failed ({resp.status_code}): {resp.text}")
            st.stop()
        data = resp.json()
        st.markdown(data["answer"])
        show_sources(data)

    st.session_state.messages.append(
        {"role": "assistant", "content": data["answer"], "data": data}
    )
