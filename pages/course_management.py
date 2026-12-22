"""Course Management page for Admin Akademik."""

from __future__ import annotations

import streamlit as st

from database.database import DatabaseManager
from src.ui_theme import render_page_header
from src.validation import MANDATORY_BY_SEMESTER_4_COURSES


def render(db: DatabaseManager) -> None:
    render_page_header(
        "Manajemen Mata Kuliah — S1 Sains Data (SADA) ITS",
        "Kurikulum 2023–2028 S1 Sains Data ITS. Mata kuliah wajib dasar (Biologi, Kalkulus 1, Fisika Mekanika, Kalkulus 2) wajib lulus maksimal Semester 4.",
    )

    courses_df = db.get_courses()

    tab_list, tab_add, tab_edit, tab_delete = st.tabs(
        ["Daftar Mata Kuliah", "Tambah Mata Kuliah", "Edit Mata Kuliah", "Hapus Mata Kuliah"]
    )

    with tab_list:
        c1, c2, c3 = st.columns([2, 1, 1])
        with c1:
            search = st.text_input("Cari Kode atau Nama Mata Kuliah", placeholder="Contoh: SM234101 atau Kalkulus")
        with c2:
            sem_opts = ["Semua", 1, 2, 3, 4, 5, 6, 7]
            sel_sem = st.selectbox("Filter Semester Penawaran", sem_opts)
        with c3:
            prodi_opts = ["Semua"] + sorted(courses_df["program_studi"].unique().tolist()) if not courses_df.empty else ["Semua"]
            sel_prodi = st.selectbox("Filter Program Studi", prodi_opts)

        filtered = courses_df.copy()
        if not filtered.empty:
            if search.strip():
                q = search.strip().lower()
                filtered = filtered[
                    filtered["course_id"].str.lower().str.contains(q)
                    | filtered["course_name"].str.lower().str.contains(q)
                ]
            if sel_sem != "Semua":
                filtered = filtered[filtered["semester_offered"] == sel_sem]
            if sel_prodi != "Semua":
                filtered = filtered[filtered["program_studi"] == sel_prodi]

        st.caption(f"Menampilkan {len(filtered)} dari {len(courses_df)} mata kuliah.")
        disp_courses = filtered.copy()
        if not disp_courses.empty:
            disp_courses["aturan_kelulusan"] = disp_courses["course_id"].apply(
                lambda cid: "Wajib Lulus ≤ Sem. 4" if str(cid).strip().upper() in MANDATORY_BY_SEMESTER_4_COURSES else "Kurikulum SADA"
            )
        st.dataframe(
            disp_courses.rename(
                columns={
                    "course_id": "Kode MK",
                    "course_name": "Nama Mata Kuliah",
                    "semester_offered": "Semester Penawaran",
                    "sks": "SKS",
                    "program_studi": "Program Studi",
                    "prerequisites": "Prasyarat",
                    "aturan_kelulusan": "Aturan Kelulusan",
                }
            ),
            width='stretch',
            hide_index=True,
        )

    with tab_add:
        with st.form("add_course_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            with c1:
                cid = st.text_input("Kode Mata Kuliah *", placeholder="SD234715")
                cname = st.text_input("Nama Mata Kuliah *", placeholder="Topik Khusus Sains Data")
                prodi = st.text_input("Program Studi *", value="Sains Data")
            with c2:
                sem = st.number_input("Semester Penawaran *", min_value=1, max_value=7, value=4, step=1)
                sks = st.number_input("Jumlah SKS *", min_value=1, max_value=6, value=3, step=1)
                prereq = st.text_input("Prasyarat (Opsional, pisahkan koma)", placeholder="SD234103, SD234405")

            if st.form_submit_button("Simpan Mata Kuliah Baru", type="primary"):
                if not cid.strip() or not cname.strip() or not prodi.strip():
                    st.error("Kode MK, Nama Mata Kuliah, dan Program Studi wajib diisi.")
                elif db.get_course(cid.strip()):
                    st.error(f"Mata kuliah dengan kode '{cid.strip()}' sudah ada.")
                else:
                    db.upsert_course(cid.strip(), cname.strip(), int(sem), int(sks), prodi.strip(), prereq.strip())
                    st.success(f"Mata kuliah {cid.strip()} ({cname.strip()}) berhasil ditambahkan.")
                    st.rerun()

    with tab_edit:
        if courses_df.empty:
            st.info("Belum ada mata kuliah untuk diubah.")
        else:
            options = [f"{r['course_id']} — {r['course_name']}" for _, r in courses_df.iterrows()]
            sel_opt = st.selectbox("Pilih Mata Kuliah", options, key="edit_course_sel")
            sel_cid = sel_opt.split(" — ")[0]
            curr = db.get_course(sel_cid)
            if curr:
                with st.form("edit_course_form"):
                    c1, c2 = st.columns(2)
                    with c1:
                        st.text_input("Kode Mata Kuliah", value=curr["course_id"], disabled=True)
                        e_name = st.text_input("Nama Mata Kuliah *", value=curr["course_name"])
                        e_prodi = st.text_input("Program Studi *", value=curr["program_studi"])
                    with c2:
                        default_csem = min(7, max(1, int(curr["semester_offered"])))
                        e_sem = st.number_input("Semester Penawaran *", min_value=1, max_value=7, value=default_csem, step=1)
                        e_sks = st.number_input("Jumlah SKS *", min_value=1, max_value=6, value=int(curr["sks"]), step=1)
                        e_prereq = st.text_input("Prasyarat (Opsional)", value=curr.get("prerequisites", ""))

                    if st.form_submit_button("Perbarui Mata Kuliah", type="primary"):
                        if not e_name.strip() or not e_prodi.strip():
                            st.error("Nama Mata Kuliah dan Program Studi wajib diisi.")
                        else:
                            db.upsert_course(curr["course_id"], e_name.strip(), int(e_sem), int(e_sks), e_prodi.strip(), e_prereq.strip())
                            st.success(f"Mata kuliah {curr['course_id']} berhasil diperbarui.")
                            st.rerun()

    with tab_delete:
        if courses_df.empty:
            st.info("Belum ada mata kuliah untuk dihapus.")
        else:
            options = [f"{r['course_id']} — {r['course_name']}" for _, r in courses_df.iterrows()]
            del_opt = st.selectbox("Pilih Mata Kuliah yang Akan Dihapus", options, key="del_course_sel")
            del_cid = del_opt.split(" — ")[0]
            st.warning(
                f"Menghapus mata kuliah **{del_opt}** juga akan menghapus catatan KRS dan jadwal terkait."
            )
            confirm = st.checkbox("Saya yakin ingin menghapus mata kuliah ini.")
            if st.button("Hapus Mata Kuliah", type="primary", disabled=not confirm):
                db.delete_course(del_cid)
                st.success(f"Mata kuliah {del_cid} berhasil dihapus.")
                st.rerun()
