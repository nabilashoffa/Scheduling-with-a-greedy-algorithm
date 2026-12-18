"""Data processing, analytics, and CSV export helpers."""

from __future__ import annotations

from typing import Dict, Any

import pandas as pd

from database.database import DatabaseManager
from src.graph_builder import build_conflict_graph


def annotate_enrollments(enrollments_df: pd.DataFrame) -> pd.DataFrame:
    """Add cross-semester indicator and readable labels to enrollments DataFrame."""
    if enrollments_df.empty:
        return enrollments_df.copy()

    df = enrollments_df.copy()
    if "student_semester" in df.columns and "semester_offered" in df.columns:
        df["lintas_semester"] = df["student_semester"] != df["semester_offered"]
    else:
        df["lintas_semester"] = False
    return df


def compute_dashboard_metrics(db: DatabaseManager) -> Dict[str, Any]:
    """Compute real-time statistics from the database for the Admin Dashboard."""
    students_df = db.get_students()
    courses_df = db.get_courses()
    enrollments_df = db.get_enrollments()
    course_sched_df = db.get_schedule(activity_type="course")
    exam_sched_df = db.get_schedule(activity_type="exam")
    complaints_df = db.get_complaints()

    course_graph = build_conflict_graph(enrollments_df, courses_df, activity_type="course")
    exam_graph = build_conflict_graph(enrollments_df, courses_df, activity_type="exam")

    course_slots_used = int(course_sched_df["slot_id"].nunique()) if not course_sched_df.empty else 0
    exam_slots_used = int(exam_sched_df["slot_id"].nunique()) if not exam_sched_df.empty else 0

    course_status = db.get_metadata("course_schedule_status", "Belum Dibuat")
    exam_status = db.get_metadata("exam_schedule_status", "Belum Dibuat")

    pending_cnt = int((complaints_df["status"] == "Pending").sum()) if not complaints_df.empty else 0
    review_cnt = int((complaints_df["status"] == "Under Review").sum()) if not complaints_df.empty else 0
    approved_cnt = int((complaints_df["status"] == "Approved").sum()) if not complaints_df.empty else 0
    resolved_cnt = int((complaints_df["status"] == "Resolved").sum()) if not complaints_df.empty else 0
    rejected_cnt = int((complaints_df["status"] == "Rejected").sum()) if not complaints_df.empty else 0

    return {
        "total_students": len(students_df),
        "total_courses": len(courses_df),
        "total_enrollments": len(enrollments_df),
        "course_conflict_edges": course_graph.number_of_edges(),
        "exam_conflict_edges": exam_graph.number_of_edges(),
        "total_conflict_edges": course_graph.number_of_edges() + exam_graph.number_of_edges(),
        "course_slots_used": course_slots_used,
        "exam_slots_used": exam_slots_used,
        "total_slots_used": course_slots_used + exam_slots_used,
        "course_schedule_status": course_status,
        "exam_schedule_status": exam_status,
        "pending_complaints": pending_cnt,
        "under_review_complaints": review_cnt,
        "approved_complaints": approved_cnt,
        "resolved_complaints": resolved_cnt,
        "rejected_complaints": rejected_cnt,
        "total_complaints": len(complaints_df),
    }


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    """Serialize a DataFrame to UTF-8 BOM CSV bytes for smooth Excel/CSV download."""
    return df.to_csv(index=False).encode("utf-8-sig")
