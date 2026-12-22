"""CSV and DataFrame validation for Smart Academic Scheduler."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable, List, Optional, Set, Tuple

import pandas as pd

REQUIRED_STUDENT_COLS = ["student_id", "student_name", "program_studi", "angkatan", "semester"]
REQUIRED_COURSE_COLS = ["course_id", "course_name", "semester_offered", "sks", "program_studi"]
REQUIRED_ENROLLMENT_COLS = ["student_id", "course_id", "activity_type", "enrollment_status"]
REQUIRED_TIME_SLOT_COLS = ["slot_id", "day", "start_time", "end_time", "activity_type"]

VALID_ACTIVITY_TYPES = {"course", "exam"}
VALID_ENROLLMENT_STATUSES = {"regular", "retake"}
TIME_PATTERN = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")

# Kurikulum S1 Sains Data (SADA) ITS 2023-2028:
# Mata kuliah wajib dasar berikut harus lulus maksimal pada Semester 4
MANDATORY_BY_SEMESTER_4_COURSES = {
    "SB234101": "Biologi",
    "SM234101": "Kalkulus 1",
    "SF234103": "Fisika Mekanika",
    "SM234201": "Kalkulus 2",
}


def check_mandatory_sem4_rule(course_id: str, student_semester: int) -> Tuple[bool, str]:
    """Verify the SADA ITS rule that Biologi, Kalkulus 1, Fisika Mekanika, and Kalkulus 2
    must be passed by Semester 4 (cannot be taken in Semester 5-7)."""
    cid = str(course_id).strip().upper()
    if cid in MANDATORY_BY_SEMESTER_4_COURSES and int(student_semester) > 4:
        cname = MANDATORY_BY_SEMESTER_4_COURSES[cid]
        return (
            False,
            f"Aturan Kurikulum SADA ITS: Mata kuliah wajib **{cname} ({cid})** harus sudah lulus "
            f"maksimal pada **Semester 4** (mahasiswa saat ini berada di Semester {int(student_semester)}).",
        )
    return True, ""


def check_term_parity_rule(course_semester: int, active_term: str) -> Tuple[bool, str]:
    """Ensure a course's semester matches the active academic term (Ganjil: 1,3,5,7; Genap: 2,4,6)."""
    t = (active_term or "ganjil").strip().lower()
    sem = int(course_semester)
    if t == "ganjil" and sem % 2 == 0:
        return (
            False,
            f"Periode aktif saat ini adalah **Semester Ganjil (1, 3, 5, 7)**. "
            f"Mata kuliah Semester {sem} hanya ditawarkan pada **Semester Genap**.",
        )
    if t == "genap" and sem % 2 != 0:
        return (
            False,
            f"Periode aktif saat ini adalah **Semester Genap (2, 4, 6)**. "
            f"Mata kuliah Semester {sem} hanya ditawarkan pada **Semester Ganjil**.",
        )
    return True, ""


@dataclass
class ValidationResult:
    is_valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    cleaned_df: Optional[pd.DataFrame] = None


def _check_base_df(df: Optional[pd.DataFrame], required_cols: List[str], dataset_label: str) -> Tuple[Optional[pd.DataFrame], List[str]]:
    errors: List[str] = []
    if df is None or df.empty:
        return None, [f"Data {dataset_label} kosong. Unggah file CSV yang memiliki minimal 1 baris data."]

    cleaned = df.copy()
    cleaned.columns = [str(c).strip() for c in cleaned.columns]
    missing_cols = [c for c in required_cols if c not in cleaned.columns]
    if missing_cols:
        errors.append(
            f"Kolom wajib tidak ditemukan pada data {dataset_label}: {', '.join(missing_cols)}."
        )
        return None, errors

    return cleaned, errors


def _is_blank(val) -> bool:
    if pd.isna(val):
        return True
    return str(val).strip() == ""


