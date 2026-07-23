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
BUDDY_AVATAR = "assets/buddy.png"

# --- 페이지 설정 ---
st.set_page_config(
    page_title="WithBuddy",
    page_icon=BUDDY_AVATAR,
    layout="wide",
    initial_sidebar_state="expanded",
)

# --- 세션 초기화 ---
for key, default in [
    ("messages", []),
    ("dark_mode", True),
    ("indexed_files", {}),
    ("page", "chat"),
]:
    if key not in st.session_state:
        st.session_state[key] = default


# --- 테마 ---
THEME = {
    True: {  # Dark
        "bg": "#1e1e2e", "bg2": "#181825", "surface": "#313244",
        "border": "#45475a", "text": "#cdd6f4", "text2": "#a6adc8",
        "text3": "#6c7086", "accent": "#89b4fa", "accent2": "#74c7ec",
        "green": "#a6e3a1", "yellow": "#f9e2af", "red": "#f38ba8",
        "card": "#181825", "input_bg": "#313244",
    },
    False: {  # Light
        "bg": "#eff1f5", "bg2": "#e6e9ef", "surface": "#dce0e8",
        "border": "#ccd0da", "text": "#4c4f69", "text2": "#6c6f85",
        "text3": "#8c8fa1", "accent": "#1e66f5", "accent2": "#209fb5",
        "green": "#40a02b", "yellow": "#df8e1d", "red": "#d20f39",
        "card": "#ffffff", "input_bg": "#ffffff",
    },
}


