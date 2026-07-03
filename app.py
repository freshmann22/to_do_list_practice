"""개인용 할 일 관리 웹앱 (Streamlit 버전).

기존 index.html 단일 파일 앱을 Streamlit 파이썬 코드로 변환한 것입니다.
- 데이터는 브라우저 localStorage 대신 로컬 JSON 파일(tasks.json)에 저장됩니다.
- 추가 / 수정 / 삭제 / 완료 체크 / 전체·카테고리별 진행률 / 필터 기능을 제공합니다.
"""

import json
import os
import uuid
from datetime import datetime, timezone

import streamlit as st

# ===== 상수 =====
STORAGE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tasks.json")

CATEGORIES = [
    "업무",
    "개인",
    "공부",
    "건강",
    "재무",
    "가사",
    "쇼핑",
    "취미",
    "관계",
    "기타",
]

MAX_TITLE_LENGTH = 100


# ===== 유틸 =====
def now_iso():
    """현재 시각을 ISO 8601(UTC) 문자열로 반환."""
    return datetime.now(timezone.utc).isoformat()


def generate_id():
    """중복되지 않는 고유 ID 생성."""
    return str(uuid.uuid4())


def format_date(iso):
    """생성일 표시용 포맷 (YYYY-MM-DD)."""
    if not isinstance(iso, str):
        return ""
    try:
        return datetime.fromisoformat(iso).strftime("%Y-%m-%d")
    except ValueError:
        return ""


# ===== 데이터(JSON 파일) 처리 =====
def normalize_tasks(arr):
    """손상 가능성이 있는 배열을 유효한 할 일 목록으로 정리한다.

    복구 불가한 요소(딕셔너리가 아님 / 제목 없음)는 제외한다.
    반환: (정리된 리스트, 변경 여부)
    """
    result = []
    seen_ids = set()
    changed = False

    for item in arr:
        # 딕셔너리가 아니거나 제목이 없으면 복구 불가 → 제외
        if not isinstance(item, dict):
            changed = True
            continue
        title = item.get("title")
        if not isinstance(title, str) or title.strip() == "":
            changed = True
            continue

        # id 보정: 문자열이 아니거나 중복이면 새로 생성
        item_id = item.get("id")
        if not isinstance(item_id, str) or not item_id or item_id in seen_ids:
            item_id = generate_id()
            changed = True
        seen_ids.add(item_id)

        # 카테고리 보정: 정의된 목록에 없으면 "기타"
        category = item.get("category")
        if category not in CATEGORIES:
            category = "기타"
            changed = True

        # completed 보정: 엄격한 bool
        completed = item.get("completed") is True
        if completed != item.get("completed"):
            changed = True

        created_at = item.get("createdAt")
        if not isinstance(created_at, str):
            created_at = now_iso()
            changed = True
        updated_at = item.get("updatedAt")
        if not isinstance(updated_at, str):
            updated_at = created_at
            changed = True

        result.append(
            {
                "id": item_id,
                "title": title[:MAX_TITLE_LENGTH],
                "category": category,
                "completed": completed,
                "createdAt": created_at,
                "updatedAt": updated_at,
            }
        )

    return result, changed


def load_tasks():
    """저장 파일에서 할 일을 로드. 없거나 손상되면 빈 목록으로 복구."""
    if not os.path.exists(STORAGE_FILE):
        return []
    try:
        with open(STORAGE_FILE, "r", encoding="utf-8") as f:
            parsed = json.load(f)
        if not isinstance(parsed, list):
            raise ValueError("저장된 데이터 형식이 올바르지 않습니다.")
        normalized, changed = normalize_tasks(parsed)
        if changed:
            st.session_state["notice"] = "일부 손상된 할 일 데이터를 정리하고 불러왔습니다."
            # 정리된 데이터를 다시 저장해 반복 경고 방지 (self-heal)
            _write_tasks(normalized)
        return normalized
    except (json.JSONDecodeError, ValueError, OSError):
        st.session_state["notice"] = "저장된 할 일 데이터를 불러오지 못해 빈 목록으로 시작합니다."
        return []


