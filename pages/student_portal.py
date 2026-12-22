"""Student Portal page with strict personal data isolation."""

from __future__ import annotations

from typing import Any, Dict

import streamlit as st

from database.database import DatabaseManager
from src.authentication import enforce_student_access
from src.complaint_manager import COMPLAINT_CATEGORIES
from src.data_processing import annotate_enrollments, dataframe_to_csv_bytes, get_term_label, get_term_semesters
from src.schedule_generator import build_timetable_matrix
from src.ui_theme import render_metric_card, render_page_header, status_badge_html


def render(db: DatabaseManager, current_user: Dict[str, Any]) -> None:
    # Enforce strict isolation: student may ONLY read their own student_id
    target_id = str(current_user.get("student_id") or "")
    student_id = enforce_student_access(current_user, target_id)
    student = db.get_student(student_id)

    if not student:
        st.error("Data profil mahasiswa tidak ditemukan.")
        return

    active_term = db.get_metadata("active_term", "ganjil")
    term_label = get_term_label(active_term)

    render_page_header(
        f"Portal Mahasiswa — {student['student_name']}",
        f"Periode Akademik Aktif: {term_label}. Akses profil akademik, KRS, jadwal kuliah/ujian pribadi, serta layanan pengaduan.",
    )

    if int(student["semester"]) not in get_term_semesters(active_term):
        st.info(
            f"Periode akademik aktif saat ini adalah **{term_label}**, sedangkan Anda terdaftar di **Semester {student['semester']}**. "
            "Jadwal untuk semester Anda akan tampil ketika Admin Akademik mengaktifkan periode semester yang sesuai."
        )

    # Profile summary cards
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_metric_card("NIM / ID Mahasiswa", student["student_id"], student["program_studi"])
    with c2:
        render_metric_card("Angkatan", student["angkatan"], f"Semester {student['semester']}")

    enr_all = annotate_enrollments(db.get_enrollments(student_id=student_id))
    course_enr = enr_all[enr_all["activity_type"] == "course"] if not enr_all.empty else enr_all
    retake_cnt = int((course_enr["enrollment_status"] == "retake").sum()) if not course_enr.empty else 0

    with c3:
        render_metric_card("Mata Kuliah Diambil", len(course_enr), f"Mengulang: {retake_cnt} MK")

    my_complaints = db.get_complaints(student_id=student_id)
    with c4:
        render_metric_card("Pengaduan Saya", len(my_complaints), "Riwayat laporan jadwal")

    st.write("")

    tab_sched, tab_krs, tab_complaint = st.tabs(
        ["Jadwal Kuliah & Ujian Saya", "Daftar KRS Saya", "Ajukan & Pantau Pengaduan"]
    )

    # ------------------------------------------------------------------
    # TAB 1: Personal Course & Exam Schedule
    # ------------------------------------------------------------------
    with tab_sched:
        course_pub_status = db.get_metadata("course_schedule_status", "Belum Dibuat")
        exam_pub_status = db.get_metadata("exam_schedule_status", "Belum Dibuat")

        st.subheader("Jadwal Kuliah Pribadi")
        if course_pub_status != "Published":
            st.info("Jadwal Kuliah belum dipublikasikan oleh Admin Akademik. Silakan periksa kembali secara berkala.")
        else:
            my_course_sched = db.get_student_schedule(student_id, activity_type="course", published_only=True)
            if my_course_sched.empty:
                st.info("Anda belum memiliki jadwal kuliah yang terdaftar.")
            else:
                st.download_button(
                    "Unduh Jadwal Kuliah Saya (CSV)",
                    data=dataframe_to_csv_bytes(my_course_sched),
                    file_name=f"jadwal_kuliah_{student_id}.csv",
                    mime="text/csv",
                )
                grid_c = build_timetable_matrix(my_course_sched)
                if not grid_c.empty:
                    st.markdown("**Tampilan Timetable Mingguan (Kuliah):**")
                    st.dataframe(grid_c, width='stretch')
                st.markdown("**Rincian Jadwal Kuliah:**")
                st.dataframe(
                    my_course_sched[
                        ["course_id", "course_name", "sks", "enrollment_status", "day", "start_time", "end_time", "slot_id"]
                    ].rename(
                        columns={
                            "course_id": "Kode MK",
                            "course_name": "Mata Kuliah",
                            "sks": "SKS",
                            "enrollment_status": "Status",
                            "day": "Hari",
                            "start_time": "Mulai",
                            "end_time": "Selesai",
                            "slot_id": "Slot",
                        }
                    ),
                    width='stretch',
                    hide_index=True,
                )

        st.divider()
        st.subheader("Jadwal Ujian Pribadi")
        if exam_pub_status != "Published":
            st.info("Jadwal Ujian belum dipublikasikan oleh Admin Akademik.")
        else:
            my_exam_sched = db.get_student_schedule(student_id, activity_type="exam", published_only=True)
            if my_exam_sched.empty:
                st.info("Anda belum memiliki jadwal ujian yang terdaftar.")
            else:
                st.download_button(
                    "Unduh Jadwal Ujian Saya (CSV)",
                    data=dataframe_to_csv_bytes(my_exam_sched),
                    file_name=f"jadwal_ujian_{student_id}.csv",
                    mime="text/csv",
                )
                grid_e = build_timetable_matrix(my_exam_sched)
                if not grid_e.empty:
                    st.markdown("**Tampilan Timetable Ujian:**")
                    st.dataframe(grid_e, width='stretch')
                st.dataframe(
                    my_exam_sched[
                        ["course_id", "course_name", "enrollment_status", "day", "start_time", "end_time", "slot_id"]
                    ].rename(
                        columns={
                            "course_id": "Kode MK",
                            "course_name": "Mata Kuliah",
                            "enrollment_status": "Status",
                            "day": "Hari",
                            "start_time": "Mulai",
                            "end_time": "Selesai",
                            "slot_id": "Slot",
                        }
                    ),
                    width='stretch',
                    hide_index=True,
                )

    # ------------------------------------------------------------------
    # TAB 2: Enrolled Courses
    # ------------------------------------------------------------------
    with tab_krs:
        st.subheader("Daftar Mata Kuliah Terdaftar (KRS)")
        if enr_all.empty:
            st.info("Belum ada catatan KRS untuk akun Anda.")
        else:
            st.dataframe(
                enr_all[
                    ["course_id", "course_name", "semester_offered", "activity_type", "enrollment_status", "lintas_semester"]
                ].rename(
                    columns={
                        "course_id": "Kode MK",
                        "course_name": "Nama Mata Kuliah",
                        "semester_offered": "Sem. Penawaran",
                        "activity_type": "Aktivitas",
                        "enrollment_status": "Status Pengambilan",
                        "lintas_semester": "Lintas Semester",
                    }
                ),
                width='stretch',
                hide_index=True,
            )

    # ------------------------------------------------------------------
    # TAB 3: Complaint Submission & Status History
    # ------------------------------------------------------------------
    with tab_complaint:
        col_form, col_hist = st.columns([1, 1.3])

        with col_form:
            st.subheader("Ajukan Pengaduan Jadwal")
            courses_df = db.get_courses()
            course_opts = [f"{r['course_id']} — {r['course_name']}" for _, r in courses_df.iterrows()]
            with st.form("student_complaint_form", clear_on_submit=True):
                sel_course = st.selectbox("Mata Kuliah Terkait *", course_opts)
                comp_cat = st.selectbox("Kategori Pengaduan *", COMPLAINT_CATEGORIES)
                comp_desc = st.text_area(
                    "Deskripsi Masalah *",
                    placeholder="Jelaskan secara singkat kendala jadwal atau KRS yang Anda alami...",
                    height=120,
                )
                if st.form_submit_button("Kirim Pengaduan", type="primary"):
                    if not comp_desc.strip():
                        st.error("Deskripsi pengaduan wajib diisi.")
                    else:
                        cid = sel_course.split(" — ")[0]
                        new_cmp_id = db.create_complaint(student_id, cid, comp_cat, comp_desc.strip())
                        st.success(f"Pengaduan berhasil dikirim dengan ID **{new_cmp_id}**. Admin Akademik akan memverifikasi laporan Anda.")
                        st.rerun()

        with col_hist:
            st.subheader("Status & Tanggapan Pengaduan Saya")
            if my_complaints.empty:
                st.info("Anda belum pernah mengirimkan pengaduan.")
            else:
                for _, r in my_complaints.iterrows():
                    st.markdown(
                        f"""
                        <div class="info-card">
                            <div><strong>{r['complaint_id']}</strong> — {r['course_id']} ({r.get('course_name', '-')}) &nbsp; {status_badge_html(r['status'])}</div>
                            <div style="font-size:0.82rem; color:#64748B; margin-top:0.2rem;">{r['complaint_type']} • {r['created_at']}</div>
                            <p style="margin:0.45rem 0 0.35rem 0; color:#1E293B;">{r['description']}</p>
                            <div style="font-size:0.85rem; color:#1E40AF;"><strong>Tanggapan Admin:</strong> {r['admin_notes'] if r['admin_notes'] else 'Menunggu verifikasi Admin Akademik.'}</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
