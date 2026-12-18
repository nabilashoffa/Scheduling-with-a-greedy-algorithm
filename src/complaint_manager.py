"""Student complaint verification and lifecycle management."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

import pandas as pd

from database.database import DatabaseManager

COMPLAINT_CATEGORIES = [
    "Jadwal Bentrok",
    "KRS Tidak Terdaftar",
    "Informasi KRS Salah",
    "Masalah Jadwal Lainnya",
]

COMPLAINT_STATUSES = [
    "Pending",
    "Under Review",
    "Approved",
    "Rejected",
    "Resolved",
]


@dataclass
class ComplaintVerificationResult:
    is_valid_issue: bool
    finding_code: str
    summary: str
    details: List[str] = field(default_factory=list)
    affected_courses: List[str] = field(default_factory=list)
    recommended_action: str = ""
    activity_type: str = "course"


def verify_complaint(
    db: DatabaseManager,
    complaint: Dict[str, Any],
    activity_type: str = "course",
) -> ComplaintVerificationResult:
    """Verify a student complaint against actual student, enrollment, and schedule records.

    Never automatically assumes a complaint is valid.
    """
    student_id = str(complaint.get("student_id", "")).strip()
    course_id = str(complaint.get("course_id", "")).strip()
    complaint_type = str(complaint.get("complaint_type", "")).strip()

    student = db.get_student(student_id)
    if not student:
        return ComplaintVerificationResult(
            is_valid_issue=False,
            finding_code="STUDENT_NOT_FOUND",
            summary=f"Mahasiswa {student_id} tidak ditemukan di basis data akademik.",
            details=["Verifikasi gagal karena data mahasiswa tidak ada."],
            recommended_action="Tolak pengaduan atau periksa kembali NIM mahasiswa.",
            activity_type=activity_type,
        )

    course = db.get_course(course_id)
    if not course:
        return ComplaintVerificationResult(
            is_valid_issue=False,
            finding_code="COURSE_NOT_FOUND",
            summary=f"Mata kuliah {course_id} tidak ditemukan di basis data mata kuliah.",
            details=["Kode mata kuliah yang dilaporkan tidak terdaftar dalam kurikulum."],
            recommended_action="Tolak pengaduan atau konfirmasi kode mata kuliah yang benar.",
            activity_type=activity_type,
        )

    student_enr = db.get_enrollments(activity_type=activity_type, student_id=student_id)
    enrolled_course_ids = set(student_enr["course_id"].astype(str).tolist()) if not student_enr.empty else set()
    is_enrolled = course_id in enrolled_course_ids

    sched_df = db.get_schedule(activity_type=activity_type)
    student_sched = db.get_student_schedule(student_id, activity_type=activity_type, published_only=False)

    details: List[str] = [
        f"Mahasiswa: {student['student_name']} ({student_id}) — Angkatan {student['angkatan']}, Semester {student['semester']}",
        f"Mata kuliah dilaporkan: {course_id} — {course['course_name']} (Ditawarkan Sem. {course['semester_offered']})",
        f"Status KRS ({activity_type}): {'Terdaftar' if is_enrolled else 'Belum Terdaftar'}",
    ]

    # Case 1: Missing enrollment report
    if complaint_type == "KRS Tidak Terdaftar":
        if not is_enrolled:
            details.append(
                f"Terverifikasi: {student_id} memang belum memiliki catatan enrollment '{activity_type}' untuk {course_id}."
            )
            return ComplaintVerificationResult(
                is_valid_issue=True,
                finding_code="MISSING_ENROLLMENT_CONFIRMED",
                summary="Pengaduan valid secara administratif: mata kuliah belum tercatat pada KRS mahasiswa.",
                details=details,
                affected_courses=[course_id],
                recommended_action=(
                    "Setujui pengaduan, tambahkan data enrollment yang valid di Manajemen KRS, "
                    "lalu jalankan Smart Rescheduling untuk mengecek apakah timbul bentrok baru."
                ),
                activity_type=activity_type,
            )
        else:
            details.append(
                f"Hasil pemeriksaan: {student_id} SUDAH terdaftar pada {course_id} ({activity_type})."
            )
            return ComplaintVerificationResult(
                is_valid_issue=False,
                finding_code="ALREADY_ENROLLED",
                summary="Pengaduan tidak valid: mata kuliah tersebut sudah terdaftar pada KRS mahasiswa.",
                details=details,
                recommended_action="Tolak pengaduan dengan penjelasan bahwa KRS sudah tercatat di sistem.",
                activity_type=activity_type,
            )

    # Case 2: Schedule conflict report
    if complaint_type == "Jadwal Bentrok":
        if not is_enrolled:
            details.append(
                f"Mahasiswa {student_id} tidak terdaftar di {course_id} untuk aktivitas '{activity_type}'."
            )
            return ComplaintVerificationResult(
                is_valid_issue=False,
                finding_code="NOT_ENROLLED_FOR_CONFLICT",
                summary="Tidak ditemukan bentrok valid karena mahasiswa tidak terdaftar pada mata kuliah tersebut.",
                details=details,
                recommended_action=(
                    "Periksa apakah mahasiswa sebenarnya mengalami KRS tidak terdaftar, "
                    "atau tolak pengaduan bentrok."
                ),
                activity_type=activity_type,
            )

        if sched_df.empty or student_sched.empty:
            details.append("Jadwal belum dibuat di sistem.")
            return ComplaintVerificationResult(
                is_valid_issue=False,
                finding_code="NO_SCHEDULE_YET",
                summary="Jadwal belum tersedia untuk diverifikasi.",
                details=details,
                recommended_action="Buat jadwal terlebih dahulu pada halaman Hasil Jadwal.",
                activity_type=activity_type,
            )

        scheduled_rows = student_sched.dropna(subset=["slot_id"])
        # Check if reported course shares a slot with another course of this student
        target_rows = scheduled_rows[scheduled_rows["course_id"] == course_id]
        if target_rows.empty:
            details.append(f"Mata kuliah {course_id} belum memiliki penugasan slot pada jadwal '{activity_type}'.")
            return ComplaintVerificationResult(
                is_valid_issue=True,
                finding_code="COURSE_UNSCHEDULED",
                summary=f"Terverifikasi: {course_id} belum mendapatkan slot jadwal.",
                details=details,
                affected_courses=[course_id],
                recommended_action="Setujui pengaduan dan jalankan Smart Rescheduling untuk menempatkan mata kuliah ini.",
                activity_type=activity_type,
            )

        target_slot = str(target_rows.iloc[0]["slot_id"])
        target_day = str(target_rows.iloc[0]["day"])
        target_start = str(target_rows.iloc[0]["start_time"])
        target_end = str(target_rows.iloc[0]["end_time"])

        same_slot = scheduled_rows[
            (scheduled_rows["course_id"] != course_id)
            & (
                (scheduled_rows["slot_id"] == target_slot)
                | (
                    (scheduled_rows["day"] == target_day)
                    & (scheduled_rows["start_time"] < target_end)
                    & (scheduled_rows["end_time"] > target_start)
                )
            )
        ]

        if not same_slot.empty:
            conflicting_ids = sorted(same_slot["course_id"].astype(str).unique().tolist())
            details.append(
                f"BENTROK TERKONFIRMASI pada {target_day} {target_start}–{target_end} ({target_slot}) "
                f"antara {course_id} dan {', '.join(conflicting_ids)}."
            )
            return ComplaintVerificationResult(
                is_valid_issue=True,
                finding_code="CONFLICT_CONFIRMED",
                summary=f"Bentrok jadwal terkonfirmasi antara {course_id} dan {', '.join(conflicting_ids)}.",
                details=details,
                affected_courses=[course_id] + conflicting_ids,
                recommended_action="Setujui pengaduan dan jalankan Smart Rescheduling untuk memindahkan mata kuliah terdampak.",
                activity_type=activity_type,
            )

        details.append(
            f"Tidak ditemukan bentrok untuk {course_id} ({target_day} {target_start}–{target_end}). "
            f"Semua {len(scheduled_rows)} mata kuliah mahasiswa berada pada slot berbeda."
        )
        return ComplaintVerificationResult(
            is_valid_issue=False,
            finding_code="NO_CONFLICT_FOUND",
            summary="Hasil verifikasi: tidak ditemukan bentrok jadwal pada KRS mahasiswa saat ini.",
            details=details,
            recommended_action="Tolak pengaduan dan lampirkan jadwal aktual mahasiswa pada catatan admin.",
            activity_type=activity_type,
        )

    # Case 3: Incorrect enrollment info or other issues
    if is_enrolled:
        row = student_enr[student_enr["course_id"] == course_id].iloc[0]
        details.append(
            f"Data KRS saat ini: status '{row['enrollment_status']}', aktivitas '{row['activity_type']}'."
        )
        return ComplaintVerificationResult(
            is_valid_issue=True,
            finding_code="MANUAL_ADMIN_REVIEW",
            summary="Memerlukan tinjauan manual oleh Admin Akademik terhadap kesesuaian status KRS atau jadwal.",
            details=details,
            affected_courses=[course_id],
            recommended_action="Tinjau detail KRS mahasiswa, perbarui data bila perlu, lalu tandai Approved/Resolved atau Rejected.",
            activity_type=activity_type,
        )

    details.append("Mahasiswa belum tercatat pada mata kuliah tersebut untuk aktivitas yang diperiksa.")
    return ComplaintVerificationResult(
        is_valid_issue=False,
        finding_code="NOT_ENROLLED_GENERAL",
        summary="Mahasiswa tidak terdaftar pada mata kuliah yang dilaporkan untuk aktivitas ini.",
        details=details,
        recommended_action="Periksa jenis aktivitas (kuliah vs ujian) atau tolak pengaduan jika tidak sesuai data KRS.",
        activity_type=activity_type,
    )