def _inject_css():
    t = THEME[st.session_state.dark_mode]
    st.markdown(f"""<style>
    /* 기본 */
    .stApp {{ background: {t["bg"]}; color: {t["text"]}; }}
    section[data-testid="stSidebar"] {{
        background: {t["bg2"]} !important;
        border-right: 1px solid {t["border"]} !important;
    }}

    /* 채팅 메시지 카드 */
    .stChatMessage {{
        background: {t["card"]} !important;
        border: 1px solid {t["border"]} !important;
        border-radius: 16px !important;
        padding: 16px 20px !important;
        margin-bottom: 8px !important;
    }}

    /* 아바타 */
    div[data-testid="stChatMessageAvatarImage"] {{
        width: 40px !important; height: 40px !important;
        min-width: 40px !important;
    }}
    div[data-testid="stChatMessageAvatarImage"] img {{
        width: 40px !important; height: 40px !important;
        border-radius: 12px !important; object-fit: contain !important;
        image-rendering: pixelated !important;
    }}

    /* 입력창 */
    div[data-testid="stChatInput"] textarea {{
        background: {t["input_bg"]} !important;
        border: 1px solid {t["border"]} !important;
        border-radius: 16px !important;
        color: {t["text"]} !important;
        padding: 14px 18px !important;
        font-size: 0.95em !important;
    }}
    div[data-testid="stChatInput"] textarea:focus {{
        border-color: {t["accent"]} !important;
        box-shadow: 0 0 0 1px {t["accent"]}40 !important;
    }}

    /* 버튼 */
    .stButton > button {{
        border-radius: 12px !important;
        font-weight: 500 !important;
        border: 1px solid {t["border"]} !important;
        background: {t["surface"]} !important;
        color: {t["text"]} !important;
        transition: all 0.15s !important;
    }}
    .stButton > button:hover {{
        background: {t["border"]} !important;
        transform: translateY(-1px) !important;
    }}

    /* 액센트 버튼 */
    .accent-btn > button {{
        background: {t["accent"]} !important;
        color: #ffffff !important;
        border: none !important;
        font-weight: 600 !important;
    }}
    .accent-btn > button:hover {{
        background: {t["accent2"]} !important;
    }}

    /* 퀵 질문 칩 */
    .quick-chip {{
        display: inline-block;
        padding: 8px 16px;
        margin: 4px;
        border-radius: 20px;
        font-size: 0.85em;
        background: {t["surface"]};
        border: 1px solid {t["border"]};
        color: {t["text2"]};
        cursor: pointer;
    }}

    /* 출처 칩 */
    .src-chip {{
        display: inline-flex; align-items: center; gap: 4px;
        padding: 4px 12px; margin: 3px 4px;
        border-radius: 8px; font-size: 0.8em;
        background: {t["surface"]}; color: {t["text2"]};
        border: 1px solid {t["border"]};
    }}

    /* 상태 배지 */
    .badge {{
        display: inline-flex; align-items: center; gap: 5px;
        padding: 4px 12px; margin: 2px 0;
        border-radius: 12px; font-size: 0.8em; font-weight: 500;
    }}
    .badge-ok {{ background: {t["green"]}18; color: {t["green"]}; border: 1px solid {t["green"]}30; }}
    .badge-wait {{ background: {t["yellow"]}18; color: {t["yellow"]}; border: 1px solid {t["yellow"]}30; }}
    .badge-err {{ background: {t["red"]}18; color: {t["red"]}; border: 1px solid {t["red"]}30; }}

    /* 환영 화면 */
    .welcome {{ text-align: center; padding: 60px 0 20px; }}
    .welcome h1 {{ font-size: 2em; font-weight: 800; color: {t["text"]}; margin: 12px 0 4px; }}
    .welcome p {{ color: {t["text2"]}; font-size: 1.05em; margin-bottom: 28px; }}

    /* 사이드바 로고 */
    .sb-logo {{ font-size: 1.25em; font-weight: 700; color: {t["text"]}; }}
    .sb-sub {{ font-size: 0.8em; color: {t["text3"]}; margin-top: -8px; }}

    /* 사이드바 섹션 */
    .sb-section {{ font-size: 0.78em; font-weight: 600; color: {t["text3"]}; text-transform: uppercase; letter-spacing: 0.5px; margin: 4px 0; }}

    /* 파일 업로더 */
    div[data-testid="stFileUploader"] label {{ display: none; }}
    section[data-testid="stSidebar"] .stDivider {{ margin: 8px 0 !important; }}

    /* Expander */
    .streamlit-expanderHeader {{ font-size: 0.85em !important; color: {t["text2"]} !important; }}

    /* 탭 스타일 (인덱싱 방식) */
    .stTabs [data-baseweb="tab-list"] {{
        gap: 2px;
        background: {t["surface"]};
        border-radius: 12px;
        padding: 4px;
    }}
    .stTabs [data-baseweb="tab"] {{
        border-radius: 10px !important;
        font-size: 0.85em !important;
        padding: 6px 12px !important;
    }}
    </style>""", unsafe_allow_html=True)


_inject_css()


# --- API 헬퍼 ---
def api_chat(question: str, company_code: str, history: list[dict]) -> dict:
    try:
        r = httpx.post(f"{API_BASE}/chat",
            json={"question": question, "company_code": company_code, "conversation_history": history},
            headers=_AUTH_HEADERS, timeout=60)
        r.raise_for_status()
        return r.json()
    except httpx.HTTPError as e:
        return {"answer": f"API 연결 실패: {e}", "sources": [], "intent": "error"}


def api_chat_stream(question: str, company_code: str, history: list[dict]):
    try:
        with httpx.stream("POST", f"{API_BASE}/chat/stream",
            json={"question": question, "company_code": company_code, "conversation_history": history},
            headers=_AUTH_HEADERS, timeout=60) as r:
            r.raise_for_status()
            for line in r.iter_lines():
                if line.startswith("data:"):
                    yield line[5:].strip()
    except httpx.HTTPError as e:
        yield f"API 연결 실패: {e}"


def api_ingest_files(files, company_code: str) -> dict:
    try:
        upload_files = [("files", (f.name, f.read(), f.type)) for f in files]
        r = httpx.post(f"{API_BASE}/knowledge/ingest/files",
            params={"company_code": company_code},
            files=upload_files, headers=_AUTH_HEADERS, timeout=120)
        r.raise_for_status()
        return r.json()
    except httpx.HTTPError as e:
        return {"indexed": 0, "skipped": 0, "error": str(e)}


