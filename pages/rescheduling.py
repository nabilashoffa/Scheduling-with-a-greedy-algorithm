"""Smart Incremental Rescheduling & Revision History page for Admin Akademik."""

from __future__ import annotations

import streamlit as st

from database.database import DatabaseManager
from src.data_processing import dataframe_to_csv_bytes, filter_df_by_term, get_term_label
from src.graph_builder import build_conflict_graph, build_graph_figure
from src.rescheduling import approve_and_apply_revision, run_rescheduling_from_db
from src.schedule_generator import sort_time_slots, verify_schedule_conflict_free
from src.ui_theme import render_metric_card, render_page_header


def render(db: DatabaseManager) -> None:
    active_term = db.get_metadata("active_term", "ganjil")
    term_label = get_term_label(active_term)

    render_page_header(
        f"Smart Rescheduling — {term_label}",
        "Revisi jadwal secara terarah pada periode semester aktif dengan meminimalkan perubahan pada mata kuliah yang tidak terdampak.",
    )

    st.info(
        "**Perbedaan Algoritma:** Penjadwalan awal menggunakan **Welsh–Powell Greedy Graph Coloring**. "
        "Modul Smart Rescheduling ini menggunakan prosedur revisi inkremental terpisah untuk mempertahankan "
        "penugasan jadwal yang tidak terdampak semaksimal mungkin, dan hanya memperluas ke simpul tetangga apabila solusi lokal tidak tersedia."
    )

    tab_rev, tab_hist = st.tabs(["Simulasi & Persetujuan Revisi", "Riwayat Revisi Jadwal"])

    with tab_rev:
        prefill_act = st.session_state.get("resched_prefill_activity", "course")
        prefill_complaint = st.session_state.get("resched_prefill_complaint", "")
        prefill_courses = st.session_state.get("resched_prefill_courses", [])

        act_index = 0 if prefill_act == "course" else 1
        activity_type = st.radio(
            "Konteks Jadwal yang Direvisi",
            ["course", "exam"],
            index=act_index,
            horizontal=True,
            format_func=lambda x: "Jadwal Kuliah (course)" if x == "course" else "Jadwal Ujian (exam)",
        )

        current_sched = filter_df_by_term(db.get_schedule(activity_type=activity_type), active_term, semester_col="semester_offered")
        enrollments_df = filter_df_by_term(db.get_enrollments(activity_type=activity_type), active_term, semester_col="semester_offered")
        courses_df = filter_df_by_term(db.get_courses(), active_term, semester_col="semester_offered")
        G = build_conflict_graph(enrollments_df, courses_df, activity_type=activity_type)

        if G.number_of_nodes() == 0:
            st.warning("Tidak ada mata kuliah terdaftar pada konteks ini.")
            return

        ok_curr, curr_conflicts = verify_schedule_conflict_free(current_sched, enrollments_df, courses_df, activity_type)
        if not ok_curr:
            st.error(
                f"Terdeteksi konflik pada jadwal saat ini akibat pembaruan data KRS: {curr_conflicts}. "
                "Jalankan Smart Rescheduling di bawah untuk mencari solusi revisi minimal."
            )
        else:
            st.success("Jadwal saat ini terverifikasi bebas bentrok. Anda tetap dapat mensimulasikan pemindahan mata kuliah terdampak.")

        # Select related complaint (optional)
        complaints_df = db.get_complaints()
        comp_options = ["(Tanpa Pengaduan Tertaut)"]
        if not complaints_df.empty:
            for _, r in complaints_df.iterrows():
                comp_options.append(f"{r['complaint_id']} — {r['student_id']} | {r['course_id']} [{r['status']}]")

        default_comp_idx = 0
        if prefill_complaint:
            for i, opt in enumerate(comp_options):
                if opt.startswith(prefill_complaint):
                    default_comp_idx = i
                    break

        c1, c2 = st.columns([1.2, 1.8])
        with c1:
            sel_comp_opt = st.selectbox("Tautkan Pengaduan (Opsional)", comp_options, index=default_comp_idx)
            linked_complaint_id = "" if sel_comp_opt.startswith("(") else sel_comp_opt.split(" — ")[0]

        with c2:
            all_course_nodes = sorted(list(G.nodes()))
            default_courses = [c for c in prefill_courses if c in all_course_nodes]
            if not default_courses and curr_conflicts:
                default_courses = sorted({c for pair in curr_conflicts for c in pair if c in all_course_nodes})
            selected_affected = st.multiselect(
                "Pilih Mata Kuliah Terdampak",
                options=all_course_nodes,
                default=default_courses,
                format_func=lambda cid: f"{cid} — {G.nodes[cid].get('course_name', cid)}",
            )

        reason = st.text_input(
            "Alasan Revisi Jadwal *",
            value=f"Tindak lanjut pengaduan {linked_complaint_id}" if linked_complaint_id else "Penyesuaian konflik KRS terverifikasi",
        )

        if st.button("Cari Solusi Smart Rescheduling", type="primary"):
            res = run_rescheduling_from_db(db, activity_type=activity_type, affected_courses=selected_affected, term=active_term)
            st.session_state["last_resched_result"] = res
            st.session_state["last_resched_reason"] = reason
            st.session_state["last_resched_complaint"] = linked_complaint_id

        res = st.session_state.get("last_resched_result")
        if res is not None and res.activity_type == activity_type:
            st.divider()
            if not res.success:
                st.error(res.message)
            else:
                st.success(res.message)
                m1, m2, m3 = st.columns(3)
                with m1:
                    render_metric_card("Mata Kuliah Dipertahankan", len(res.preserved_courses), "Tidak berubah jadwal")
                with m2:
                    render_metric_card("Mata Kuliah Berubah", len(res.changed_courses), ", ".join(res.changed_courses) or "Tidak ada")
                with m3:
                    render_metric_card("Validasi Konflik", "0 Bentrok", "Seluruh graf tervalidasi")

                st.write("")
                st.subheader("Perbandingan Sebelum dan Sesudah Revisi")
                st.dataframe(
                    res.comparison_df.rename(
                        columns={
                            "course_id": "Kode MK",
                            "course_name": "Mata Kuliah",
                            "jadwal_sebelum": "Jadwal Sebelum",
                            "jadwal_sesudah": "Jadwal Sesudah",
                            "status_perubahan": "Status",
                        }
                    ),
                    width='stretch',
                    hide_index=True,
                )

                # Visual graph after revision
                slots_df = sort_time_slots(db.get_time_slots(activity_type=activity_type))
                slot_labels = {
                    idx: f"Slot {idx + 1}: {s['day']} {s['start_time']}–{s['end_time']}"
                    for idx, s in enumerate(slots_df.to_dict(orient="records"))
                }
                fig_after = build_graph_figure(
                    G=G,
                    coloring=res.revised_coloring,
                    slot_labels=slot_labels,
                    title="Pratinjau Graf Konflik Setelah Revisi",
                )
                st.plotly_chart(fig_after, width='stretch')

                st.markdown("---")
                st.subheader("Persetujuan & Publikasi Revisi")
                publish_now = st.checkbox("Langsung publikasikan jadwal revisi ke Portal Mahasiswa", value=True)
                col_app, col_clr = st.columns([1.2, 1])
                with col_app:
                    if st.button("Setujui & Terapkan Revisi Jadwal", type="primary", width='stretch'):
                        rev_reason = st.session_state.get("last_resched_reason") or reason
                        comp_id = st.session_state.get("last_resched_complaint") or linked_complaint_id
                        rev_id = approve_and_apply_revision(
                            db=db,
                            result=res,
                            reason=rev_reason,
                            complaint_id=comp_id,
                            publish_immediately=publish_now,
                        )
                        st.session_state.pop("last_resched_result", None)
                        st.session_state.pop("resched_prefill_complaint", None)
                        st.session_state.pop("resched_prefill_courses", None)
                        st.success(f"Revisi #{rev_id} berhasil disetujui, disimpan ke riwayat revisi, dan diterapkan!")
                        st.rerun()
                with col_clr:
                    if st.button("Batalkan Pratinjau", width='stretch'):
                        st.session_state.pop("last_resched_result", None)
                        st.rerun()

    with tab_hist:
        hist_df = db.get_revision_history()
        if hist_df.empty:
            st.info("Belum ada riwayat revisi jadwal.")
        else:
            st.download_button(
                "Unduh Riwayat Revisi (CSV)",
                data=dataframe_to_csv_bytes(hist_df),
                file_name="riwayat_revisi_jadwal.csv",
                mime="text/csv",
            )
            st.dataframe(
                hist_df[
                    ["revision_id", "activity_type", "affected_courses", "reason", "approval_status", "complaint_id", "created_at"]
                ].rename(
                    columns={
                        "revision_id": "ID Revisi",
                        "activity_type": "Aktivitas",
                        "affected_courses": "MK Terdampak",
                        "reason": "Alasan Revisi",
                        "approval_status": "Status Persetujuan",
                        "complaint_id": "ID Pengaduan",
                        "created_at": "Waktu Revisi",
                    }
                ),
                width='stretch',
                hide_index=True,
            )
