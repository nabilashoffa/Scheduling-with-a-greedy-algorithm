"""Authentication and role-based access control (RBAC) for Smart Academic Scheduler."""

from __future__ import annotations

import os
from typing import Any, Dict, Optional, Tuple

from database.database import DatabaseManager

ROLE_ADMIN = "admin"
ROLE_STUDENT = "student"

# Demo credentials (configurable via environment variables for deployment)
DEMO_ADMIN_USERNAME = os.getenv("SCHEDULER_DEMO_ADMIN_USER", "admin")
DEMO_ADMIN_PASSWORD = os.getenv("SCHEDULER_DEMO_ADMIN_PASS", "admin123")
DEMO_STUDENT_DEFAULT_PASSWORD = os.getenv("SCHEDULER_DEMO_STUDENT_PASS", "mahasiswa123")


def authenticate_user(
    db: DatabaseManager,
    role: str,
    username: str,
    password: str,
) -> Tuple[bool, Optional[Dict[str, Any]], str]:
    """Authenticate an Admin Akademik or Mahasiswa using demo credentials.

    Returns:
        (success, user_dict, message)
    """
    uname = (username or "").strip()
    pwd = (password or "").strip()

    if not uname or not pwd:
        return False, None, "Username/NIM dan kata sandi wajib diisi."

    if role == ROLE_ADMIN:
        if uname.lower() == DEMO_ADMIN_USERNAME.lower() and pwd == DEMO_ADMIN_PASSWORD:
            return (
                True,
                {
                    "role": ROLE_ADMIN,
                    "username": DEMO_ADMIN_USERNAME,
                    "display_name": "Admin Akademik",
                    "student_id": None,
                },
                "Login Admin Akademik berhasil.",
            )
        return False, None, "Username atau kata sandi Admin Akademik tidak valid."

    if role == ROLE_STUDENT:
        student = db.get_student(uname.upper()) or db.get_student(uname)
        if not student:
            return False, None, f"NIM / ID Mahasiswa '{uname}' tidak ditemukan dalam data akademik."
        # Demo student password accepts either student_id (case-insensitive) or default demo password
        if pwd.lower() == student["student_id"].lower() or pwd == DEMO_STUDENT_DEFAULT_PASSWORD:
            return (
                True,
                {
                    "role": ROLE_STUDENT,
                    "username": student["student_id"],
                    "display_name": student["student_name"],
                    "student_id": student["student_id"],
                    "program_studi": student["program_studi"],
                    "angkatan": student["angkatan"],
                    "semester": student["semester"],
                },
                f"Selamat datang, {student['student_name']}!",
            )
        return False, None, "Kata sandi Mahasiswa tidak valid. Gunakan NIM atau kata sandi demo."

    return False, None, "Peran pengguna tidak dikenali."


def can_access_student_record(current_user: Optional[Dict[str, Any]], target_student_id: str) -> bool:
    """Enforce strict student data isolation.

    Admins may access any student record.
    Students may ONLY access their own student_id.
    """
    if not current_user:
        return False
    role = current_user.get("role")
    if role == ROLE_ADMIN:
        return True
    if role == ROLE_STUDENT:
        own_id = str(current_user.get("student_id") or "").strip().upper()
        req_id = str(target_student_id or "").strip().upper()
        return bool(own_id) and own_id == req_id
    return False


def enforce_student_access(current_user: Optional[Dict[str, Any]], target_student_id: str) -> str:
    """Return authorized student_id or raise PermissionError if unauthorized."""
    if not can_access_student_record(current_user, target_student_id):
        raise PermissionError(
            "Akses ditolak: Anda tidak memiliki izin untuk melihat data akademik mahasiswa lain."
        )
    if current_user and current_user.get("role") == ROLE_STUDENT:
        return str(current_user["student_id"])
    return str(target_student_id).strip()


def can_access_admin_feature(current_user: Optional[Dict[str, Any]]) -> bool:
    """Return True only if the current user is an authenticated Admin."""
    return bool(current_user and current_user.get("role") == ROLE_ADMIN)
