"""Enrollment (KRS) Management page for Admin Akademik."""

from __future__ import annotations

import streamlit as st

from database.database import DatabaseManager
from src.data_processing import annotate_enrollments, filter_df_by_term, get_term_label
from src.ui_theme import render_page_header
from src.validation import check_mandatory_sem4_rule, check_term_parity_rule


def render(db: DatabaseManager) -> None:
    active_term = db.get_metadata("active_term", "ganjil")
    term_label = get_term_label(active_term)

    render_page_header(
        f"Manajemen KRS / Enrollment — {term_label}",
        "Kelola relasi aktual mahasiswa–mata kuliah (reguler, mengulang, maupun lintas semester) pada periode semester aktif.",
    )

    students_df = db.get_students()
    courses_df = filter_df_by_term(db.get_courses(), active_term, semester_col="semester_offered")
    enrollments_df = annotate_enrollments(
        filter_df_by_term(db.get_enrollments(), active_term, semester_col="semester_offered")
    )

    tab_list, tab_add, tab_del = st.tabs(["Daftar KRS", "Tambah / Ubah KRS", "Hapus KRS"])

    with tab_list:
        c1, c2, c3, c4 = st.columns([2, 1, 1, 1])
        with c1:
            q = st.text_input("Cari Mahasiswa / Mata Kuliah", placeholder="NIM, nama, atau kode MK")
        with c2:
            act_filter = st.selectbox("Aktivitas", ["Semua", "course", "exam"], format_func=lambda x: {"Semua": "Semua", "course": "Kuliah (course)", "exam": "Ujian (exam)"}[x])
        with c3:
            status_filter = st.selectbox("Status", ["Semua", "regular", "retake"], format_func=lambda x: {"Semua": "Semua", "regular": "Reguler", "retake": "Mengulang (retake)"}[x])
        with c4:
            cross_only = st.checkbox("Lintas Semester Saja")

        df = enrollments_df.copy()
        if not df.empty:
            if q.strip():
                ql = q.strip().lower()
                df = df[
                    df["student_id"].str.lower().str.contains(ql)
                    | df["student_name"].fillna("").str.lower().str.contains(ql)
                    | df["course_id"].str.lower().str.contains(ql)
                    | df["course_name"].fillna("").str.lower().str.contains(ql)
                ]
            if act_filter != "Semua":
                df = df[df["activity_type"] == act_filter]
            if status_filter != "Semua":
                df = df[df["enrollment_status"] == status_filter]
            if cross_only:
                df = df[df["lintas_semester"] == True]  # noqa: E712

        st.caption(f"Menampilkan {len(df)} dari {len(enrollments_df)} catatan KRS.")
        if not df.empty:
            show_cols = [
                "student_id",
                "student_name",
                "angkatan",
                "student_semester",
                "course_id",
                "course_name",
                "semester_offered",
                "activity_type",
                "enrollment_status",
                "lintas_semester",
            ]
            st.dataframe(
                df[show_cols].rename(
                    columns={
                        "student_id": "NIM",
                        "student_name": "Nama Mahasiswa",
                        "angkatan": "Angkatan",
                        "student_semester": "Sem. Mhs",
                        "course_id": "Kode MK",
                        "course_name": "Mata Kuliah",
                        "semester_offered": "Sem. MK",
                        "activity_type": "Aktivitas",
                        "enrollment_status": "Status",
                        "lintas_semester": "Lintas Semester",
                    }
                ),
                width='stretch',
                hide_index=True,
            )
        else:
            st.info("Tidak ada catatan KRS yang cocok dengan filter.")

    with tab_add:
        if students_df.empty or courses_df.empty:
            st.warning("Pastikan data Mahasiswa dan Mata Kuliah sudah tersedia sebelum menambahkan KRS.")
        else:
            st.info(
                "Sistem mendukung pengambilan mata kuliah lintas semester maupun mengulang (retake). "
                "**Aturan SADA ITS:** Mata kuliah wajib **Biologi (`SB234101`), Kalkulus 1 (`SM234101`), "
                "Fisika Mekanika (`SF234103`), dan Kalkulus 2 (`SM234201`)** harus sudah lulus maksimal pada **Semester 4**."
            )
            with st.form("add_enrollment_form"):
                c1, c2 = st.columns(2)
                s_opts = [f"{r['student_id']} — {r['student_name']} (Sem {r['semester']})" for _, r in students_df.iterrows()]
                c_opts = [f"{r['course_id']} — {r['course_name']} (Sem {r['semester_offered']})" for _, r in courses_df.iterrows()]
                with c1:
                    sel_s = st.selectbox("Pilih Mahasiswa *", s_opts)
                    sel_act = st.selectbox("Jenis Aktivitas *", ["course", "exam"], format_func=lambda x: "Kuliah (course)" if x == "course" else "Ujian (exam)")
                with c2:
                    sel_c = st.selectbox("Pilih Mata Kuliah *", c_opts)
                    sel_status = st.selectbox("Status Pengambilan *", ["regular", "retake"], format_func=lambda x: "Reguler (regular)" if x == "regular" else "Mengulang (retake)")

                if st.form_submit_button("Simpan KRS / Enrollment", type="primary"):
                    sid = sel_s.split(" — ")[0]
                    cid = sel_c.split(" — ")[0]
                    stu = db.get_student(sid)
                    crs = db.get_course(cid)
                    stu_sem = int(stu["semester"]) if stu else 1
                    crs_sem = int(crs["semester_offered"]) if crs else 1
                    allowed_sem4, rule_msg = check_mandatory_sem4_rule(cid, stu_sem)
                    allowed_parity, parity_msg = check_term_parity_rule(crs_sem, active_term)
                    if not allowed_parity:
                        st.error(parity_msg)
                    elif not allowed_sem4:
                        st.error(rule_msg)
                    else:
                        db.upsert_enrollment(sid, cid, sel_act, sel_status)
                        st.success(f"KRS berhasil disimpan: {sid} → {cid} ({sel_act}, {sel_status}).")
                        st.rerun()

    with tab_del:
        if enrollments_df.empty:
            st.info("Belum ada data KRS untuk dihapus.")
        else:
            e_opts = [
                f"{r['student_id']} | {r['course_id']} ({r['course_name']}) | {r['activity_type']} | {r['enrollment_status']}"
                for _, r in enrollments_df.iterrows()
            ]
            del_opt = st.selectbox("Pilih Catatan KRS untuk Dihapus", e_opts)
            parts = del_opt.split(" | ")
            sid = parts[0]
            cid = parts[1].split(" (")[0]
            act = parts[2]
            if st.button("Hapus Catatan KRS", type="primary"):
                db.delete_enrollment(sid, cid, act)
                st.success(f"KRS ({sid}, {cid}, {act}) berhasil dihapus.")
                st.rerun()