def _write_tasks(tasks):
    try:
        with open(STORAGE_FILE, "w", encoding="utf-8") as f:
            json.dump(tasks, f, ensure_ascii=False, indent=2)
    except OSError:
        st.session_state["notice"] = "할 일 데이터를 저장하지 못했습니다."


def save_tasks():
    """현재 세션의 할 일을 파일에 저장."""
    _write_tasks(st.session_state.tasks)


# ===== 할 일 조작 (CRUD) =====
def add_task(title, category):
    title = (title or "").strip()
    if title == "":
        st.session_state["notice"] = "할 일 제목을 입력해 주세요."
        return
    now = now_iso()
    st.session_state.tasks.append(
        {
            "id": generate_id(),
            "title": title[:MAX_TITLE_LENGTH],
            "category": category,
            "completed": False,
            "createdAt": now,
            "updatedAt": now,
        }
    )
    save_tasks()
    st.session_state["notice"] = ""


def toggle_complete(task_id):
    for t in st.session_state.tasks:
        if t["id"] == task_id:
            t["completed"] = not t["completed"]
            t["updatedAt"] = now_iso()
            break
    save_tasks()


def save_edit(task_id, new_title, new_category):
    new_title = (new_title or "").strip()
    if new_title == "":
        st.session_state["notice"] = "할 일 제목을 입력해 주세요."
        return
    for t in st.session_state.tasks:
        if t["id"] == task_id:
            t["title"] = new_title[:MAX_TITLE_LENGTH]
            t["category"] = new_category
            t["updatedAt"] = now_iso()
            # completed 상태는 그대로 유지
            break
    save_tasks()
    st.session_state.editing_id = None
    st.session_state["notice"] = ""


def delete_task(task_id):
    st.session_state.tasks = [t for t in st.session_state.tasks if t["id"] != task_id]
    if st.session_state.editing_id == task_id:
        st.session_state.editing_id = None
    save_tasks()


def get_filtered_tasks():
    """상태 필터와 카테고리 필터를 함께 적용."""
    result = []
    for t in st.session_state.tasks:
        if st.session_state.status_filter == "active" and t["completed"]:
            continue
        if st.session_state.status_filter == "completed" and not t["completed"]:
            continue
        if st.session_state.category_filter != "all" and t["category"] != st.session_state.category_filter:
            continue
        result.append(t)
    return result


# ===== 세션 상태 초기화 =====
def init_state():
    if "tasks" not in st.session_state:
        st.session_state.tasks = load_tasks()
    st.session_state.setdefault("editing_id", None)
    st.session_state.setdefault("status_filter", "all")
    st.session_state.setdefault("category_filter", "all")
    st.session_state.setdefault("notice", "")


# ===== 렌더링 =====
def render_summary():
    total = len(st.session_state.tasks)
    completed = sum(1 for t in st.session_state.tasks if t["completed"])
    percent = 0 if total == 0 else round(completed / total * 100)

    c1, c2, c3 = st.columns(3)
    c1.metric("전체 할 일", total)
    c2.metric("완료", completed)
    c3.metric("진행률", f"{percent}%")

    st.progress(percent / 100)
    st.caption(f"전체 진행률: {completed} / {total} 완료, {percent}%")


def render_task_list():
    visible = get_filtered_tasks()

    if not visible:
        if len(st.session_state.tasks) == 0:
            st.info("아직 등록된 할 일이 없습니다.\n\n새 할 일을 추가해 관리를 시작해 보세요.")
        else:
            st.info("조건에 맞는 할 일이 없습니다. 다른 필터를 선택해 보세요.")
        return

    for task in visible:
        if st.session_state.editing_id == task["id"]:
            _render_edit_row(task)
        else:
            _render_task_row(task)


