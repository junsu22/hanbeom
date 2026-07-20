"""WithBuddy v2 — Streamlit 채팅 UI.

FastAPI 백엔드 API를 호출하여 동작.
실행: streamlit run streamlit_app.py
백엔드: uvicorn app.main:app --port 8000
"""

import httpx
import streamlit as st

API_BASE = "http://localhost:8000"

st.set_page_config(page_title="WithBuddy", page_icon="🤝", layout="wide")

st.markdown("""
<style>
div[data-testid="stChatMessageAvatarImage"] {
    width: 56px !important;
    height: 56px !important;
    min-width: 56px !important;
    flex-shrink: 0 !important;
    align-self: flex-start !important;
}
div[data-testid="stChatMessageAvatarImage"] img {
    width: 56px !important;
    height: 56px !important;
    border-radius: 50% !important;
    object-fit: cover !important;
}
</style>
""", unsafe_allow_html=True)

st.title("WithBuddy 🤝")
st.caption("📂 문서를 업로드하고 무엇이든 물어보세요!")


# --- API 호출 헬퍼 ---
def api_chat(question: str, company_code: str, history: list[dict]) -> dict:
    """POST /chat — 동기 답변."""
    try:
        resp = httpx.post(
            f"{API_BASE}/chat",
            json={
                "question": question,
                "company_code": company_code,
                "conversation_history": history,
            },
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPError as e:
        return {"answer": f"API 연결 실패: {e}", "sources": [], "intent": "error"}


def api_ingest_files(files, company_code: str) -> dict:
    """POST /knowledge/ingest/files — 파일 인덱싱."""
    try:
        upload_files = [("files", (f.name, f.read(), f.type)) for f in files]
        resp = httpx.post(
            f"{API_BASE}/knowledge/ingest/files",
            params={"company_code": company_code},
            files=upload_files,
            timeout=120,
        )
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPError as e:
        return {"indexed": 0, "skipped": 0, "error": str(e)}


# --- 사이드바 ---
with st.sidebar:
    st.header("⚙️ 설정")
    company_code = st.text_input("조직 코드", value="default", help="멀티테넌트 격리 키")

    st.divider()
    st.header("📁 문서 업로드")

    uploaded_files = st.file_uploader(
        "파일을 올려보세요",
        type=["txt", "md"],
        accept_multiple_files=True,
    )

    if uploaded_files:
        if st.button("인덱싱 시작"):
            with st.spinner("인덱싱 중..."):
                result = api_ingest_files(uploaded_files, company_code)
            if "error" in result:
                st.error(f"인덱싱 실패: {result['error']}")
            else:
                st.success(f"완료 — 신규 {result['indexed']}청크, 스킵 {result['skipped']}청크")

    st.divider()
    if st.button("대화 초기화"):
        st.session_state.messages = []
        st.rerun()

# --- 채팅 ---
if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    avatar = "🤝" if msg["role"] == "assistant" else "👤"
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["content"])
        if msg.get("sources"):
            with st.expander("📎 출처"):
                for src in msg["sources"]:
                    st.caption(f"• {src.get('source', '')} — {src.get('content', '')[:100]}...")

if question := st.chat_input("무엇이든 물어보세요!"):
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user", avatar="👤"):
        st.markdown(question)

    with st.chat_message("assistant", avatar="🤝"):
        with st.spinner("답변 생성 중..."):
            history = [
                {"role": m["role"], "content": m["content"]}
                for m in st.session_state.messages[:-1]
            ]
            result = api_chat(question, company_code, history)

        st.markdown(result["answer"])
        if result.get("sources"):
            with st.expander("📎 출처"):
                for src in result["sources"]:
                    st.caption(f"• {src.get('source', '')} — {src.get('content', '')[:100]}...")

    st.session_state.messages.append({
        "role": "assistant",
        "content": result["answer"],
        "sources": result.get("sources", []),
    })
