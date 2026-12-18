"""Student Management page for Admin Akademik."""

from __future__ import annotations

import streamlit as st

from database.database import DatabaseManager
from src.ui_theme import render_page_header


def render(db: DatabaseManager) -> None:
    render_page_header(
        "Manajemen Mahasiswa",
        "Kelola data mahasiswa lintas angkatan, semester, dan program studi.",
    )

    students_df = db.get_students()

    tab_list, tab_add, tab_edit, tab_delete = st.tabs(
        ["Daftar Mahasiswa", "Tambah Mahasiswa", "Edit Mahasiswa", "Hapus Mahasiswa"]
    )

    with tab_list:
        col_s, col_a, col_sem = st.columns([2, 1, 1])
        with col_s:
            search = st.text_input("Cari NIM atau Nama Mahasiswa", placeholder="Contoh: MHS001 atau Andi")
        with col_a:
            angkatan_opts = ["Semua"] + sorted(students_df["angkatan"].unique().tolist()) if not students_df.empty else ["Semua"]
            sel_angkatan = st.selectbox("Filter Angkatan", angkatan_opts)
        with col_sem:
            sem_opts = ["Semua"] + sorted(students_df["semester"].unique().tolist()) if not students_df.empty else ["Semua"]
            sel_sem = st.selectbox("Filter Semester", sem_opts)

        filtered = students_df.copy()
        if not filtered.empty:
            if search.strip():
                q = search.strip().lower()
                filtered = filtered[
                    filtered["student_id"].str.lower().str.contains(q)
                    | filtered["student_name"].str.lower().str.contains(q)
                    | filtered["program_studi"].str.lower().str.contains(q)
                ]
            if sel_angkatan != "Semua":
                filtered = filtered[filtered["angkatan"] == sel_angkatan]
            if sel_sem != "Semua":
                filtered = filtered[filtered["semester"] == sel_sem]

        st.caption(f"Menampilkan {len(filtered)} dari {len(students_df)} mahasiswa.")
        st.dataframe(
            filtered.rename(
                columns={
                    "student_id": "NIM / ID",
                    "student_name": "Nama Mahasiswa",
                    "program_studi": "Program Studi",
                    "angkatan": "Angkatan",
                    "semester": "Semester",
                }
            ),
            width='stretch',
            hide_index=True,
        )

    with tab_add:
        with st.form("add_student_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            with c1:
                new_id = st.text_input("NIM / Student ID *", placeholder="MHS019")
                new_name = st.text_input("Nama Lengkap *", placeholder="Bima Sakti")
                new_prodi = st.text_input("Program Studi *", value="Informatika")
            with c2:
                new_angkatan = st.number_input("Angkatan *", min_value=2015, max_value=2035, value=2024, step=1)
                new_semester = st.number_input("Semester Aktif *", min_value=1, max_value=14, value=2, step=1)

            submitted = st.form_submit_button("Simpan Mahasiswa Baru", type="primary")
            if submitted:
                if not new_id.strip() or not new_name.strip() or not new_prodi.strip():
                    st.error("NIM, Nama Lengkap, dan Program Studi wajib diisi.")
                elif db.get_student(new_id.strip()):
                    st.error(f"Mahasiswa dengan ID '{new_id.strip()}' sudah terdaftar.")
                else:
                    db.upsert_student(new_id.strip(), new_name.strip(), new_prodi.strip(), int(new_angkatan), int(new_semester))
                    st.success(f"Mahasiswa {new_id.strip()} ({new_name.strip()}) berhasil ditambahkan.")
                    st.rerun()

    with tab_edit:
        if students_df.empty:
            st.info("Belum ada data mahasiswa untuk diubah.")
        else:
            options = [f"{r['student_id']} — {r['student_name']}" for _, r in students_df.iterrows()]
            selected_opt = st.selectbox("Pilih Mahasiswa yang Akan Diubah", options, key="edit_student_sel")
            sel_id = selected_opt.split(" — ")[0]
            curr = db.get_student(sel_id)
            if curr:
                with st.form("edit_student_form"):
                    c1, c2 = st.columns(2)
                    with c1:
                        st.text_input("NIM / Student ID", value=curr["student_id"], disabled=True)
                        edit_name = st.text_input("Nama Lengkap *", value=curr["student_name"])
                        edit_prodi = st.text_input("Program Studi *", value=curr["program_studi"])
                    with c2:
                        edit_angkatan = st.number_input("Angkatan *", min_value=2015, max_value=2035, value=int(curr["angkatan"]), step=1)
                        edit_semester = st.number_input("Semester Aktif *", min_value=1, max_value=14, value=int(curr["semester"]), step=1)

                    if st.form_submit_button("Perbarui Data Mahasiswa", type="primary"):
                        if not edit_name.strip() or not edit_prodi.strip():
                            st.error("Nama dan Program Studi tidak boleh kosong.")
                        else:
                            db.upsert_student(curr["student_id"], edit_name.strip(), edit_prodi.strip(), int(edit_angkatan), int(edit_semester))
                            st.success(f"Data mahasiswa {curr['student_id']} berhasil diperbarui.")
                            st.rerun()

    with tab_delete:
        if students_df.empty:
            st.info("Belum ada data mahasiswa untuk dihapus.")
        else:
            options = [f"{r['student_id']} — {r['student_name']}" for _, r in students_df.iterrows()]
            del_opt = st.selectbox("Pilih Mahasiswa yang Akan Dihapus", options, key="del_student_sel")
            del_id = del_opt.split(" — ")[0]
            st.warning(
                f"Menghapus mahasiswa **{del_opt}** juga akan menghapus seluruh catatan KRS (enrollment) milik mahasiswa tersebut."
            )
            confirm = st.checkbox("Saya yakin ingin menghapus data mahasiswa ini secara permanen.")
            if st.button("Hapus Mahasiswa", type="primary", disabled=not confirm):
                db.delete_student(del_id)
                st.success(f"Mahasiswa {del_id} berhasil dihapus.")
                st.rerun()
