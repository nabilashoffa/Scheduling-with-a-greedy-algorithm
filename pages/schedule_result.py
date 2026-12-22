"""Schedule Generation, Time Slot Management, Publication, and Multi-View Results."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from database.database import DatabaseManager
from src.data_processing import dataframe_to_csv_bytes, filter_df_by_term, get_term_label, get_term_semesters
from src.schedule_generator import (
    build_timetable_matrix,
    generate_schedule,
    get_cohort_schedule,
    sort_time_slots,
    verify_schedule_conflict_free,
)
from src.ui_theme import render_metric_card, render_page_header, status_badge_html


def render(db: DatabaseManager) -> None:
    active_term = db.get_metadata("active_term", "ganjil")
    term_label = get_term_label(active_term)

    render_page_header(
        f"Hasil & Publikasi Jadwal — {term_label}",
        "Jalankan algoritma Welsh–Powell untuk periode semester aktif, tinjau jadwal dari berbagai sudut pandang, dan publikasikan ke portal mahasiswa.",
    )

    tab_gen, tab_views, tab_slots = st.tabs(
        ["Pembuatan & Publikasi Jadwal", "Tampilan Jadwal & Ekspor", "Kelola Slot Waktu"]
    )

    # ------------------------------------------------------------------
    # TAB 1: Generate & Publish
    # ------------------------------------------------------------------
    with tab_gen:
        activity_type = st.radio(
            "Jenis Jadwal yang Akan Dibuat",
            ["course", "exam"],
            horizontal=True,
            format_func=lambda x: "Jadwal Kuliah (course)" if x == "course" else "Jadwal Ujian (exam)",
            key="gen_activity_type",
        )
        label_act = "Kuliah" if activity_type == "course" else "Ujian"
        current_status = db.get_metadata(f"{activity_type}_schedule_status", "Belum Dibuat")
        current_sched = filter_df_by_term(db.get_schedule(activity_type=activity_type), active_term, semester_col="semester_offered")
        term_enr = filter_df_by_term(db.get_enrollments(activity_type=activity_type), active_term, semester_col="semester_offered")
        term_courses = filter_df_by_term(db.get_courses(), active_term, semester_col="semester_offered")

        st.markdown(
            f"""
            <div class="info-card">
                <strong>Status Jadwal {label_act} Saat Ini:</strong> {status_badge_html(current_status)}
                &nbsp;&nbsp;|&nbsp;&nbsp;
                <strong>Mata Kuliah Terjadwal:</strong> {len(current_sched)}
                &nbsp;&nbsp;|&nbsp;&nbsp;
                <strong>Slot Waktu Tersedia:</strong> {len(db.get_time_slots(activity_type=activity_type))}
            </div>
            """,
            unsafe_allow_html=True,
        )

        col_btn1, col_btn2, col_btn3 = st.columns(3)
        with col_btn1:
            if st.button(f"Buat Jadwal {label_act} (Welsh–Powell)", type="primary", width='stretch'):
                res = generate_schedule(db, activity_type=activity_type, term=active_term)
                if not res.success:
                    st.error(res.error_message)
                else:
                    db.save_schedule(activity_type=activity_type, schedule_rows=res.schedule_rows, is_published=False)
                    st.success(
                        f"Jadwal {label_act} ({term_label}) berhasil dibuat sebagai **Draf** menggunakan {res.wp_result.num_colors} slot "
                        f"untuk {len(res.schedule_df)} mata kuliah (terverifikasi 0 konflik). "
                        "Tinjau hasil di bawah sebelum mempublikasikan."
                    )
                    st.rerun()

        with col_btn2:
            if st.button(
                f"Publikasikan Jadwal {label_act}",
                width='stretch',
                disabled=current_sched.empty or current_status == "Published",
            ):
                ok, conflicts = verify_schedule_conflict_free(
                    current_sched, term_enr, term_courses, activity_type
                )
                if not ok:
                    st.error(f"Publikasi ditolak! Ditemukan bentrok pada jadwal: {conflicts}. Jalankan ulang penjadwalan atau Smart Rescheduling.")
                else:
                    db.publish_schedule(activity_type)
                    st.success(f"Jadwal {label_act} telah **Dipublikasikan** dan kini dapat diakses oleh Mahasiswa.")
                    st.rerun()

        with col_btn3:
            if st.button(
                "Tarik ke Draf",
                width='stretch',
                disabled=current_sched.empty or current_status != "Published",
            ):
                db.unpublish_schedule(activity_type)
                st.info(f"Jadwal {label_act} dikembalikan ke status Draf.")
                st.rerun()

        if not current_sched.empty:
            ok, conflicts = verify_schedule_conflict_free(
                current_sched, term_enr, term_courses, activity_type
            )
            if ok:
                st.success("Validasi Konflik: Jadwal saat ini bebas bentrok terhadap seluruh data KRS aktual.")
            else:
                st.warning(
                    f"Perhatian: Data KRS telah berubah sehingga terdapat {len(conflicts)} konflik pada jadwal saat ini: {conflicts}. "
                    "Gunakan menu **Smart Rescheduling** untuk revisi minimal atau buat ulang jadwal."
                )

            st.subheader(f"Ringkasan Jadwal {label_act}")
            disp = current_sched.copy()
            disp["slot_number"] = disp["color_index"] + 1
            st.dataframe(
                disp[
                    [
                        "course_id",
                        "course_name",
                        "activity_type",
                        "day",
                        "start_time",
                        "end_time",
                        "slot_number",
                        "enrolled_students",
                    ]
                ].rename(
                    columns={
                        "course_id": "Kode MK",
                        "course_name": "Nama Mata Kuliah",
                        "activity_type": "Aktivitas",
                        "day": "Hari",
                        "start_time": "Mulai",
                        "end_time": "Selesai",
                        "slot_number": "Nomor Slot",
                        "enrolled_students": "Jml Mahasiswa",
                    }
                ),
                width='stretch',
                hide_index=True,
            )

    # ------------------------------------------------------------------
    # TAB 2: Multi-View & CSV Export
    # ------------------------------------------------------------------
    with tab_views:
        all_sched = filter_df_by_term(db.get_schedule(), active_term, semester_col="semester_offered")
        if all_sched.empty:
            st.info("Belum ada jadwal tersimpan. Buat jadwal terlebih dahulu pada tab pertama.")
        else:
            view_mode = st.selectbox(
                "Pilih Sudut Pandang Jadwal",
                [
                    "Jadwal Keseluruhan",
                    "Matriks Timetable (Hari × Jam)",
                    "Jadwal per Mahasiswa",
                    "Jadwal per Angkatan",
                    "Jadwal per Mata Kuliah",
                ],
            )

            act_opt = st.selectbox(
                "Filter Jenis Aktivitas",
                ["Semua", "course", "exam"],
                format_func=lambda x: {"Semua": "Semua Aktivitas", "course": "Kuliah (course)", "exam": "Ujian (exam)"}[x],
            )

            base_df = all_sched.copy()
            if act_opt != "Semua":
                base_df = base_df[base_df["activity_type"] == act_opt]
            base_df["slot_number"] = base_df["color_index"] + 1

            if view_mode == "Jadwal Keseluruhan":
                c1, c2 = st.columns(2)
                with c1:
                    sem_opts = ["Semua"] + get_term_semesters(active_term)
                    sel_sem = st.selectbox("Filter Semester Penawaran", sem_opts)
                with c2:
                    course_q = st.text_input("Cari Kode / Nama Mata Kuliah", placeholder="Ketik kata kunci...")

                df_v = base_df.copy()
                if sel_sem != "Semua":
                    df_v = df_v[df_v["semester_offered"] == sel_sem]
                if course_q.strip():
                    ql = course_q.strip().lower()
                    df_v = df_v[
                        df_v["course_id"].str.lower().str.contains(ql)
                        | df_v["course_name"].str.lower().str.contains(ql)
                    ]

                st.download_button(
                    "Unduh Jadwal Keseluruhan (CSV)",
                    data=dataframe_to_csv_bytes(df_v),
                    file_name="jadwal_keseluruhan.csv",
                    mime="text/csv",
                )
                st.dataframe(
                    df_v[
                        [
                            "course_id",
                            "course_name",
                            "semester_offered",
                            "activity_type",
                            "day",
                            "start_time",
                            "end_time",
                            "slot_number",
                            "enrolled_students",
                        ]
                    ].rename(
                        columns={
                            "course_id": "Kode MK",
                            "course_name": "Mata Kuliah",
                            "semester_offered": "Semester",
                            "activity_type": "Aktivitas",
                            "day": "Hari",
                            "start_time": "Mulai",
                            "end_time": "Selesai",
                            "slot_number": "Slot",
                            "enrolled_students": "Jml Mhs",
                        }
                    ),
                    width='stretch',
                    hide_index=True,
                )

            elif view_mode == "Matriks Timetable (Hari × Jam)":
                if act_opt == "Semua":
                    st.info("Pilih aktivitas spesifik (Kuliah atau Ujian) untuk matriks timetable yang paling jelas.")
                grid = build_timetable_matrix(base_df)
                if not grid.empty:
                    st.dataframe(grid, width='stretch')
                else:
                    st.info("Tidak ada data jadwal untuk ditampilkan.")

            elif view_mode == "Jadwal per Mahasiswa":
                students_df = db.get_students()
                s_opts = [f"{r['student_id']} — {r['student_name']} (Angk. {r['angkatan']}, Sem. {r['semester']})" for _, r in students_df.iterrows()]
                sel_s = st.selectbox("Pilih Mahasiswa", s_opts)
                sid = sel_s.split(" — ")[0]
                st_sched = db.get_student_schedule(
                    sid,
                    activity_type=None if act_opt == "Semua" else act_opt,
                    published_only=False,
                )
                if st_sched.empty:
                    st.info("Mahasiswa ini belum memiliki jadwal terdaftar.")
                else:
                    st.download_button(
                        f"Unduh Jadwal {sid} (CSV)",
                        data=dataframe_to_csv_bytes(st_sched),
                        file_name=f"jadwal_mahasiswa_{sid}.csv",
                        mime="text/csv",
                    )
                    st.dataframe(
                        st_sched[
                            ["course_id", "course_name", "activity_type", "enrollment_status", "day", "start_time", "end_time", "slot_id"]
                        ].rename(
                            columns={
                                "course_id": "Kode MK",
                                "course_name": "Mata Kuliah",
                                "activity_type": "Aktivitas",
                                "enrollment_status": "Status KRS",
                                "day": "Hari",
                                "start_time": "Mulai",
                                "end_time": "Selesai",
                                "slot_id": "Slot ID",
                            }
                        ),
                        width='stretch',
                        hide_index=True,
                    )

            elif view_mode == "Jadwal per Angkatan":
                angkatan_list = [2023, 2024, 2025, 2026]
                sel_angk = st.selectbox("Pilih Angkatan", angkatan_list)
                act_use = "course" if act_opt == "Semua" else act_opt
                coh_df = get_cohort_schedule(db, int(sel_angk), activity_type=act_use)
                if coh_df.empty:
                    st.info(f"Tidak ada jadwal '{act_use}' untuk angkatan {sel_angk}.")
                else:
                    st.dataframe(
                        coh_df[
                            ["course_id", "course_name", "day", "start_time", "end_time", "mahasiswa_angkatan_ini", "enrolled_students"]
                        ].rename(
                            columns={
                                "course_id": "Kode MK",
                                "course_name": "Mata Kuliah",
                                "day": "Hari",
                                "start_time": "Mulai",
                                "end_time": "Selesai",
                                "mahasiswa_angkatan_ini": f"Mhs Angk. {sel_angk}",
                                "enrolled_students": "Total Mhs",
                            }
                        ),
                        width='stretch',
                        hide_index=True,
                    )

            elif view_mode == "Jadwal per Mata Kuliah":
                c_opts = [f"{r['course_id']} — {r['course_name']}" for _, r in db.get_courses().iterrows()]
                sel_c = st.selectbox("Pilih Mata Kuliah", c_opts)
                cid = sel_c.split(" — ")[0]
                sub = base_df[base_df["course_id"] == cid]
                if sub.empty:
                    st.info("Mata kuliah ini belum terjadwal pada aktivitas yang dipilih.")
                else:
                    st.dataframe(
                        sub[["course_id", "course_name", "activity_type", "day", "start_time", "end_time", "slot_number", "enrolled_students"]],
                        width='stretch',
                        hide_index=True,
                    )
                    enr_mhs = db.get_enrollments()
                    enr_mhs = enr_mhs[enr_mhs["course_id"] == cid]
                    if act_opt != "Semua":
                        enr_mhs = enr_mhs[enr_mhs["activity_type"] == act_opt]
                    st.markdown("**Daftar Mahasiswa Terdaftar:**")
                    st.dataframe(
                        enr_mhs[["student_id", "student_name", "angkatan", "student_semester", "activity_type", "enrollment_status"]],
                        width='stretch',
                        hide_index=True,
                    )

    # ------------------------------------------------------------------
    # TAB 3: Manage Time Slots
    # ------------------------------------------------------------------
    with tab_slots:
        slots_df = sort_time_slots(db.get_time_slots())
        st.subheader("Daftar Slot Waktu Tersedia")
        st.dataframe(
            slots_df.rename(
                columns={
                    "slot_id": "Kode Slot",
                    "day": "Hari",
                    "start_time": "Jam Mulai",
                    "end_time": "Jam Selesai",
                    "activity_type": "Aktivitas",
                }
            ),
            width='stretch',
            hide_index=True,
        )

        col_add, col_del = st.columns(2)
        with col_add:
            st.markdown("**Tambah Slot Waktu Baru**")
            with st.form("add_slot_form", clear_on_submit=True):
                s_id = st.text_input("Kode Slot *", placeholder="SL011 atau EX009")
                s_day = st.selectbox("Hari *", ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu"])
                c_t1, c_t2 = st.columns(2)
                with c_t1:
                    s_start = st.text_input("Mulai (HH:MM) *", value="13:00")
                with c_t2:
                    s_end = st.text_input("Selesai (HH:MM) *", value="15:00")
                s_act = st.selectbox("Aktivitas *", ["course", "exam"])
                if st.form_submit_button("Simpan Slot Waktu", type="primary"):
                    if not s_id.strip():
                        st.error("Kode Slot wajib diisi.")
                    elif s_start.strip() >= s_end.strip():
                        st.error("Jam mulai harus lebih awal dari jam selesai.")
                    else:
                        db.upsert_time_slot(s_id.strip(), s_day, s_start.strip(), s_end.strip(), s_act)
                        st.success(f"Slot waktu {s_id.strip()} berhasil disimpan.")
                        st.rerun()

        with col_del:
            st.markdown("**Hapus Slot Waktu**")
            if not slots_df.empty:
                del_opts = [f"{r['slot_id']} — {r['day']} {r['start_time']}–{r['end_time']} ({r['activity_type']})" for _, r in slots_df.iterrows()]
                sel_del = st.selectbox("Pilih Slot yang Akan Dihapus", del_opts)
                del_sid = sel_del.split(" — ")[0]
                if st.button("Hapus Slot Waktu", type="secondary"):
                    db.delete_time_slot(del_sid)
                    st.success(f"Slot {del_sid} berhasil dihapus.")
                    st.rerun()
