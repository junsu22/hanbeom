"""WithBuddy v2 — Streamlit 채팅 UI.

FastAPI 백엔드 API를 호출하여 동작.
실행: streamlit run streamlit_app.py
백엔드: uvicorn app.main:app --port 8000
"""

import html
import os
import re

import httpx
import streamlit as st

API_BASE = os.getenv("API_BASE", "http://localhost:8000")
_API_KEY = os.getenv("API_KEY", "")
_AUTH_HEADERS = {"Authorization": f"Bearer {_API_KEY}"} if _API_KEY else {}
_COMPANY_CODE_RE = re.compile(r"^[a-zA-Z0-9_-]{1,50}$")

# --- 페이지 설정 ---
st.set_page_config(page_title="WithBuddy", page_icon="🤝", layout="wide")

# --- 세션 초기화 ---
if "messages" not in st.session_state:
    st.session_state.messages = []
if "dark_mode" not in st.session_state:
    st.session_state.dark_mode = True
if "indexed_files" not in st.session_state:
    st.session_state.indexed_files = {}


# --- 테마 CSS ---
def _get_theme_css(dark: bool) -> str:
    if dark:
        return """
        <style>
        :root {
            --bg-primary: #1e1e2e;
            --bg-secondary: #313244;
            --bg-surface: #45475a;
            --text-primary: #cdd6f4;
            --text-secondary: #a6adc8;
            --accent: #89b4fa;
            --accent-hover: #74c7ec;
            --success: #a6e3a1;
            --warning: #f9e2af;
            --border: #585b70;
        }
        .stApp { background-color: var(--bg-primary); color: var(--text-primary); }
        .stChatMessage { border-radius: 12px; }
        div[data-testid="stSidebar"] {
            background-color: #181825;
            border-right: 1px solid var(--border);
        }
        div[data-testid="stSidebar"] .stMarkdown { color: var(--text-primary); }
        .source-chip {
            display: inline-block; padding: 2px 10px; margin: 2px 4px;
            background: var(--bg-surface); border-radius: 12px;
            font-size: 0.78em; color: var(--text-secondary);
            border: 1px solid var(--border);
        }
        .status-badge {
            display: inline-flex; align-items: center; gap: 6px;
            padding: 4px 12px; border-radius: 16px;
            font-size: 0.82em; font-weight: 500;
        }
        .status-badge.indexed {
            background: rgba(166,227,161,0.15); color: var(--success);
            border: 1px solid rgba(166,227,161,0.3);
        }
        .status-badge.pending {
            background: rgba(249,226,175,0.15); color: var(--warning);
            border: 1px solid rgba(249,226,175,0.3);
        }
        .logo-title {
            display: flex; align-items: center; gap: 12px;
            font-size: 1.6em; font-weight: 700; margin-bottom: 4px;
            color: var(--text-primary);
        }
        .logo-subtitle { color: var(--text-secondary); font-size: 0.9em; margin-bottom: 16px; }
        div[data-testid="stChatInput"] textarea {
            background-color: var(--bg-secondary) !important;
            border: 1px solid var(--border) !important;
            color: var(--text-primary) !important;
            border-radius: 12px !important;
        }
        </style>"""
    else:
        return """
        <style>
        :root {
            --bg-primary: #eff1f5;
            --bg-secondary: #ffffff;
            --bg-surface: #e6e9ef;
            --text-primary: #4c4f69;
            --text-secondary: #6c6f85;
            --accent: #1e66f5;
            --success: #40a02b;
            --warning: #df8e1d;
            --border: #ccd0da;
        }
        .stApp { background-color: var(--bg-primary); color: var(--text-primary); }
        div[data-testid="stSidebar"] {
            background-color: #dce0e8;
            border-right: 1px solid var(--border);
        }
        .source-chip {
            display: inline-block; padding: 2px 10px; margin: 2px 4px;
            background: var(--bg-surface); border-radius: 12px;
            font-size: 0.78em; color: var(--text-secondary);
            border: 1px solid var(--border);
        }
        .status-badge {
            display: inline-flex; align-items: center; gap: 6px;
            padding: 4px 12px; border-radius: 16px;
            font-size: 0.82em; font-weight: 500;
        }
        .status-badge.indexed {
            background: rgba(64,160,43,0.1); color: var(--success);
            border: 1px solid rgba(64,160,43,0.3);
        }
        .status-badge.pending {
            background: rgba(223,142,29,0.1); color: var(--warning);
            border: 1px solid rgba(223,142,29,0.3);
        }
        .logo-title {
            display: flex; align-items: center; gap: 12px;
            font-size: 1.6em; font-weight: 700; margin-bottom: 4px;
            color: var(--text-primary);
        }
        .logo-subtitle { color: var(--text-secondary); font-size: 0.9em; margin-bottom: 16px; }
        </style>"""


