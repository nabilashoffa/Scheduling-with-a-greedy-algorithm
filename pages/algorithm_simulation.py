"""Interactive Step-by-Step Welsh–Powell Algorithm Simulation page."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from database.database import DatabaseManager
from src.data_processing import filter_df_by_term, get_term_label
from src.graph_builder import build_conflict_graph, build_graph_figure, compute_graph_layout
from src.greedy_algorithm import welsh_powell_coloring
from src.ui_theme import render_metric_card, render_page_header


def render(db: DatabaseManager) -> None:
    active_term = db.get_metadata("active_term", "ganjil")
    term_label = get_term_label(active_term)

    render_page_header(
        f"Simulasi Algoritma Welsh–Powell — {term_label}",
        "Telusuri setiap langkah eksekusi aktual algoritma Greedy Graph Coloring (Welsh–Powell) pada periode semester aktif.",
    )

    activity_type = st.radio(
        "Konteks Graf untuk Simulasi",
        ["course", "exam"],
        horizontal=True,
        format_func=lambda x: "Jadwal Kuliah (course)" if x == "course" else "Jadwal Ujian (exam)",
        key="sim_activity_type",
    )

    enrollments_df = filter_df_by_term(db.get_enrollments(activity_type=activity_type), active_term, semester_col="semester_offered")
    courses_df = filter_df_by_term(db.get_courses(), active_term, semester_col="semester_offered")
    G = build_conflict_graph(enrollments_df, courses_df, activity_type=activity_type)

    if G.number_of_nodes() == 0:
        st.warning("Tidak ada mata kuliah terdaftar untuk aktivitas ini. Tambahkan data KRS terlebih dahulu.")
        return

    wp_res = welsh_powell_coloring(G)
    total_steps = len(wp_res.steps)

    state_key = f"sim_step_{activity_type}"
    if state_key not in st.session_state:
        st.session_state[state_key] = 0
    if st.session_state[state_key] > total_steps:
        st.session_state[state_key] = total_steps

    # Controls
    b1, b2, b3, b4, b5 = st.columns([1, 1, 1, 1.2, 2])
    with b1:
        if st.button("⏮ Reset", width='stretch'):
            st.session_state[state_key] = 0
            st.rerun()
    with b2:
        if st.button("◀ Sebelumnya", width='stretch', disabled=st.session_state[state_key] <= 0):
            st.session_state[state_key] -= 1
            st.rerun()
    with b3:
        if st.button("Berikutnya ▶", width='stretch', disabled=st.session_state[state_key] >= total_steps):
            st.session_state[state_key] += 1
            st.rerun()
    with b4:
        if st.button("⏩ Jalankan Semua", type="primary", width='stretch'):
            st.session_state[state_key] = total_steps
            st.rerun()
    with b5:
        st.progress(st.session_state[state_key] / max(1, total_steps), text=f"Langkah {st.session_state[state_key]} dari {total_steps}")

    current_idx = st.session_state[state_key]
    pos = compute_graph_layout(G)

    if current_idx == 0:
        current_coloring = {}
        highlight = None
        current_step = None
    else:
        current_step = wp_res.steps[current_idx - 1]
        current_coloring = current_step.coloring_snapshot
        highlight = current_step.vertex

    # Visual + Step explanation side-by-side
    col_graph, col_info = st.columns([1.45, 1])

    with col_graph:
        fig = build_graph_figure(
            G=G,
            coloring=current_coloring,
            highlight_vertex=highlight,
            pos=pos,
            title=f"Keadaan Graf — Langkah {current_idx}/{total_steps}",
        )
        st.plotly_chart(fig, width='stretch')

    with col_info:
        st.subheader("Detail Langkah Aktif")
        if current_step is None:
            st.info(
                "Simulasi siap dimulai. Algoritma telah mengurutkan simpul berdasarkan derajat menurun "
                "(dengan pemecah seri deterministik berdasarkan `course_id`). Klik **Berikutnya ▶** untuk memulai pewarnaan."
            )
            order_df = pd.DataFrame(
                [
                    {"Urutan": i + 1, "Kode MK": v, "Derajat": d}
                    for i, (v, d) in enumerate(wp_res.sorted_vertices)
                ]
            )
            st.dataframe(order_df, width='stretch', hide_index=True, height=340)
        else:
            st.markdown(
                f"""
                <div class="info-card">
                    <div><strong>Langkah #{current_step.step_number}</strong></div>
                    <div style="font-size:1.15rem; font-weight:700; color:#1E40AF; margin:0.25rem 0;">
                        {current_step.vertex} — {current_step.course_name}
                    </div>
                    <div><strong>Derajat Konflik:</strong> {current_step.degree}</div>
                    <div><strong>Simpul Tetangga:</strong> {', '.join(current_step.neighbors) if current_step.neighbors else 'Tidak ada (terisolasi)'}</div>
                    <div><strong>Warna Terpakai Tetangga:</strong> {', '.join([f'Slot {c + 1}' for c in current_step.used_neighbor_colors]) if current_step.used_neighbor_colors else 'Belum ada'}</div>
                    <div style="margin-top:0.5rem;"><strong>Warna Terpilih:</strong> <span class="badge badge-blue">Slot {current_step.selected_color + 1}</span></div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.markdown("**Penjelasan Keputusan Algoritma:**")
            st.write(current_step.explanation)

            if current_idx == total_steps:
                if wp_res.is_valid:
                    st.success(
                        f"Seluruh {total_steps} simpul selesai diwarnai tanpa konflik menggunakan **{wp_res.num_colors} warna/slot**. "
                        "(Catatan: Greedy Welsh–Powell menjamin pewarnaan bebas bentrok, namun tidak selalu menjamin jumlah slot minimum global pada semua graf umum.)"
                    )
                else:
                    st.error(f"Terdeteksi konflik pewarnaan: {wp_res.conflicts}")

    # Full execution trace table up to current step
    st.subheader("Riwayat Eksekusi Welsh–Powell")
    if current_idx > 0:
        trace_rows = []
        for s in wp_res.steps[:current_idx]:
            trace_rows.append(
                {
                    "Langkah": s.step_number,
                    "Simpul (MK)": f"{s.vertex} - {s.course_name}",
                    "Derajat": s.degree,
                    "Tetangga": ", ".join(s.neighbors) if s.neighbors else "-",
                    "Warna Tetangga": ", ".join([f"Slot {c + 1}" for c in s.used_neighbor_colors]) if s.used_neighbor_colors else "-",
                    "Warna Dipilih": f"Slot {s.selected_color + 1}",
                }
            )
        st.dataframe(pd.DataFrame(trace_rows), width='stretch', hide_index=True)
    else:
        st.caption("Belum ada langkah yang dieksekusi.")
