"""SQLite persistence layer for Smart Academic Scheduler."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Generator, Iterable, List, Optional

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "scheduler.db"
SAMPLE_DATA_DIR = BASE_DIR / "data" / "sample_data"


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class DatabaseManager:
    """Manages SQLite schema, CRUD operations, and sample data seeding."""

    def __init__(self, db_path: Optional[Path | str] = None) -> None:
        self.db_path = Path(db_path) if db_path else DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    @contextmanager
    def connect(self) -> Generator[sqlite3.Connection, None, None]:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_db(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS students (
                    student_id TEXT PRIMARY KEY,
                    student_name TEXT NOT NULL,
                    program_studi TEXT NOT NULL,
                    angkatan INTEGER NOT NULL,
                    semester INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS courses (
                    course_id TEXT PRIMARY KEY,
                    course_name TEXT NOT NULL,
                    semester_offered INTEGER NOT NULL,
                    sks INTEGER NOT NULL,
                    program_studi TEXT NOT NULL,
                    prerequisites TEXT DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS prerequisites (
                    course_id TEXT NOT NULL,
                    prerequisite_course_id TEXT NOT NULL,
                    PRIMARY KEY (course_id, prerequisite_course_id)
                );

                CREATE TABLE IF NOT EXISTS enrollments (
                    enrollment_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id TEXT NOT NULL,
                    course_id TEXT NOT NULL,
                    activity_type TEXT NOT NULL CHECK(activity_type IN ('course', 'exam')),
                    enrollment_status TEXT NOT NULL CHECK(enrollment_status IN ('regular', 'retake')),
                    UNIQUE(student_id, course_id, activity_type),
                    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
                    FOREIGN KEY (course_id) REFERENCES courses(course_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS time_slots (
                    slot_id TEXT PRIMARY KEY,
                    day TEXT NOT NULL,
                    start_time TEXT NOT NULL,
                    end_time TEXT NOT NULL,
                    activity_type TEXT NOT NULL CHECK(activity_type IN ('course', 'exam'))
                );

                CREATE TABLE IF NOT EXISTS schedules (
                    schedule_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    course_id TEXT NOT NULL,
                    activity_type TEXT NOT NULL CHECK(activity_type IN ('course', 'exam')),
                    color_index INTEGER NOT NULL,
                    slot_id TEXT NOT NULL,
                    is_published INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL,
                    UNIQUE(course_id, activity_type)
                );

                CREATE TABLE IF NOT EXISTS complaints (
                    complaint_id TEXT PRIMARY KEY,
                    student_id TEXT NOT NULL,
                    course_id TEXT NOT NULL,
                    complaint_type TEXT NOT NULL,
                    description TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'Pending',
                    admin_notes TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS revision_history (
                    revision_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    activity_type TEXT NOT NULL,
                    affected_courses TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    previous_schedule_json TEXT NOT NULL,
                    revised_schedule_json TEXT NOT NULL,
                    approval_status TEXT NOT NULL DEFAULT 'Approved',
                    complaint_id TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS app_metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )

    def is_empty(self) -> bool:
        with self.connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM students").fetchone()
            return int(row["cnt"]) == 0

    def seed_sample_data(self, sample_dir: Optional[Path] = None, force: bool = False) -> None:
        """Populate database from sample CSV datasets if empty or force=True."""
        sdir = sample_dir or SAMPLE_DATA_DIR
        if not force and not self.is_empty():
            return

        with self.connect() as conn:
            if force:
                for table in (
                    "schedules",
                    "complaints",
                    "revision_history",
                    "enrollments",
                    "prerequisites",
                    "time_slots",
                    "courses",
                    "students",
                    "app_metadata",
                ):
                    conn.execute(f"DELETE FROM {table}")

        students_df = pd.read_csv(sdir / "students.csv")
        courses_df = pd.read_csv(sdir / "courses.csv")
        prereq_df = pd.read_csv(sdir / "prerequisites.csv")
        enrollments_df = pd.read_csv(sdir / "enrollments.csv")
        slots_df = pd.read_csv(sdir / "time_slots.csv")
        complaints_df = pd.read_csv(sdir / "complaints.csv")

        # Map prerequisite strings onto courses table
        prereq_map: Dict[str, List[str]] = {}
        for _, r in prereq_df.iterrows():
            prereq_map.setdefault(str(r["course_id"]).strip(), []).append(
                str(r["prerequisite_course_id"]).strip()
            )
        courses_df["prerequisites"] = courses_df["course_id"].apply(
            lambda cid: ", ".join(prereq_map.get(str(cid).strip(), []))
        )

        self.bulk_upsert_students(students_df)
        self.bulk_upsert_courses(courses_df)
        self.bulk_replace_prerequisites(prereq_df)
        self.bulk_upsert_time_slots(slots_df)
        self.bulk_upsert_enrollments(enrollments_df)

        with self.connect() as conn:
            for _, row in complaints_df.iterrows():
                created = str(row.get("created_at", _now_str()))
                conn.execute(
                    """
                    INSERT OR REPLACE INTO complaints
                    (complaint_id, student_id, course_id, complaint_type, description, status, admin_notes, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(row["complaint_id"]).strip(),
                        str(row["student_id"]).strip(),
                        str(row["course_id"]).strip(),
                        str(row["complaint_type"]).strip(),
                        str(row["description"]).strip(),
                        str(row["status"]).strip(),
                        "" if str(row["status"]).strip() != "Resolved" else "Sudah diverifikasi dan jadwal ujian telah disesuaikan.",
                        created,
                        created,
                    ),
                )

    # ------------------------------------------------------------------
    # Metadata
    # ------------------------------------------------------------------
    def set_metadata(self, key: str, value: str) -> None:
        with self.connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO app_metadata (key, value) VALUES (?, ?)",
                (key, value),
            )

    def get_metadata(self, key: str, default: str = "") -> str:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT value FROM app_metadata WHERE key = ?", (key,)
            ).fetchone()
            return str(row["value"]) if row else default

    # ------------------------------------------------------------------
    # Students CRUD
    # ------------------------------------------------------------------
    def get_students(self) -> pd.DataFrame:
        with self.connect() as conn:
            return pd.read_sql_query(
                "SELECT student_id, student_name, program_studi, angkatan, semester FROM students ORDER BY student_id",
                conn,
            )

    def get_student(self, student_id: str) -> Optional[Dict[str, Any]]:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT student_id, student_name, program_studi, angkatan, semester FROM students WHERE student_id = ?",
                (student_id,),
            ).fetchone()
            return dict(row) if row else None

    def upsert_student(
        self,
        student_id: str,
        student_name: str,
        program_studi: str,
        angkatan: int,
        semester: int,
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO students (student_id, student_name, program_studi, angkatan, semester)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(student_id) DO UPDATE SET
                    student_name = excluded.student_name,
                    program_studi = excluded.program_studi,
                    angkatan = excluded.angkatan,
                    semester = excluded.semester
                """,
                (student_id.strip(), student_name.strip(), program_studi.strip(), int(angkatan), int(semester)),
            )

    def bulk_upsert_students(self, df: pd.DataFrame) -> int:
        count = 0
        with self.connect() as conn:
            for _, r in df.iterrows():
                conn.execute(
                    """
                    INSERT INTO students (student_id, student_name, program_studi, angkatan, semester)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(student_id) DO UPDATE SET
                        student_name = excluded.student_name,
                        program_studi = excluded.program_studi,
                        angkatan = excluded.angkatan,
                        semester = excluded.semester
                    """,
                    (
                        str(r["student_id"]).strip(),
                        str(r["student_name"]).strip(),
                        str(r["program_studi"]).strip(),
                        int(r["angkatan"]),
                        int(r["semester"]),
                    ),
                )
                count += 1
        return count

    def delete_student(self, student_id: str) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM students WHERE student_id = ?", (student_id,))

    # ------------------------------------------------------------------
    # Courses CRUD
    # ------------------------------------------------------------------
    def get_courses(self) -> pd.DataFrame:
        with self.connect() as conn:
            return pd.read_sql_query(
                "SELECT course_id, course_name, semester_offered, sks, program_studi, prerequisites FROM courses ORDER BY course_id",
                conn,
            )

    def get_course(self, course_id: str) -> Optional[Dict[str, Any]]:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT course_id, course_name, semester_offered, sks, program_studi, prerequisites FROM courses WHERE course_id = ?",
                (course_id,),
            ).fetchone()
            return dict(row) if row else None

    def upsert_course(
        self,
        course_id: str,
        course_name: str,
        semester_offered: int,
        sks: int,
        program_studi: str,
        prerequisites: str = "",
    ) -> None:
        cid = course_id.strip()
        prereq_clean = ", ".join([p.strip() for p in str(prerequisites or "").split(",") if p.strip()])
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO courses (course_id, course_name, semester_offered, sks, program_studi, prerequisites)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(course_id) DO UPDATE SET
                    course_name = excluded.course_name,
                    semester_offered = excluded.semester_offered,
                    sks = excluded.sks,
                    program_studi = excluded.program_studi,
                    prerequisites = excluded.prerequisites
                """,
                (cid, course_name.strip(), int(semester_offered), int(sks), program_studi.strip(), prereq_clean),
            )
            conn.execute("DELETE FROM prerequisites WHERE course_id = ?", (cid,))
            for p in [x.strip() for x in prereq_clean.split(",") if x.strip()]:
                conn.execute(
                    "INSERT OR IGNORE INTO prerequisites (course_id, prerequisite_course_id) VALUES (?, ?)",
                    (cid, p),
                )

    def bulk_upsert_courses(self, df: pd.DataFrame) -> int:
        count = 0
        with self.connect() as conn:
            for _, r in df.iterrows():
                prereq_val = ""
                if "prerequisites" in df.columns and pd.notna(r.get("prerequisites")):
                    prereq_val = str(r["prerequisites"]).strip()
                conn.execute(
                    """
                    INSERT INTO courses (course_id, course_name, semester_offered, sks, program_studi, prerequisites)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(course_id) DO UPDATE SET
                        course_name = excluded.course_name,
                        semester_offered = excluded.semester_offered,
                        sks = excluded.sks,
                        program_studi = excluded.program_studi,
                        prerequisites = excluded.prerequisites
                    """,
                    (
                        str(r["course_id"]).strip(),
                        str(r["course_name"]).strip(),
                        int(r["semester_offered"]),
                        int(r["sks"]),
                        str(r["program_studi"]).strip(),
                        prereq_val,
                    ),
                )
                count += 1
        return count

    def bulk_replace_prerequisites(self, df: pd.DataFrame) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM prerequisites")
            for _, r in df.iterrows():
                conn.execute(
                    "INSERT OR IGNORE INTO prerequisites (course_id, prerequisite_course_id) VALUES (?, ?)",
                    (str(r["course_id"]).strip(), str(r["prerequisite_course_id"]).strip()),
                )

    def delete_course(self, course_id: str) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM courses WHERE course_id = ?", (course_id,))
            conn.execute("DELETE FROM schedules WHERE course_id = ?", (course_id,))
            conn.execute("DELETE FROM prerequisites WHERE course_id = ? OR prerequisite_course_id = ?", (course_id, course_id))

    # ------------------------------------------------------------------
    # Enrollments CRUD
    # ------------------------------------------------------------------
    def get_enrollments(self, activity_type: Optional[str] = None, student_id: Optional[str] = None) -> pd.DataFrame:
        query = """
            SELECT e.enrollment_id, e.student_id, s.student_name, s.angkatan, s.semester AS student_semester,
                   e.course_id, c.course_name, c.semester_offered,
                   e.activity_type, e.enrollment_status
            FROM enrollments e
            LEFT JOIN students s ON e.student_id = s.student_id
            LEFT JOIN courses c ON e.course_id = c.course_id
        """
        clauses: List[str] = []
        params: List[Any] = []
        if activity_type:
            clauses.append("e.activity_type = ?")
            params.append(activity_type)
        if student_id:
            clauses.append("e.student_id = ?")
            params.append(student_id)
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY e.student_id, e.course_id, e.activity_type"
        with self.connect() as conn:
            return pd.read_sql_query(query, conn, params=params)

    def upsert_enrollment(
        self,
        student_id: str,
        course_id: str,
        activity_type: str,
        enrollment_status: str,
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO enrollments (student_id, course_id, activity_type, enrollment_status)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(student_id, course_id, activity_type) DO UPDATE SET
                    enrollment_status = excluded.enrollment_status
                """,
                (student_id.strip(), course_id.strip(), activity_type.strip().lower(), enrollment_status.strip().lower()),
            )

    def bulk_upsert_enrollments(self, df: pd.DataFrame) -> int:
        count = 0
        with self.connect() as conn:
            for _, r in df.iterrows():
                conn.execute(
                    """
                    INSERT INTO enrollments (student_id, course_id, activity_type, enrollment_status)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(student_id, course_id, activity_type) DO UPDATE SET
                        enrollment_status = excluded.enrollment_status
                    """,
                    (
                        str(r["student_id"]).strip(),
                        str(r["course_id"]).strip(),
                        str(r["activity_type"]).strip().lower(),
                        str(r["enrollment_status"]).strip().lower(),
                    ),
                )
                count += 1
        return count

    def delete_enrollment(self, student_id: str, course_id: str, activity_type: str) -> None:
        with self.connect() as conn:
            conn.execute(
                "DELETE FROM enrollments WHERE student_id = ? AND course_id = ? AND activity_type = ?",
                (student_id, course_id, activity_type),
            )

    # ------------------------------------------------------------------
    # Time Slots CRUD
    # ------------------------------------------------------------------
    def get_time_slots(self, activity_type: Optional[str] = None) -> pd.DataFrame:
        query = "SELECT slot_id, day, start_time, end_time, activity_type FROM time_slots"
        params: List[Any] = []
        if activity_type:
            query += " WHERE activity_type = ?"
            params.append(activity_type)
        query += " ORDER BY slot_id"
        with self.connect() as conn:
            return pd.read_sql_query(query, conn, params=params)

    def upsert_time_slot(
        self,
        slot_id: str,
        day: str,
        start_time: str,
        end_time: str,
        activity_type: str,
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO time_slots (slot_id, day, start_time, end_time, activity_type)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(slot_id) DO UPDATE SET
                    day = excluded.day,
                    start_time = excluded.start_time,
                    end_time = excluded.end_time,
                    activity_type = excluded.activity_type
                """,
                (slot_id.strip(), day.strip(), start_time.strip(), end_time.strip(), activity_type.strip().lower()),
            )

    def bulk_upsert_time_slots(self, df: pd.DataFrame) -> int:
        count = 0
        with self.connect() as conn:
            for _, r in df.iterrows():
                conn.execute(
                    """
                    INSERT INTO time_slots (slot_id, day, start_time, end_time, activity_type)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(slot_id) DO UPDATE SET
                        day = excluded.day,
                        start_time = excluded.start_time,
                        end_time = excluded.end_time,
                        activity_type = excluded.activity_type
                    """,
                    (
                        str(r["slot_id"]).strip(),
                        str(r["day"]).strip(),
                        str(r["start_time"]).strip(),
                        str(r["end_time"]).strip(),
                        str(r["activity_type"]).strip().lower(),
                    ),
                )
                count += 1
        return count

    def delete_time_slot(self, slot_id: str) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM time_slots WHERE slot_id = ?", (slot_id,))

    # ------------------------------------------------------------------
    # Schedules CRUD
    # ------------------------------------------------------------------
    def save_schedule(
        self,
        activity_type: str,
        schedule_rows: Iterable[Dict[str, Any]],
        is_published: bool = False,
    ) -> None:
        now = _now_str()
        pub_int = 1 if is_published else 0
        with self.connect() as conn:
            conn.execute("DELETE FROM schedules WHERE activity_type = ?", (activity_type,))
            for row in schedule_rows:
                conn.execute(
                    """
                    INSERT INTO schedules (course_id, activity_type, color_index, slot_id, is_published, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(row["course_id"]),
                        activity_type,
                        int(row["color_index"]),
                        str(row["slot_id"]),
                        pub_int,
                        now,
                    ),
                )
        self.set_metadata(f"{activity_type}_schedule_status", "Published" if is_published else "Draft")
        self.set_metadata(f"{activity_type}_schedule_updated_at", now)

    def publish_schedule(self, activity_type: str) -> None:
        now = _now_str()
        with self.connect() as conn:
            conn.execute(
                "UPDATE schedules SET is_published = 1, updated_at = ? WHERE activity_type = ?",
                (now, activity_type),
            )
        self.set_metadata(f"{activity_type}_schedule_status", "Published")
        self.set_metadata(f"{activity_type}_schedule_updated_at", now)

    def unpublish_schedule(self, activity_type: str) -> None:
        now = _now_str()
        with self.connect() as conn:
            conn.execute(
                "UPDATE schedules SET is_published = 0, updated_at = ? WHERE activity_type = ?",
                (now, activity_type),
            )
        self.set_metadata(f"{activity_type}_schedule_status", "Draft")

    def get_schedule(self, activity_type: Optional[str] = None, published_only: bool = False) -> pd.DataFrame:
        query = """
            SELECT sc.course_id, c.course_name, c.semester_offered, c.sks, c.program_studi,
                   sc.activity_type, sc.color_index, sc.slot_id,
                   ts.day, ts.start_time, ts.end_time,
                   sc.is_published, sc.updated_at,
                   (SELECT COUNT(DISTINCT e.student_id)
                    FROM enrollments e
                    WHERE e.course_id = sc.course_id AND e.activity_type = sc.activity_type) AS enrolled_students
            FROM schedules sc
            LEFT JOIN courses c ON sc.course_id = c.course_id
            LEFT JOIN time_slots ts ON sc.slot_id = ts.slot_id
        """
        clauses: List[str] = []
        params: List[Any] = []
        if activity_type:
            clauses.append("sc.activity_type = ?")
            params.append(activity_type)
        if published_only:
            clauses.append("sc.is_published = 1")
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY sc.activity_type, sc.color_index, sc.course_id"
        with self.connect() as conn:
            return pd.read_sql_query(query, conn, params=params)

    def get_student_schedule(self, student_id: str, activity_type: Optional[str] = None, published_only: bool = True) -> pd.DataFrame:
        query = """
            SELECT e.student_id, e.course_id, c.course_name, c.semester_offered, c.sks,
                   e.activity_type, e.enrollment_status,
                   sc.color_index, sc.slot_id, ts.day, ts.start_time, ts.end_time, sc.is_published
            FROM enrollments e
            JOIN courses c ON e.course_id = c.course_id
            LEFT JOIN schedules sc ON e.course_id = sc.course_id AND e.activity_type = sc.activity_type
            LEFT JOIN time_slots ts ON sc.slot_id = ts.slot_id
            WHERE e.student_id = ?
        """
        params: List[Any] = [student_id]
        if activity_type:
            query += " AND e.activity_type = ?"
            params.append(activity_type)
        if published_only:
            query += " AND sc.is_published = 1"
        query += " ORDER BY e.activity_type, ts.slot_id, e.course_id"
        with self.connect() as conn:
            return pd.read_sql_query(query, conn, params=params)

    # ------------------------------------------------------------------
    # Complaints CRUD
    # ------------------------------------------------------------------
    def get_complaints(self, student_id: Optional[str] = None) -> pd.DataFrame:
        query = """
            SELECT cp.complaint_id, cp.student_id, s.student_name, s.angkatan, s.semester,
                   cp.course_id, c.course_name,
                   cp.complaint_type, cp.description, cp.status, cp.admin_notes,
                   cp.created_at, cp.updated_at
            FROM complaints cp
            LEFT JOIN students s ON cp.student_id = s.student_id
            LEFT JOIN courses c ON cp.course_id = c.course_id
        """
        params: List[Any] = []
        if student_id:
            query += " WHERE cp.student_id = ?"
            params.append(student_id)
        query += " ORDER BY cp.created_at DESC"
        with self.connect() as conn:
            return pd.read_sql_query(query, conn, params=params)

    def create_complaint(
        self,
        student_id: str,
        course_id: str,
        complaint_type: str,
        description: str,
    ) -> str:
        now = _now_str()
        with self.connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM complaints").fetchone()
            next_num = int(row["cnt"]) + 1
            cid = f"CMP{next_num:03d}"
            while conn.execute("SELECT 1 FROM complaints WHERE complaint_id = ?", (cid,)).fetchone():
                next_num += 1
                cid = f"CMP{next_num:03d}"
            conn.execute(
                """
                INSERT INTO complaints
                (complaint_id, student_id, course_id, complaint_type, description, status, admin_notes, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, 'Pending', '', ?, ?)
                """,
                (cid, student_id.strip(), course_id.strip(), complaint_type.strip(), description.strip(), now, now),
            )
            return cid

    def update_complaint(self, complaint_id: str, status: str, admin_notes: str = "") -> None:
        now = _now_str()
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE complaints
                SET status = ?, admin_notes = ?, updated_at = ?
                WHERE complaint_id = ?
                """,
                (status, admin_notes.strip(), now, complaint_id),
            )

    # ------------------------------------------------------------------
    # Revision History CRUD
    # ------------------------------------------------------------------
    def add_revision_history(
        self,
        activity_type: str,
        affected_courses: List[str],
        reason: str,
        previous_schedule: Dict[str, Any],
        revised_schedule: Dict[str, Any],
        approval_status: str = "Approved",
        complaint_id: str = "",
    ) -> int:
        now = _now_str()
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO revision_history
                (activity_type, affected_courses, reason, previous_schedule_json, revised_schedule_json, approval_status, complaint_id, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    activity_type,
                    ", ".join(affected_courses),
                    reason.strip(),
                    json.dumps(previous_schedule, ensure_ascii=False),
                    json.dumps(revised_schedule, ensure_ascii=False),
                    approval_status,
                    complaint_id,
                    now,
                ),
            )
            return int(cur.lastrowid)

    def get_revision_history(self) -> pd.DataFrame:
        with self.connect() as conn:
            return pd.read_sql_query(
                """
                SELECT revision_id, activity_type, affected_courses, reason,
                       previous_schedule_json, revised_schedule_json,
                       approval_status, complaint_id, created_at
                FROM revision_history
                ORDER BY revision_id DESC
                """,
                conn,
            )
