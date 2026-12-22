"""Admin Dashboard view."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from database.database import DatabaseManager
from src.data_processing import compute_dashboard_metrics, filter_df_by_term, get_term_label, get_term_semesters
from src.ui_theme import render_metric_card, render_page_header, status_badge_html


def render(db: DatabaseManager) -> None:
    active_term = db.get_metadata("active_term", "ganjil")
    term_label = get_term_label(active_term)

    render_page_header(
        f"Dashboard Admin Akademik — {term_label}",
        "Ringkasan kondisi data akademik Program Studi S1 Sains Data (SADA) ITS Kurikulum 2023–2028 pada periode semester aktif.",
    )

    m = compute_dashboard_metrics(db, term=active_term)
    text_color = "#0B1437"
    muted_color = "#64748B"
    grid_color = "rgba(148, 163, 184, 0.25)"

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

    # Charts (aligned glassmorphic cards with transparent canvas & rounded visuals)
    col_left, col_right = st.columns(2, gap="medium")

    with col_left:
        students_df = filter_df_by_term(db.get_students(), active_term, semester_col="semester")
        if not students_df.empty:
            grouped = (
                students_df.groupby(["angkatan", "semester"])
                .size()
                .reset_index(name="jumlah")
            )
            grouped["angkatan"] = grouped["angkatan"].astype(str)
            grouped["semester_label"] = grouped["semester"].apply(lambda s: f"Sem. {int(s)}")
            sem_order = [f"Sem. {i}" for i in get_term_semesters(active_term)]
            fig = px.bar(
                grouped,
                x="angkatan",
                y="jumlah",
                color="semester_label",
                category_orders={"semester_label": sem_order},
                barmode="group",
                text_auto=True,
                labels={
                    "angkatan": "Angkatan",
                    "jumlah": "Jumlah Mahasiswa",
                    "semester_label": "Semester",
                },
                color_discrete_sequence=["#2563EB", "#3B82F6", "#06B6D4", "#10B981", "#F59E0B", "#8B5CF6", "#EC4899"],
            )
            fig.update_traces(
                textposition="outside",
                textfont=dict(size=11, color=muted_color),
                marker_line_width=0,
            )
            fig.update_layout(
                title=dict(
                    text="<b>Distribusi Mahasiswa S1 Sains Data per Angkatan & Semester</b>",
                    font=dict(size=15, color=text_color),
                    x=0.02,
                    y=0.95,
                ),
                barcornerradius=8,
                bargap=0.28,
                bargroupgap=0.14,
                margin=dict(t=56, b=88, l=28, r=20),
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
                font=dict(color=text_color, family="Plus Jakarta Sans, sans-serif"),
                height=410,
                xaxis=dict(
                    showgrid=False,
                    linecolor=grid_color,
                    tickfont=dict(color=muted_color),
                    title_font=dict(color=muted_color, size=12),
                ),
                yaxis=dict(
                    showgrid=True,
                    gridcolor=grid_color,
                    griddash="dot",
                    zeroline=False,
                    dtick=1,
                    tickfont=dict(color=muted_color),
                    title_font=dict(color=muted_color, size=12),
                ),
                legend=dict(
                    title=None,
                    orientation="h",
                    yanchor="top",
                    y=-0.20,
                    xanchor="center",
                    x=0.5,
                    font=dict(size=11, color=muted_color),
                ),
            )
            st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        else:
            st.info("Belum ada data mahasiswa.")

    with col_right:
        enrollments_df = filter_df_by_term(db.get_enrollments(), active_term, semester_col="semester_offered")
        if not enrollments_df.empty:
            comp = (
                enrollments_df.groupby(["activity_type", "enrollment_status"])
                .size()
                .reset_index(name="jumlah")
            )
            act_map = {"course": "Kuliah", "exam": "Ujian"}
            stat_map = {"regular": "Reguler", "retake": "Mengulang"}
            comp["label"] = comp.apply(
                lambda r: f"{act_map.get(r['activity_type'], r['activity_type'])} — {stat_map.get(r['enrollment_status'], r['enrollment_status'])}",
                axis=1,
            )
            total_krs = int(comp["jumlah"].sum())

            fig2 = go.Figure(
                data=[
                    go.Pie(
                        labels=comp["label"],
                        values=comp["jumlah"],
                        hole=0.62,
                        textinfo="percent",
                        textposition="outside",
                        textfont=dict(size=12, color=text_color),
                        marker=dict(
                            colors=["#3B82F6", "#F59E0B", "#06B6D4", "#8B5CF6"],
                            line=dict(
                                color="#F7FAFF",
                                width=3,
                            ),
                        ),
                        hovertemplate="<b>%{label}</b><br>Jumlah: %{value} KRS (%{percent})<extra></extra>",
                    )
                ]
            )
            fig2.update_layout(
                title=dict(
                    text="<b>Komposisi KRS (Reguler vs Mengulang)</b>",
                    font=dict(size=15, color=text_color),
                    x=0.02,
                    y=0.95,
                ),
                annotations=[
                    dict(
                        text=f"<b>{total_krs}</b><br><span style='font-size:11px; color:{muted_color};'>Total KRS</span>",
                        x=0.5,
                        y=0.5,
                        font=dict(size=22, color=text_color),
                        showarrow=False,
                    )
                ],
                margin=dict(t=56, b=88, l=20, r=20),
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
                font=dict(color=text_color, family="Plus Jakarta Sans, sans-serif"),
                height=410,
                legend=dict(
                    orientation="h",
                    yanchor="top",
                    y=-0.14,
                    xanchor="center",
                    x=0.5,
                    font=dict(size=11, color=muted_color),
                ),
            )
            st.plotly_chart(fig2, width="stretch", config={"displayModeBar": False})
        else:
            st.info("Belum ada data KRS / enrollment.")

    st.write("")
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
            width="stretch",
            hide_index=True,
        )
    else:
        st.info("Belum ada pengaduan mahasiswa.")