st.markdown(_get_theme_css(st.session_state.dark_mode), unsafe_allow_html=True)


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
            headers=_AUTH_HEADERS,
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPError as e:
        return {"answer": f"API 연결 실패: {e}", "sources": [], "intent": "error"}


def api_chat_stream(question: str, company_code: str, history: list[dict]):
    """POST /chat/stream — SSE 스트리밍 답변."""
    try:
        with httpx.stream(
            "POST",
            f"{API_BASE}/chat/stream",
            json={
                "question": question,
                "company_code": company_code,
                "conversation_history": history,
            },
            headers=_AUTH_HEADERS,
            timeout=60,
        ) as resp:
            resp.raise_for_status()
            for line in resp.iter_lines():
                if line.startswith("data:"):
                    yield line[5:].strip()
    except httpx.HTTPError as e:
        yield f"API 연결 실패: {e}"


def api_ingest_files(files, company_code: str) -> dict:
    """POST /knowledge/ingest/files — 파일 인덱싱."""
    try:
        upload_files = [("files", (f.name, f.read(), f.type)) for f in files]
        resp = httpx.post(
            f"{API_BASE}/knowledge/ingest/files",
            params={"company_code": company_code},
            files=upload_files,
            headers=_AUTH_HEADERS,
            timeout=120,
        )
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPError as e:
        return {"indexed": 0, "skipped": 0, "error": str(e)}