def validate_students_df(df: Optional[pd.DataFrame]) -> ValidationResult:
    cleaned, errors = _check_base_df(df, REQUIRED_STUDENT_COLS, "Mahasiswa")
    if errors or cleaned is None:
        return ValidationResult(is_valid=False, errors=errors)

    warnings: List[str] = []
    seen_ids: Set[str] = set()

    for idx, row in cleaned.iterrows():
        line_no = idx + 2
        sid = "" if _is_blank(row["student_id"]) else str(row["student_id"]).strip()
        sname = "" if _is_blank(row["student_name"]) else str(row["student_name"]).strip()
        prodi = "" if _is_blank(row["program_studi"]) else str(row["program_studi"]).strip()

        if not sid:
            errors.append(f"Baris {line_no}: `student_id` tidak boleh kosong.")
        elif sid in seen_ids:
            errors.append(f"Baris {line_no}: Duplikat `student_id` ditemukan ({sid}).")
        else:
            seen_ids.add(sid)

        if not sname:
            errors.append(f"Baris {line_no}: `student_name` tidak boleh kosong.")
        if not prodi:
            errors.append(f"Baris {line_no}: `program_studi` tidak boleh kosong.")

        try:
            angkatan = int(row["angkatan"])
            if angkatan < 1990 or angkatan > 2100:
                errors.append(f"Baris {line_no}: Nilai `angkatan` ({angkatan}) tidak wajar.")
        except (ValueError, TypeError):
            errors.append(f"Baris {line_no}: `angkatan` harus berupa angka bulat.")

        try:
            sem = int(row["semester"])
            if sem < 1 or sem > 14:
                errors.append(f"Baris {line_no}: `semester` harus berada pada rentang 1–14.")
        except (ValueError, TypeError):
            errors.append(f"Baris {line_no}: `semester` harus berupa angka bulat.")

    if errors:
        return ValidationResult(is_valid=False, errors=errors, warnings=warnings)

    cleaned["student_id"] = cleaned["student_id"].astype(str).str.strip()
    cleaned["student_name"] = cleaned["student_name"].astype(str).str.strip()
    cleaned["program_studi"] = cleaned["program_studi"].astype(str).str.strip()
    cleaned["angkatan"] = cleaned["angkatan"].astype(int)
    cleaned["semester"] = cleaned["semester"].astype(int)
    return ValidationResult(is_valid=True, errors=[], warnings=warnings, cleaned_df=cleaned)


def validate_courses_df(df: Optional[pd.DataFrame]) -> ValidationResult:
    cleaned, errors = _check_base_df(df, REQUIRED_COURSE_COLS, "Mata Kuliah")
    if errors or cleaned is None:
        return ValidationResult(is_valid=False, errors=errors)

    warnings: List[str] = []
    seen_ids: Set[str] = set()

    for idx, row in cleaned.iterrows():
        line_no = idx + 2
        cid = "" if _is_blank(row["course_id"]) else str(row["course_id"]).strip()
        cname = "" if _is_blank(row["course_name"]) else str(row["course_name"]).strip()
        prodi = "" if _is_blank(row["program_studi"]) else str(row["program_studi"]).strip()

        if not cid:
            errors.append(f"Baris {line_no}: `course_id` tidak boleh kosong.")
        elif cid in seen_ids:
            errors.append(f"Baris {line_no}: Duplikat `course_id` ditemukan ({cid}).")
        else:
            seen_ids.add(cid)

        if not cname:
            errors.append(f"Baris {line_no}: `course_name` tidak boleh kosong.")
        if not prodi:
            errors.append(f"Baris {line_no}: `program_studi` tidak boleh kosong.")

        try:
            sem = int(row["semester_offered"])
            if sem < 1 or sem > 14:
                errors.append(f"Baris {line_no}: `semester_offered` harus berada pada rentang 1–14.")
        except (ValueError, TypeError):
            errors.append(f"Baris {line_no}: `semester_offered` harus berupa angka bulat.")

        try:
            sks = int(row["sks"])
            if sks < 1 or sks > 8:
                errors.append(f"Baris {line_no}: `sks` harus berada pada rentang 1–8.")
        except (ValueError, TypeError):
            errors.append(f"Baris {line_no}: `sks` harus berupa angka bulat.")

    if errors:
        return ValidationResult(is_valid=False, errors=errors, warnings=warnings)

    cleaned["course_id"] = cleaned["course_id"].astype(str).str.strip()
    cleaned["course_name"] = cleaned["course_name"].astype(str).str.strip()
    cleaned["program_studi"] = cleaned["program_studi"].astype(str).str.strip()
    cleaned["semester_offered"] = cleaned["semester_offered"].astype(int)
    cleaned["sks"] = cleaned["sks"].astype(int)
    if "prerequisites" not in cleaned.columns:
        cleaned["prerequisites"] = ""
    else:
        cleaned["prerequisites"] = cleaned["prerequisites"].fillna("").astype(str).str.strip()

    return ValidationResult(is_valid=True, errors=[], warnings=warnings, cleaned_df=cleaned)


