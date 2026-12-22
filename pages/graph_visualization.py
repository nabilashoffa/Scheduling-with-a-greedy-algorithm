"""Conflict Graph Visualization page."""

from __future__ import annotations

import streamlit as st

from database.database import DatabaseManager
from src.data_processing import dataframe_to_csv_bytes, filter_df_by_term, get_term_label
from src.graph_builder import (
    build_conflict_graph,
    build_graph_figure,
    get_conflict_edges_df,
    get_graph_summary,
    get_vertex_degrees_df,
)
from src.ui_theme import render_metric_card, render_page_header


def render(db: DatabaseManager) -> None:
    active_term = db.get_metadata("active_term", "ganjil")
    term_label = get_term_label(active_term)

    render_page_header(
        f"Graf Konflik Akademik — {term_label}",
        "Konstruksi dan visualisasi graf konflik terpisah untuk jadwal Kuliah (course) dan Ujian (exam) pada periode semester aktif.",
    )

    c_act, c_lay, c_opt = st.columns([1.6, 1.4, 1.5])
    with c_act:
        activity_type = st.radio(
            "Pilih Konteks Penjadwalan",
            ["course", "exam"],
            horizontal=True,
            format_func=lambda x: "Jadwal Kuliah (course)" if x == "course" else "Jadwal Ujian (exam)",
        )
    with c_lay:
        layout_mode = st.selectbox(
            "Tata Letak Graf",
            ["circular", "slot_columns", "kamada_kawai"],
            format_func=lambda x: {
                "circular": "Melingkar Rapi (Otomatis)",
                "slot_columns": "Tersusun per Slot Waktu",
                "kamada_kawai": "Klaster Terstruktur",
            }[x],
        )
    with c_opt:
        st.write("")
        include_empty = st.checkbox("Tampilkan MK tanpa mahasiswa (derajat 0)", value=False)

    enrollments_df = filter_df_by_term(db.get_enrollments(activity_type=activity_type), active_term, semester_col="semester_offered")
    courses_df = filter_df_by_term(db.get_courses(), active_term, semester_col="semester_offered")
    sched_df = filter_df_by_term(db.get_schedule(activity_type=activity_type), active_term, semester_col="semester_offered")

    G = build_conflict_graph(
        enrollments_df=enrollments_df,
        courses_df=courses_df,
        activity_type=activity_type,
        include_empty_courses=include_empty,
    )
    summary = get_graph_summary(G)

    coloring = None
    slot_labels = {}
    if not sched_df.empty:
        coloring = {str(r["course_id"]): int(r["color_index"]) for _, r in sched_df.iterrows()}
        for _, r in sched_df.iterrows():
            c_idx = int(r["color_index"])
            slot_labels[c_idx] = f"Slot {c_idx + 1}: {r['day']} {r['start_time']}–{r['end_time']}"

    m1, m2, m3, m4 = st.columns(4)
    with m1:
        render_metric_card("Jumlah Simpul (Mata Kuliah)", summary["num_vertices"])
    with m2:
        render_metric_card("Jumlah Sisi Konflik", summary["num_edges"])
    with m3:
        render_metric_card("Derajat Maksimum", summary["max_degree"], f"Rata-rata: {summary['avg_degree']}")
    with m4:
        render_metric_card("Simpul Terisolasi", summary["num_isolated"], f"Kepadatan Graf: {summary['density']}")

    st.write("")

    label_act = "Kuliah" if activity_type == "course" else "Ujian"
    fig = build_graph_figure(
        G=G,
        coloring=coloring,
        slot_labels=slot_labels,
        layout_mode=layout_mode,
        title=f"Visualisasi Graf Konflik — {label_act} ({summary['num_vertices']} Simpul, {summary['num_edges']} Sisi)",
    )
    st.plotly_chart(fig, width='stretch', config={"displayModeBar": False})

    st.caption(
        "Catatan: Graf Kuliah dan Graf Ujian dibangun secara terpisah sehingga aktivitas kuliah dan ujian tidak saling menciptakan konflik."
    )

    tab_deg, tab_edges = st.tabs(["Tabel Derajat Simpul", "Daftar Sisi Konflik & Ekspor"])

    with tab_deg:
        deg_df = get_vertex_degrees_df(G, coloring=coloring)
        if not deg_df.empty:
            st.dataframe(
                deg_df.rename(
                    columns={
                        "course_id": "Kode MK",
                        "course_name": "Nama Mata Kuliah",
                        "enrolled_students": "Jml Mahasiswa",
                        "degree": "Derajat Konflik",
                        "neighbors": "Tetangga Konflik",
                        "color_slot": "Slot Jadwal Saat Ini",
                    }
                ),
                width='stretch',
                hide_index=True,
            )
        else:
            st.info("Belum ada simpul mata kuliah pada konteks ini.")

    with tab_edges:
        edges_df = get_conflict_edges_df(G)
        if not edges_df.empty:
            st.download_button(
                label=f"Unduh Laporan Konflik {label_act} (CSV)",
                data=dataframe_to_csv_bytes(edges_df),
                file_name=f"laporan_konflik_{activity_type}.csv",
                mime="text/csv",
            )
            st.dataframe(
                edges_df.rename(
                    columns={
                        "course_a": "MK A",
                        "course_a_name": "Nama MK A",
                        "course_b": "MK B",
                        "course_b_name": "Nama MK B",
                        "shared_student_count": "Jml Mhs Bersama",
                        "shared_students": "Daftar NIM Bersama",
                    }
                ),
                width='stretch',
                hide_index=True,
            )
        else:
            st.success("Tidak terdapat sisi konflik pada graf ini (seluruh mata kuliah dapat dijadwalkan pada 1 slot).")