# --- 사이드바 ---
with st.sidebar:
    # 로고 + 타이틀
    st.markdown('<div class="logo-title">🤝 WithBuddy</div>', unsafe_allow_html=True)
    st.markdown('<div class="logo-subtitle">AI 지식 어시스턴트</div>', unsafe_allow_html=True)

    st.divider()

    # 테마 토글
    col_label, col_toggle = st.columns([0.7, 0.3])
    with col_label:
        st.markdown("🌙 다크 모드" if st.session_state.dark_mode else "☀️ 라이트 모드")
    with col_toggle:
        if st.toggle("", value=st.session_state.dark_mode, key="theme_toggle"):
            if not st.session_state.dark_mode:
                st.session_state.dark_mode = True
                st.rerun()
        else:
            if st.session_state.dark_mode:
                st.session_state.dark_mode = False
                st.rerun()

    st.divider()

    # 조직 설정
    st.markdown("**⚙️ 조직 설정**")
    company_code = st.text_input(
        "조직 코드",
        value="default",
        help="멀티테넌트 격리 키 (영문, 숫자, -, _ 사용)",
        label_visibility="collapsed",
        placeholder="조직 코드 입력",
    )
    if not _COMPANY_CODE_RE.match(company_code):
        st.error("영문, 숫자, -, _ 만 사용 가능 (최대 50자)")
        st.stop()

    st.divider()

    # 문서 업로드
    st.markdown("**📁 문서 관리**")

    uploaded_files = st.file_uploader(
        "파일 업로드",
        type=["txt", "md", "pdf", "docx", "doc"],
        accept_multiple_files=True,
        label_visibility="collapsed",
    )

    if uploaded_files:
        for f in uploaded_files:
            safe_name = html.escape(f.name)
            status = "indexed" if f.name in st.session_state.indexed_files else "pending"
            label = "인덱싱 완료" if status == "indexed" else "대기 중"
            st.markdown(
                f'<span class="status-badge {status}">📄 {safe_name} — {label}</span>',
                unsafe_allow_html=True,
            )

        if st.button("🚀 인덱싱 시작", use_container_width=True):
            with st.spinner("인덱싱 중..."):
                result = api_ingest_files(uploaded_files, company_code)
            if "error" in result:
                st.error(f"실패: {result['error']}")
            else:
                for f in uploaded_files:
                    st.session_state.indexed_files[f.name] = True
                st.success(f"신규 {result['indexed']}청크 · 스킵 {result['skipped']}청크")
                st.rerun()

    # 인덱싱 현황
    if st.session_state.indexed_files:
        st.markdown("---")
        st.markdown(f"**📚 인덱싱된 문서** ({len(st.session_state.indexed_files)})")
        for name in st.session_state.indexed_files:
            col_name, col_del = st.columns([0.8, 0.2])
            with col_name:
                st.caption(f"📄 {name}")
            with col_del:
                if st.button("🗑️", key=f"del_{name}"):
                    del st.session_state.indexed_files[name]
                    st.rerun()

    st.divider()

    if st.button("🗑️ 대화 초기화", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

    # 하단 정보
    st.markdown("---")
    st.caption("WithBuddy v2.0 · RAG + Multi-Agent")


# --- 채팅 영역 ---
if not st.session_state.messages:
    # 빈 상태 안내
    st.markdown("")
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.markdown(
            '<div style="text-align:center; padding: 60px 0 20px;">'
            '<div style="font-size: 3em;">🤝</div>'
            '<div class="logo-title" style="justify-content:center;">WithBuddy</div>'
            '<div class="logo-subtitle" style="text-align:center;">'
            "문서를 업로드하고 무엇이든 물어보세요!</div>"
            "</div>",
            unsafe_allow_html=True,
        )

        # 퀵 질문 예시
        examples = ["이 문서의 핵심 내용을 요약해줘", "정책 변경 사항이 있어?", "절차가 어떻게 돼?"]
        cols = st.columns(len(examples))
        for i, ex in enumerate(examples):
            with cols[i]:
                if st.button(ex, key=f"example_{i}", use_container_width=True):
                    st.session_state.messages.append({"role": "user", "content": ex})
                    st.rerun()

# 대화 히스토리 렌더링
for msg in st.session_state.messages:
    avatar = "🤝" if msg["role"] == "assistant" else "👤"
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["content"])
        if msg.get("sources"):
            with st.expander("📎 출처 보기", expanded=False):
                for src in msg["sources"]:
                    source_name = src.get("source", "알 수 없음")
                    content_preview = src.get("content", "")[:120]
                    st.markdown(
                        f'<span class="source-chip">📄 {source_name}</span> {content_preview}...',
                        unsafe_allow_html=True,
                    )

# 채팅 입력
if question := st.chat_input("💬 무엇이든 물어보세요!"):
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user", avatar="👤"):
        st.markdown(question)

    with st.chat_message("assistant", avatar="🤝"):
        history = [
            {"role": m["role"], "content": m["content"]}
            for m in st.session_state.messages[:-1]
        ]

        # SSE 스트리밍 시도, 실패 시 동기 폴백
        answer_placeholder = st.empty()
        full_answer = ""
        sources = []

        try:
            for chunk in api_chat_stream(question, company_code, history):
                full_answer += chunk
                answer_placeholder.markdown(full_answer + "▌")
            answer_placeholder.markdown(full_answer)
        except Exception:
            result = api_chat(question, company_code, history)
            full_answer = result["answer"]
            sources = result.get("sources", [])
            answer_placeholder.markdown(full_answer)

        if sources:
            with st.expander("📎 출처 보기", expanded=False):
                for src in sources:
                    source_name = src.get("source", "알 수 없음")
                    content_preview = src.get("content", "")[:120]
                    st.markdown(
                        f'<span class="source-chip">📄 {source_name}</span> {content_preview}...',
                        unsafe_allow_html=True,
                    )

    st.session_state.messages.append({
        "role": "assistant",
        "content": full_answer,
        "sources": sources,
    })