def validate_enrollments_df(
    df: Optional[pd.DataFrame],
    valid_student_ids: Optional[Iterable[str]] = None,
    valid_course_ids: Optional[Iterable[str]] = None,
) -> ValidationResult:
    cleaned, errors = _check_base_df(df, REQUIRED_ENROLLMENT_COLS, "KRS / Enrollment")
    if errors or cleaned is None:
        return ValidationResult(is_valid=False, errors=errors)

    warnings: List[str] = []
    student_set = {str(s).strip() for s in valid_student_ids} if valid_student_ids is not None else None
    course_set = {str(c).strip() for c in valid_course_ids} if valid_course_ids is not None else None
    seen_keys: Set[tuple] = set()

    for idx, row in cleaned.iterrows():
        line_no = idx + 2
        sid = "" if _is_blank(row["student_id"]) else str(row["student_id"]).strip()
        cid = "" if _is_blank(row["course_id"]) else str(row["course_id"]).strip()
        act = "" if _is_blank(row["activity_type"]) else str(row["activity_type"]).strip().lower()
        status = "" if _is_blank(row["enrollment_status"]) else str(row["enrollment_status"]).strip().lower()

        if not sid:
            errors.append(f"Baris {line_no}: `student_id` tidak boleh kosong.")
        elif student_set is not None and sid not in student_set:
            errors.append(f"Baris {line_no}: Referensi `student_id` '{sid}' tidak ditemukan pada data Mahasiswa.")

        if not cid:
            errors.append(f"Baris {line_no}: `course_id` tidak boleh kosong.")
        elif course_set is not None and cid not in course_set:
            errors.append(f"Baris {line_no}: Referensi `course_id` '{cid}' tidak ditemukan pada data Mata Kuliah.")

        if act not in VALID_ACTIVITY_TYPES:
            errors.append(
                f"Baris {line_no}: `activity_type` '{act}' tidak valid. Gunakan: course atau exam."
            )

        if status not in VALID_ENROLLMENT_STATUSES:
            errors.append(
                f"Baris {line_no}: `enrollment_status` '{status}' tidak valid. Gunakan: regular atau retake."
            )

        if sid and cid and act in VALID_ACTIVITY_TYPES:
            key = (sid, cid, act)
            if key in seen_keys:
                errors.append(
                    f"Baris {line_no}: Duplikat enrollment ditemukan untuk ({sid}, {cid}, {act})."
                )
            else:
                seen_keys.add(key)

    if errors:
        return ValidationResult(is_valid=False, errors=errors, warnings=warnings)

    cleaned["student_id"] = cleaned["student_id"].astype(str).str.strip()
    cleaned["course_id"] = cleaned["course_id"].astype(str).str.strip()
    cleaned["activity_type"] = cleaned["activity_type"].astype(str).str.strip().str.lower()
    cleaned["enrollment_status"] = cleaned["enrollment_status"].astype(str).str.strip().str.lower()
    return ValidationResult(is_valid=True, errors=[], warnings=warnings, cleaned_df=cleaned)


def validate_time_slots_df(df: Optional[pd.DataFrame]) -> ValidationResult:
    cleaned, errors = _check_base_df(df, REQUIRED_TIME_SLOT_COLS, "Slot Waktu")
    if errors or cleaned is None:
        return ValidationResult(is_valid=False, errors=errors)

    warnings: List[str] = []
    seen_ids: Set[str] = set()

    for idx, row in cleaned.iterrows():
        line_no = idx + 2
        slot_id = "" if _is_blank(row["slot_id"]) else str(row["slot_id"]).strip()
        day = "" if _is_blank(row["day"]) else str(row["day"]).strip()
        start_t = "" if _is_blank(row["start_time"]) else str(row["start_time"]).strip()
        end_t = "" if _is_blank(row["end_time"]) else str(row["end_time"]).strip()
        act = "" if _is_blank(row["activity_type"]) else str(row["activity_type"]).strip().lower()

        if not slot_id:
            errors.append(f"Baris {line_no}: `slot_id` tidak boleh kosong.")
        elif slot_id in seen_ids:
            errors.append(f"Baris {line_no}: Duplikat `slot_id` ditemukan ({slot_id}).")
        else:
            seen_ids.add(slot_id)

        if not day:
            errors.append(f"Baris {line_no}: `day` tidak boleh kosong.")

        if not TIME_PATTERN.match(start_t):
            errors.append(f"Baris {line_no}: Format `start_time` '{start_t}' tidak valid (gunakan HH:MM).")
        if not TIME_PATTERN.match(end_t):
            errors.append(f"Baris {line_no}: Format `end_time` '{end_t}' tidak valid (gunakan HH:MM).")
        if TIME_PATTERN.match(start_t) and TIME_PATTERN.match(end_t) and start_t >= end_t:
            errors.append(
                f"Baris {line_no}: `start_time` ({start_t}) harus lebih awal dari `end_time` ({end_t})."
            )

        if act not in VALID_ACTIVITY_TYPES:
            errors.append(
                f"Baris {line_no}: `activity_type` '{act}' tidak valid. Gunakan: course atau exam."
            )

    if errors:
        return ValidationResult(is_valid=False, errors=errors, warnings=warnings)

    cleaned["slot_id"] = cleaned["slot_id"].astype(str).str.strip()
    cleaned["day"] = cleaned["day"].astype(str).str.strip()
    cleaned["start_time"] = cleaned["start_time"].astype(str).str.strip()
    cleaned["end_time"] = cleaned["end_time"].astype(str).str.strip()
    cleaned["activity_type"] = cleaned["activity_type"].astype(str).str.strip().str.lower()
    return ValidationResult(is_valid=True, errors=[], warnings=warnings, cleaned_df=cleaned)
