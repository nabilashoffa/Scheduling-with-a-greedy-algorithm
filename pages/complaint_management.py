"""Complaint Management page for Admin Akademik."""

from __future__ import annotations

import streamlit as st

from database.database import DatabaseManager
from src.complaint_manager import COMPLAINT_STATUSES, verify_complaint
from src.data_processing import dataframe_to_csv_bytes
from src.ui_theme import render_page_header, status_badge_html


def render(db: DatabaseManager) -> None:
    render_page_header(
        "Manajemen Pengaduan Mahasiswa",
        "Verifikasi setiap pengaduan mahasiswa terhadap data akademik aktual sebelum menyetujui, menolak, atau memicu revisi jadwal.",
    )

    complaints_df = db.get_complaints()

    c1, c2 = st.columns([2, 1])
    with c1:
        status_filter = st.selectbox("Filter Status Pengaduan", ["Semua"] + COMPLAINT_STATUSES)
    with c2:
        if not complaints_df.empty:
            st.write("")
            st.write("")
            st.download_button(
                "Unduh Laporan Pengaduan (CSV)",
                data=dataframe_to_csv_bytes(complaints_df),
                file_name="laporan_pengaduan.csv",
                mime="text/csv",
                width='stretch',
            )

    filtered = complaints_df.copy()
    if status_filter != "Semua" and not filtered.empty:
        filtered = filtered[filtered["status"] == status_filter]

    if filtered.empty:
        st.info("Tidak ada pengaduan yang sesuai dengan filter.")
        return

    st.dataframe(
        filtered[
            [
                "complaint_id",
                "student_id",
                "student_name",
                "course_id",
                "course_name",
                "complaint_type",
                "status",
                "created_at",
            ]
        ].rename(
            columns={
                "complaint_id": "ID",
                "student_id": "NIM",
                "student_name": "Mahasiswa",
                "course_id": "Kode MK",
                "course_name": "Mata Kuliah",
                "complaint_type": "Kategori",
                "status": "Status",
                "created_at": "Tanggal",
            }
        ),
        width='stretch',
        hide_index=True,
    )

    st.divider()
    st.subheader("Detail & Verifikasi Pengaduan")

    c_opts = [
        f"{r['complaint_id']} — {r['student_id']} ({r['student_name']}) | {r['course_id']} | [{r['status']}]"
        for _, r in filtered.iterrows()
    ]
    sel_opt = st.selectbox("Pilih Pengaduan untuk Ditinjau", c_opts)
    sel_id = sel_opt.split(" — ")[0]
    row = filtered[filtered["complaint_id"] == sel_id].iloc[0].to_dict()

    col_detail, col_verify = st.columns([1, 1.1])

    with col_detail:
        st.markdown(
            f"""
            <div class="info-card">
                <div><strong>ID Pengaduan:</strong> {row['complaint_id']} &nbsp; {status_badge_html(row['status'])}</div>
                <div style="margin-top:0.4rem;"><strong>Mahasiswa:</strong> {row['student_id']} — {row.get('student_name', '-')} (Angk. {row.get('angkatan', '-')}, Sem. {row.get('semester', '-')})</div>
                <div><strong>Mata Kuliah:</strong> {row['course_id']} — {row.get('course_name', '-')}</div>
                <div><strong>Kategori:</strong> {row['complaint_type']}</div>
                <div><strong>Tanggal Lapor:</strong> {row['created_at']}</div>
                <hr style="margin:0.65rem 0; border-color:#E2E8F0;" />
                <div><strong>Deskripsi Pengaduan:</strong></div>
                <p style="margin-top:0.25rem; color:#334155;">{row['description']}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Admin status & notes update form
        with st.form(f"update_complaint_{sel_id}"):
            curr_idx = COMPLAINT_STATUSES.index(row["status"]) if row["status"] in COMPLAINT_STATUSES else 0
            new_status = st.selectbox("Perbarui Status", COMPLAINT_STATUSES, index=curr_idx)
            new_notes = st.text_area("Catatan Admin Akademik", value=row.get("admin_notes", ""), height=90)
            if st.form_submit_button("Simpan Keputusan Admin", type="primary"):
                db.update_complaint(sel_id, new_status, new_notes)
                st.success(f"Pengaduan {sel_id} diperbarui menjadi **{new_status}**.")
                st.rerun()

    with col_verify:
        st.markdown("**Verifikasi Otomatis terhadap Data Akademik**")
        verify_act = st.radio(
            "Konteks Verifikasi",
            ["course", "exam"],
            horizontal=True,
            format_func=lambda x: "Kuliah (course)" if x == "course" else "Ujian (exam)",
            key=f"verify_act_{sel_id}",
        )
        vres = verify_complaint(db, row, activity_type=verify_act)

        if vres.is_valid_issue:
            st.warning(f"**Temuan Valid ({vres.finding_code}):** {vres.summary}")
        else:
            st.info(f"**Hasil Verifikasi ({vres.finding_code}):** {vres.summary}")

        for d in vres.details:
            st.markdown(f"- {d}")

        st.markdown(f"**Rekomendasi Tindakan:** {vres.recommended_action}")

        # Quick corrective action for verified missing enrollment
        if vres.finding_code == "MISSING_ENROLLMENT_CONFIRMED":
            st.markdown("---")
            st.markdown("**Tindakan Koreksi Data KRS (Jika Disetujui Admin):**")
            enr_stat = st.selectbox(
                "Status KRS yang Akan Ditambahkan",
                ["regular", "retake"],
                key=f"fix_enr_status_{sel_id}",
            )
            if st.button("Tambahkan KRS Terverifikasi & Tandai Approved", type="primary", key=f"btn_add_enr_{sel_id}"):
                db.upsert_enrollment(row["student_id"], row["course_id"], verify_act, enr_stat)
                db.update_complaint(
                    sel_id,
                    "Approved",
                    f"KRS ({row['student_id']} -> {row['course_id']}, {verify_act}, {enr_stat}) telah ditambahkan setelah verifikasi. Siap dilakukan Smart Rescheduling.",
                )
                st.success("KRS berhasil ditambahkan dan pengaduan disetujui. Lanjutkan ke menu Smart Rescheduling untuk mengecek & merevisi jadwal.")
                st.rerun()

        if vres.is_valid_issue and vres.affected_courses:
            st.markdown("---")
            if st.button("Buka di Smart Rescheduling →", key=f"go_resched_{sel_id}"):
                st.session_state["resched_prefill_complaint"] = sel_id
                st.session_state["resched_prefill_activity"] = verify_act
                st.session_state["resched_prefill_courses"] = vres.affected_courses
                st.session_state["admin_nav_override"] = "Smart Rescheduling"
                st.rerun()
