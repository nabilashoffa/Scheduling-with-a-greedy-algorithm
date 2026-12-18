"""Main entry point for Smart Academic Scheduler (Streamlit)."""

from __future__ import annotations

import streamlit as st

from database.database import DatabaseManager
from pages import (
    admin_dashboard,
    algorithm_simulation,
    complaint_management,
    course_management,
    data_upload,
    enrollment_management,
    graph_visualization,
    rescheduling,
    schedule_result,
    student_management,
    student_portal,
)
from src.authentication import (
    DEMO_ADMIN_PASSWORD,
    DEMO_ADMIN_USERNAME,
    DEMO_STUDENT_DEFAULT_PASSWORD,
    ROLE_ADMIN,
    ROLE_STUDENT,
    authenticate_user,
    can_access_admin_feature,
)
from src.schedule_generator import generate_schedule
from src.ui_theme import inject_custom_css

st.set_page_config(
    page_title="Smart Academic Scheduler",
    page_icon="📅",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _init_app_data() -> DatabaseManager:
    db = DatabaseManager()
    if db.is_empty():
        db.seed_sample_data()
        # Generate & publish initial sample schedules so demo works out of the box
        for act in ("course", "exam"):
            res = generate_schedule(db, activity_type=act)
            if res.success:
                db.save_schedule(activity_type=act, schedule_rows=res.schedule_rows, is_published=True)
    return db


def _render_login_page(db: DatabaseManager) -> None:
    st.markdown(
        """
        <div style="text-align:center; padding: 1.5rem 0 1rem 0;">
            <h1 style="font-size:2rem; font-weight:800; color:#0F172A; margin-bottom:0.25rem;">
                Smart Academic Scheduler
            </h1>
            <p style="color:#475569; font-size:0.98rem; margin:0;">
                Sistem Manajemen Penjadwalan Akademik Berbasis Graph Coloring (Algoritma Greedy Welsh–Powell)
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    _, col_center, _ = st.columns([1, 1.3, 1])
    with col_center:
        st.markdown('<div class="login-box">', unsafe_allow_html=True)
        st.subheader("Masuk ke Sistem")

        role_choice = st.radio(
            "Pilih Peran Pengguna",
            [ROLE_ADMIN, ROLE_STUDENT],
            horizontal=True,
            format_func=lambda r: "Admin Akademik" if r == ROLE_ADMIN else "Mahasiswa",
        )

        with st.form("login_form"):
            if role_choice == ROLE_ADMIN:
                username = st.text_input("Username Admin", placeholder="admin")
                password = st.text_input("Kata Sandi", type="password", placeholder="Masukkan kata sandi")
            else:
                username = st.text_input("NIM / ID Mahasiswa", placeholder="Contoh: MHS001")
                password = st.text_input("Kata Sandi", type="password", placeholder="NIM atau kata sandi demo")

            submitted = st.form_submit_button("Masuk", type="primary", width='stretch')
            if submitted:
                ok, user, msg = authenticate_user(db, role_choice, username, password)
                if ok and user:
                    st.session_state["current_user"] = user
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

        st.markdown("</div>", unsafe_allow_html=True)

        with st.expander("Akun Demo untuk Pengujian & Presentasi", expanded=True):
            st.markdown(
                f"""
                - **Admin Akademik:** Username `{DEMO_ADMIN_USERNAME}` | Kata sandi `{DEMO_ADMIN_PASSWORD}`
                - **Mahasiswa (Contoh):**
                  - `MHS001` (Andi Pratama — Sem. 2 Reguler)
                  - `MHS005` (Eko Nugroho — Sem. 4 + Mengulang MK Sem. 2)
                  - `MHS007` (Gilang Ramadhan — Sem. 6 + Mengulang MK Sem. 4)
                  - `MHS015` (Omar Syarif — Sem. 8 Mata Kuliah Terisolasi)
                - **Kata sandi Mahasiswa:** gunakan NIM masing-masing (mis. `MHS001`) atau `{DEMO_STUDENT_DEFAULT_PASSWORD}`.
                """
            )


def main() -> None:
    inject_custom_css()
    db = _init_app_data()

    current_user = st.session_state.get("current_user")
    if not current_user:
        _render_login_page(db)
        return

    role = current_user.get("role")

    # Sidebar
    with st.sidebar:
        st.markdown("### Smart Academic Scheduler")
        role_label = "Admin Akademik" if role == ROLE_ADMIN else "Mahasiswa"
        st.caption(f"Masuk sebagai: **{current_user.get('display_name')}** ({role_label})")
        st.divider()

        if role == ROLE_ADMIN:
            admin_pages = [
                "Dashboard Admin",
                "Manajemen Mahasiswa",
                "Manajemen Mata Kuliah",
                "Manajemen KRS",
                "Unggah CSV & Validasi",
                "Graf Konflik",
                "Simulasi Welsh–Powell",
                "Hasil & Publikasi Jadwal",
                "Manajemen Pengaduan",
                "Smart Rescheduling",
            ]
            override = st.session_state.pop("admin_nav_override", None)
            if override and override in admin_pages:
                st.session_state["admin_nav"] = override

            selected_page = st.radio(
                "Navigasi Admin",
                admin_pages,
                key="admin_nav",
                label_visibility="collapsed",
            )
        else:
            selected_page = "Portal Mahasiswa"
            st.info(
                f"**NIM:** {current_user.get('student_id')}\n\n"
                f"**Prodi:** {current_user.get('program_studi')}\n\n"
                f"**Angkatan / Sem:** {current_user.get('angkatan')} / Sem. {current_user.get('semester')}"
            )

        st.divider()
        if st.button("Keluar (Logout)", width='stretch'):
            for k in list(st.session_state.keys()):
                del st.session_state[k]
            st.rerun()

    # Route with strict RBAC check
    if role == ROLE_STUDENT:
        student_portal.render(db, current_user)
        return

    if not can_access_admin_feature(current_user):
        st.error("Akses ditolak. Halaman ini hanya dapat diakses oleh Admin Akademik.")
        return

    page_map = {
        "Dashboard Admin": admin_dashboard.render,
        "Manajemen Mahasiswa": student_management.render,
        "Manajemen Mata Kuliah": course_management.render,
        "Manajemen KRS": enrollment_management.render,
        "Unggah CSV & Validasi": data_upload.render,
        "Graf Konflik": graph_visualization.render,
        "Simulasi Welsh–Powell": algorithm_simulation.render,
        "Hasil & Publikasi Jadwal": schedule_result.render,
        "Manajemen Pengaduan": complaint_management.render,
        "Smart Rescheduling": rescheduling.render,
    }
    page_map[selected_page](db)


if __name__ == "__main__":
    main()
