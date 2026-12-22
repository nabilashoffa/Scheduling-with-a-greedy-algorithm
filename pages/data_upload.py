"""CSV Upload and Data Validation page for Admin Akademik."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from database.database import DatabaseManager, SAMPLE_DATA_DIR
from src.data_processing import dataframe_to_csv_bytes
from src.ui_theme import render_page_header
from src.validation import (
    validate_courses_df,
    validate_enrollments_df,
    validate_students_df,
    validate_time_slots_df,
)


def _render_upload_section(
    db: DatabaseManager,
    title: str,
    dataset_key: str,
    expected_cols: str,
    sample_filename: str,
) -> None:
    st.subheader(title)
    st.caption(f"Kolom wajib: `{expected_cols}`")

    sample_path = SAMPLE_DATA_DIR / sample_filename
    if sample_path.exists():
        sample_df = pd.read_csv(sample_path)
        st.download_button(
            label=f"Unduh Template / Sampel {sample_filename}",
            data=dataframe_to_csv_bytes(sample_df),
            file_name=sample_filename,
            mime="text/csv",
            key=f"dl_sample_{dataset_key}",
        )

    uploaded = st.file_uploader(f"Unggah file CSV ({sample_filename})", type=["csv"], key=f"up_{dataset_key}")
    if uploaded is None:
        return

    try:
        df = pd.read_csv(uploaded)
    except pd.errors.EmptyDataError:
        st.error("File CSV kosong dan tidak memiliki header maupun data.")
        return
    except Exception as exc:
        st.error(f"Gagal membaca file CSV: {exc}")
        return

    st.markdown("**Pratinjau Data Unggahan (maks. 20 baris pertama):**")
    st.dataframe(df.head(20), width='stretch', hide_index=True)

    # Validate
    if dataset_key == "students":
        res = validate_students_df(df)
    elif dataset_key == "courses":
        res = validate_courses_df(df)
    elif dataset_key == "enrollments":
        valid_students = db.get_students()["student_id"].tolist()
        valid_courses = db.get_courses()["course_id"].tolist()
        res = validate_enrollments_df(df, valid_student_ids=valid_students, valid_course_ids=valid_courses)
    else:
        res = validate_time_slots_df(df)

    if not res.is_valid:
        st.error(f"Validasi gagal ({len(res.errors)} kesalahan ditemukan). Data tidak dapat diimpor sebelum diperbaiki:")
        for err in res.errors[:25]:
            st.markdown(f"- {err}")
        if len(res.errors) > 25:
            st.caption(f"...dan {len(res.errors) - 25} kesalahan lainnya.")
        return

    st.success(f"Validasi berhasil! Ditemukan {len(res.cleaned_df)} baris data valid yang siap diimpor.")
    if st.button(f"Impor Data {title} ke Database", type="primary", key=f"import_{dataset_key}"):
        if dataset_key == "students":
            n = db.bulk_upsert_students(res.cleaned_df)
        elif dataset_key == "courses":
            n = db.bulk_upsert_courses(res.cleaned_df)
        elif dataset_key == "enrollments":
            n = db.bulk_upsert_enrollments(res.cleaned_df)
        else:
            n = db.bulk_upsert_time_slots(res.cleaned_df)
        st.success(f"Berhasil mengimpor {n} baris data {title} ke database.")
        st.rerun()


def render(db: DatabaseManager) -> None:
    render_page_header(
        "Unggah CSV & Validasi Data",
        "Impor data Mahasiswa, Mata Kuliah, KRS (Enrollment), dan Slot Waktu dengan pemeriksaan integritas menyeluruh sebelum penjadwalan.",
    )

    tab1, tab2, tab3, tab4, tab5 = st.tabs(
        ["Mahasiswa", "Mata Kuliah", "KRS / Enrollment", "Slot Waktu", "Reset Data Sampel"]
    )

    with tab1:
        _render_upload_section(
            db,
            "Data Mahasiswa",
            "students",
            "student_id, student_name, program_studi, angkatan, semester",
            "students.csv",
        )
    with tab2:
        _render_upload_section(
            db,
            "Data Mata Kuliah",
            "courses",
            "course_id, course_name, semester_offered, sks, program_studi",
            "courses.csv",
        )
    with tab3:
        _render_upload_section(
            db,
            "Data KRS / Enrollment",
            "enrollments",
            "student_id, course_id, activity_type, enrollment_status",
            "enrollments.csv",
        )
    with tab4:
        _render_upload_section(
            db,
            "Data Slot Waktu",
            "time_slots",
            "slot_id, day, start_time, end_time, activity_type",
            "time_slots.csv",
        )
    with tab5:
        st.subheader("Pulihkan Dataset Sampel Bawaan")
        st.write(
            "Gunakan fitur ini untuk mengembalikan seluruh data mahasiswa, mata kuliah, KRS, slot waktu, "
            "dan pengaduan ke dataset demonstrasi awal."
        )
        confirm = st.checkbox("Saya mengerti bahwa data saat ini akan diganti dengan dataset sampel bawaan.")
        if st.button("Reset ke Dataset Sampel", type="primary", disabled=not confirm):
            from src.schedule_generator import generate_schedule

            active_term = db.get_metadata("active_term", "ganjil")
            db.seed_sample_data(force=True)
            for act in ("course", "exam"):
                res = generate_schedule(db, activity_type=act, term=active_term)
                if res.success:
                    db.save_schedule(activity_type=act, schedule_rows=res.schedule_rows, is_published=True)
            db.set_metadata("active_term", active_term)
            db.set_metadata("dataset_version", "sada_its_2023_2028_v3")
            st.success("Dataset sampel S1 Sains Data (SADA) ITS & jadwal awal berhasil dipulihkan!")
            st.rerun()
