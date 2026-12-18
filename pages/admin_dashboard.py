"""Admin Dashboard view."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from database.database import DatabaseManager
from src.data_processing import compute_dashboard_metrics
from src.ui_theme import render_metric_card, render_page_header, status_badge_html


def render(db: DatabaseManager) -> None:
    render_page_header(
        "Dashboard Admin Akademik",
        "Ringkasan kondisi data akademik, graf konflik, status publikasi jadwal, dan pengaduan mahasiswa secara aktual.",
    )

    m = compute_dashboard_metrics(db)

    # Row 1: Primary academic metrics
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_metric_card("Total Mahasiswa", m["total_students"], "Terdaftar di sistem")
    with c2:
        render_metric_card("Total Mata Kuliah", m["total_courses"], "Kurikulum aktif")
    with c3:
        render_metric_card("Total Enrollment (KRS)", m["total_enrollments"], "Kuliah & Ujian")
    with c4:
        render_metric_card(
            "Total Sisi Konflik",
            m["total_conflict_edges"],
            f"Kuliah: {m['course_conflict_edges']} | Ujian: {m['exam_conflict_edges']}",
        )

    st.write("")

    # Row 2: Scheduling & Complaint metrics
    c5, c6, c7, c8 = st.columns(4)
    with c5:
        render_metric_card(
            "Slot Jadwal Terpakai",
            m["total_slots_used"],
            f"Kuliah: {m['course_slots_used']} | Ujian: {m['exam_slots_used']}",
        )
    with c6:
        render_metric_card("Pengaduan Pending", m["pending_complaints"], f"Under Review: {m['under_review_complaints']}")
    with c7:
        render_metric_card("Pengaduan Approved", m["approved_complaints"], "Siap dijadwal ulang")
    with c8:
        render_metric_card("Pengaduan Resolved", m["resolved_complaints"], f"Ditolak: {m['rejected_complaints']}")

    st.write("")

    # Publication status bar
    st.markdown(
        f"""
        <div class="info-card">
            <strong>Status Publikasi Jadwal:</strong> &nbsp;&nbsp;
            Jadwal Kuliah: {status_badge_html(m['course_schedule_status'])} &nbsp;&nbsp;|&nbsp;&nbsp;
            Jadwal Ujian: {status_badge_html(m['exam_schedule_status'])}
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Charts
    col_left, col_right = st.columns(2)

    with col_left:
        students_df = db.get_students()
        st.subheader("Distribusi Mahasiswa per Angkatan & Prodi")
        if not students_df.empty:
            grouped = (
                students_df.groupby(["angkatan", "program_studi"])
                .size()
                .reset_index(name="jumlah")
            )
            grouped["angkatan"] = grouped["angkatan"].astype(str)
            fig = px.bar(
                grouped,
                x="angkatan",
                y="jumlah",
                color="program_studi",
                barmode="group",
                labels={"angkatan": "Angkatan", "jumlah": "Jumlah Mahasiswa", "program_studi": "Program Studi"},
                color_discrete_sequence=["#1E40AF", "#0891B2", "#059669", "#D97706"],
            )
            fig.update_layout(
                margin=dict(t=20, b=20, l=20, r=20),
                plot_bgcolor="#FFFFFF",
                paper_bgcolor="#FFFFFF",
                height=340,
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            )
            st.plotly_chart(fig, width='stretch')
        else:
            st.info("Belum ada data mahasiswa.")

    with col_right:
        enrollments_df = db.get_enrollments()
        st.subheader("Komposisi KRS (Reguler vs Mengulang)")
        if not enrollments_df.empty:
            comp = (
                enrollments_df.groupby(["activity_type", "enrollment_status"])
                .size()
                .reset_index(name="jumlah")
            )
            comp["activity_type"] = comp["activity_type"].map({"course": "Kuliah", "exam": "Ujian"}).fillna(comp["activity_type"])
            comp["enrollment_status"] = comp["enrollment_status"].map({"regular": "Reguler", "retake": "Mengulang"}).fillna(comp["enrollment_status"])
            fig2 = px.bar(
                comp,
                x="activity_type",
                y="jumlah",
                color="enrollment_status",
                barmode="stack",
                labels={"activity_type": "Jenis Aktivitas", "jumlah": "Jumlah KRS", "enrollment_status": "Status"},
                color_discrete_sequence=["#1E40AF", "#D97706"],
            )
            fig2.update_layout(
                margin=dict(t=20, b=20, l=20, r=20),
                plot_bgcolor="#FFFFFF",
                paper_bgcolor="#FFFFFF",
                height=340,
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            )
            st.plotly_chart(fig2, width='stretch')
        else:
            st.info("Belum ada data KRS / enrollment.")

    # Recent complaints preview
    st.subheader("Pengaduan Mahasiswa Terbaru")
    complaints_df = db.get_complaints()
    if not complaints_df.empty:
        show_cols = ["complaint_id", "student_id", "student_name", "course_id", "complaint_type", "status", "created_at"]
        st.dataframe(
            complaints_df[show_cols].head(8).rename(
                columns={
                    "complaint_id": "ID Pengaduan",
                    "student_id": "NIM",
                    "student_name": "Nama Mahasiswa",
                    "course_id": "Kode MK",
                    "complaint_type": "Kategori",
                    "status": "Status",
                    "created_at": "Tanggal",
                }
            ),
            width='stretch',
            hide_index=True,
        )
    else:
        st.info("Belum ada pengaduan mahasiswa.")