def _render_task_row(task):
    with st.container(border=True):
        cols = st.columns([0.08, 0.62, 0.30])

        # 완료 체크박스
        checked = cols[0].checkbox(
            "완료",
            value=task["completed"],
            key=f"chk-{task['id']}",
            label_visibility="collapsed",
        )
        if checked != task["completed"]:
            toggle_complete(task["id"])
            st.rerun()

        # 제목 + 메타
        title = task["title"]
        if task["completed"]:
            title_md = f"~~{title}~~"
        else:
            title_md = f"**{title}**"
        cols[1].markdown(title_md)
        cols[1].caption(f"🏷 {task['category']} · 📅 {format_date(task['createdAt'])}")

        # 액션 버튼
        b1, b2 = cols[2].columns(2)
        if b1.button("수정", key=f"edit-{task['id']}", use_container_width=True):
            st.session_state.editing_id = task["id"]
            st.rerun()
        if b2.button("삭제", key=f"del-{task['id']}", use_container_width=True):
            delete_task(task["id"])
            st.rerun()


def _render_edit_row(task):
    with st.container(border=True):
        st.caption("✏️ 수정 중")
        new_title = st.text_input(
            "할 일 제목 수정",
            value=task["title"],
            max_chars=MAX_TITLE_LENGTH,
            key=f"edit-title-{task['id']}",
        )
        new_category = st.selectbox(
            "카테고리 수정",
            CATEGORIES,
            index=CATEGORIES.index(task["category"]) if task["category"] in CATEGORIES else 0,
            key=f"edit-cat-{task['id']}",
        )
        b1, b2 = st.columns(2)
        if b1.button("저장", key=f"save-{task['id']}", type="primary", use_container_width=True):
            save_edit(task["id"], new_title, new_category)
            st.rerun()
        if b2.button("취소", key=f"cancel-{task['id']}", use_container_width=True):
            st.session_state.editing_id = None
            st.rerun()


def render_category_stats():
    shown = 0
    for cat in CATEGORIES:
        cat_tasks = [t for t in st.session_state.tasks if t["category"] == cat]
        total = len(cat_tasks)
        if total == 0:
            continue  # 할 일이 없는 카테고리는 숨김
        done = sum(1 for t in cat_tasks if t["completed"])
        percent = round(done / total * 100)

        c1, c2 = st.columns([0.2, 0.8])
        c1.markdown(f"**{cat}**")
        c2.progress(percent / 100, text=f"{done} / {total} 완료, {percent}%")
        shown += 1

    if shown == 0:
        st.caption("표시할 카테고리 통계가 없습니다.")


# ===== 메인 =====
def main():
    st.set_page_config(page_title="할 일 관리", page_icon="✅", layout="centered")
    init_state()

    st.title("할 일 관리")
    st.caption("할 일을 추가하고 진행 상황을 한눈에 관리하세요.")

    # 안내 메시지
    if st.session_state.get("notice"):
        st.warning(st.session_state["notice"])

    # 1. 상단 요약
    with st.container(border=True):
        render_summary()

    # 2. 할 일 입력
    with st.container(border=True):
        st.subheader("할 일 추가")
        with st.form("add-form", clear_on_submit=True):
            col1, col2 = st.columns([0.7, 0.3])
            new_title = col1.text_input(
                "할 일 제목",
                max_chars=MAX_TITLE_LENGTH,
                placeholder="할 일을 입력하세요",
                label_visibility="collapsed",
            )
            new_category = col2.selectbox(
                "카테고리",
                CATEGORIES,
                label_visibility="collapsed",
            )
            submitted = st.form_submit_button("추가", use_container_width=True)
            if submitted:
                add_task(new_title, new_category)
                st.rerun()

    # 3. 필터
    with st.container(border=True):
        st.subheader("필터")
        col1, col2 = st.columns([0.6, 0.4])
        status_label = {"all": "전체", "active": "진행 중", "completed": "완료"}
        status = col1.radio(
            "상태 필터",
            options=list(status_label.keys()),
            format_func=lambda k: status_label[k],
            horizontal=True,
            key="status_filter",
        )
        category_options = ["all"] + CATEGORIES
        col2.selectbox(
            "카테고리 필터",
            options=category_options,
            format_func=lambda c: "전체 카테고리" if c == "all" else c,
            key="category_filter",
        )

    # 4. 할 일 목록
    with st.container(border=True):
        st.subheader("할 일 목록")
        render_task_list()

    # 5. 카테고리별 진행 현황
    with st.container(border=True):
        st.subheader("카테고리별 진행 현황")
        render_category_stats()


if __name__ == "__main__":
    main()