def api_ingest_text(texts: list[str], company_code: str, names: list[str] | None = None) -> dict:
    try:
        r = httpx.post(f"{API_BASE}/knowledge/ingest",
            json={"texts": texts, "company_code": company_code, "source_names": names},
            headers=_AUTH_HEADERS, timeout=120)
        r.raise_for_status()
        return r.json()
    except httpx.HTTPError as e:
        return {"indexed": 0, "skipped": 0, "error": str(e)}


# ============================================================
# 사이드바
# ============================================================
with st.sidebar:
    # 로고
    col_img, col_txt = st.columns([0.12, 0.88])
    with col_img:
        st.image(BUDDY_AVATAR, width=28)
    with col_txt:
        st.markdown('<div class="sb-logo">WithBuddy</div>', unsafe_allow_html=True)
    st.markdown('<div class="sb-sub">AI 지식 어시스턴트 v2</div>', unsafe_allow_html=True)

    st.divider()

    # 테마
    col_l, col_r = st.columns([0.78, 0.22])
    with col_l:
        st.caption("🌙 다크" if st.session_state.dark_mode else "☀️ 라이트")
    with col_r:
        new_mode = st.toggle("", value=st.session_state.dark_mode, key="t_toggle")
        if new_mode != st.session_state.dark_mode:
            st.session_state.dark_mode = new_mode
            st.rerun()

    st.divider()

    # 조직
    st.markdown('<div class="sb-section">조직 설정</div>', unsafe_allow_html=True)
    company_code = st.text_input("조직 코드", value="default",
        label_visibility="collapsed", placeholder="조직 코드 (영문, 숫자, -, _)")
    if not _COMPANY_CODE_RE.match(company_code):
        st.error("영문, 숫자, -, _ 만 사용 (최대 50자)")
        st.stop()

    st.divider()

    # 문서 인덱싱
    st.markdown('<div class="sb-section">문서 인덱싱</div>', unsafe_allow_html=True)

    tab_file, tab_notion, tab_image = st.tabs(["📄 파일", "📝 노션", "🖼️ 이미지"])

    with tab_file:
        files = st.file_uploader("업로드", type=["txt", "md", "pdf", "docx", "doc"],
            accept_multiple_files=True, label_visibility="collapsed", key="file_upload")
        if files:
            for f in files:
                safe = html.escape(f.name)
                done = f.name in st.session_state.indexed_files
                cls = "badge-ok" if done else "badge-wait"
                lbl = "완료" if done else "대기"
                st.markdown(f'<span class="badge {cls}">📄 {safe} · {lbl}</span>', unsafe_allow_html=True)

            st.markdown('<div class="accent-btn">', unsafe_allow_html=True)
            if st.button("🚀 인덱싱", use_container_width=True, key="btn_ingest_file"):
                with st.spinner("인덱싱 중..."):
                    result = api_ingest_files(files, company_code)
                if "error" in result:
                    st.error(result["error"])
                else:
                    for f in files:
                        st.session_state.indexed_files[f.name] = True
                    st.success(f"✅ {result['indexed']}청크 · 스킵 {result['skipped']}")
                    st.rerun()
            st.markdown("</div>", unsafe_allow_html=True)

    with tab_notion:
        notion_url = st.text_input("노션 페이지 URL", placeholder="https://notion.so/...",
            label_visibility="collapsed", key="notion_url")
        st.caption("노션 페이지를 붙여넣으면 내용을 자동 인덱싱합니다")
        if notion_url:
            st.markdown('<div class="accent-btn">', unsafe_allow_html=True)
            if st.button("📝 노션 인덱싱", use_container_width=True, key="btn_notion"):
                st.info("🚧 노션 인덱싱은 준비 중입니다")
            st.markdown("</div>", unsafe_allow_html=True)

    with tab_image:
        images = st.file_uploader("이미지 업로드", type=["png", "jpg", "jpeg", "webp"],
            accept_multiple_files=True, label_visibility="collapsed", key="image_upload")
        st.caption("VLM으로 이미지 내 텍스트를 추출하여 인덱싱합니다")
        if images:
            for img in images:
                st.image(img, width=120, caption=img.name)
            st.markdown('<div class="accent-btn">', unsafe_allow_html=True)
            if st.button("🖼️ OCR 인덱싱", use_container_width=True, key="btn_ocr"):
                st.info("🚧 VLM 이미지 OCR은 준비 중입니다")
            st.markdown("</div>", unsafe_allow_html=True)

    # 인덱싱 현황
    if st.session_state.indexed_files:
        st.divider()
        st.markdown('<div class="sb-section">인덱싱 완료</div>', unsafe_allow_html=True)
        for name in list(st.session_state.indexed_files):
            col_n, col_d = st.columns([0.85, 0.15])
            with col_n:
                st.caption(f"📄 {name}")
            with col_d:
                if st.button("✕", key=f"del_{name}"):
                    del st.session_state.indexed_files[name]
                    st.rerun()

    st.divider()
    if st.button("🗑️ 대화 초기화", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

    st.markdown("---")
    st.caption("WithBuddy v2 · RAG · Multi-Agent · VLM")


# ============================================================
# 메인 채팅
# ============================================================

# 빈 상태 환영 화면
if not st.session_state.messages:
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.markdown('<div class="welcome">', unsafe_allow_html=True)

        # 버디 마스코트
        c1, c2, c3 = st.columns([1, 0.6, 1])
        with c2:
            st.image(BUDDY_AVATAR, width=130)

        st.markdown(
            "<h1>WithBuddy</h1>"
            "<p>문서를 업로드하고 무엇이든 물어보세요!<br>"
            "파일, 노션, 이미지 — 어떤 형태든 지식으로 만들어드려요.</p>"
            "</div>",
            unsafe_allow_html=True,
        )

        # 퀵 질문
        examples = [
            ("📄", "이 문서의 핵심을 요약해줘"),
            ("🔍", "정책이 최근에 바뀐 게 있어?"),
            ("📋", "절차가 어떻게 돼?"),
            ("💡", "이 내용을 쉽게 설명해줘"),
        ]
        cols = st.columns(len(examples))
        for i, (icon, text) in enumerate(examples):
            with cols[i]:
                if st.button(f"{icon} {text}", key=f"ex_{i}", use_container_width=True):
                    st.session_state.messages.append({"role": "user", "content": text})
                    st.rerun()

# 대화 히스토리
for msg in st.session_state.messages:
    avatar = BUDDY_AVATAR if msg["role"] == "assistant" else "👤"
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["content"])
        if msg.get("sources"):
            with st.expander("📎 출처", expanded=False):
                for src in msg["sources"]:
                    sn = html.escape(src.get("source", ""))
                    preview = html.escape(src.get("content", "")[:100])
                    st.markdown(f'<span class="src-chip">📄 {sn}</span> {preview}...', unsafe_allow_html=True)

# 채팅 입력
if question := st.chat_input("사소한 것도 괜찮아요, 버디에게 무엇이든 물어보세요!"):
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user", avatar="👤"):
        st.markdown(question)

    with st.chat_message("assistant", avatar=BUDDY_AVATAR):
        history = [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages[:-1]]
        ph = st.empty()
        full_answer = ""
        sources = []

        try:
            for chunk in api_chat_stream(question, company_code, history):
                full_answer += chunk
                ph.markdown(full_answer + " ▌")
            ph.markdown(full_answer)
        except Exception:
            result = api_chat(question, company_code, history)
            full_answer = result["answer"]
            sources = result.get("sources", [])
            ph.markdown(full_answer)

        if sources:
            with st.expander("📎 출처", expanded=False):
                for src in sources:
                    sn = html.escape(src.get("source", ""))
                    preview = html.escape(src.get("content", "")[:100])
                    st.markdown(f'<span class="src-chip">📄 {sn}</span> {preview}...', unsafe_allow_html=True)

    st.session_state.messages.append({
        "role": "assistant", "content": full_answer, "sources": sources,
    })
