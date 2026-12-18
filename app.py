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
from src.ui_theme import LOGO_SVG, inject_custom_css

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


def _quick_demo_login(db: DatabaseManager, role: str, username: str, password: str) -> None:
    ok, user, _ = authenticate_user(db, role, username, password)
    if ok and user:
        st.session_state["current_user"] = user
        st.rerun()


def _render_login_page(db: DatabaseManager) -> None:
    # Top-right dark/light mode toggle button (inspired by reference UI)
    _, col_toggle = st.columns([11, 1])
    with col_toggle:
        is_dark = st.session_state.get("dark_mode", False)
        icon = "☀️" if is_dark else "🌙"
        if st.button(icon, key="toggle_theme_login", help="Ubah Mode Terang / Gelap"):
            st.session_state["dark_mode"] = not is_dark
            st.rerun()

    _, col_center, _ = st.columns([1.15, 1.35, 1.15])
    with col_center:
        # 3D Squircle Logo + Headings
        st.markdown(
            f"""
            <div class="logo-squircle">{LOGO_SVG}</div>
            <h1 class="login-title">Selamat Datang</h1>
            <p class="login-subtitle">Masuk ke Smart Academic Scheduler</p>
            """,
            unsafe_allow_html=True,
        )

        role_choice = st.radio(
            "Peran Pengguna",
            [ROLE_ADMIN, ROLE_STUDENT],
            horizontal=True,
            label_visibility="collapsed",
            format_func=lambda r: "Admin Akademik" if r == ROLE_ADMIN else "Mahasiswa",
        )

        with st.form("login_form"):
            if role_choice == ROLE_ADMIN:
                username = st.text_input(
                    "Username Admin",
                    placeholder="Username Admin (contoh: admin)",
                    label_visibility="collapsed",
                )
                password = st.text_input(
                    "Kata Sandi",
                    type="password",
                    placeholder="Kata Sandi",
                    label_visibility="collapsed",
                )
            else:
                username = st.text_input(
                    "NIM / ID Mahasiswa",
                    placeholder="NIM / ID Mahasiswa (contoh: MHS001)",
                    label_visibility="collapsed",
                )
                password = st.text_input(
                    "Kata Sandi",
                    type="password",
                    placeholder="Kata Sandi (NIM atau mahasiswa123)",
                    label_visibility="collapsed",
                )

            c_rem, c_help = st.columns([1.2, 1])
            with c_rem:
                st.checkbox("Ingat saya", value=True, key="remember_me_demo")
            with c_help:
                st.markdown(
                    '<div style="text-align:right; padding-top:0.35rem; font-size:0.84rem; font-weight:600; color:#2563EB;">Sistem Penjadwalan EAS</div>',
                    unsafe_allow_html=True,
                )

            submitted = st.form_submit_button("Masuk  →", type="primary", width="stretch")
            if submitted:
                ok, user, msg = authenticate_user(db, role_choice, username, password)
                if ok and user:
                    st.session_state["current_user"] = user
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

        # Quick Demo Access Tiles (Neumorphic cards inspired by social tiles)
        st.markdown('<div class="login-divider">Atau Masuk Cepat (Demo)</div>', unsafe_allow_html=True)

        q1, q2, q3 = st.columns(3)
        with q1:
            if st.button("🛡️ Admin", width="stretch", key="quick_admin"):
                _quick_demo_login(db, ROLE_ADMIN, DEMO_ADMIN_USERNAME, DEMO_ADMIN_PASSWORD)
        with q2:
            if st.button("🎓 MHS001", width="stretch", key="quick_mhs1"):
                _quick_demo_login(db, ROLE_STUDENT, "MHS001", "MHS001")
        with q3:
            if st.button("🎓 MHS005", width="stretch", key="quick_mhs5"):
                _quick_demo_login(db, ROLE_STUDENT, "MHS005", "MHS005")

        with st.expander("Lihat Detail Kredensial Demo"):
            st.markdown(
                f"""
                - **Admin Akademik:** `{DEMO_ADMIN_USERNAME}` / `{DEMO_ADMIN_PASSWORD}`
                - **Mahasiswa Reguler:** `MHS001` (Andi Pratama — Sem. 2)
                - **Mahasiswa Retake Lintas Sem.:** `MHS005` (Eko Nugroho — Sem. 4), `MHS007` (Gilang Ramadhan — Sem. 6)
                - **Mahasiswa MK Terisolasi:** `MHS015` (Omar Syarif — Sem. 8)
                - **Kata sandi Mahasiswa:** NIM masing-masing atau `{DEMO_STUDENT_DEFAULT_PASSWORD}`.
                """
            )

        st.markdown(
            '<div class="login-footer">RENCANAKAN &nbsp;•&nbsp; JADWALKAN &nbsp;•&nbsp; BEBAS BENTROK</div>',
            unsafe_allow_html=True,
        )


def main() -> None:
    if "dark_mode" not in st.session_state:
        st.session_state["dark_mode"] = False

    inject_custom_css(dark_mode=st.session_state["dark_mode"])
    db = _init_app_data()

    current_user = st.session_state.get("current_user")
    if not current_user:
        _render_login_page(db)
        return

    role = current_user.get("role")

    # Sidebar
    with st.sidebar:
        sb_col1, sb_col2 = st.columns([1, 2.5])
        with sb_col1:
            st.markdown(f'<div class="logo-squircle-sm">{LOGO_SVG}</div>', unsafe_allow_html=True)
        with sb_col2:
            st.markdown(
                "<div style='font-weight:800; font-size:1.02rem; line-height:1.2; padding-top:0.2rem;'>Smart Academic<br/>Scheduler</div>",
                unsafe_allow_html=True,
            )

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
        is_dark = st.session_state.get("dark_mode", False)
        if st.button("☀️ Mode Terang" if is_dark else "🌙 Mode Gelap", width="stretch", key="toggle_theme_sidebar"):
            st.session_state["dark_mode"] = not is_dark
            st.rerun()

        if st.button("Keluar (Logout)", width="stretch"):
            for k in list(st.session_state.keys()):
                if k != "dark_mode":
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
