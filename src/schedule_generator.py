"""Schedule generation, slot mapping, filtering, and timetable formatting."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import networkx as nx
import pandas as pd

from database.database import DatabaseManager
from src.data_processing import filter_df_by_term
from src.graph_builder import build_conflict_graph
from src.greedy_algorithm import WelshPowellResult, validate_coloring, welsh_powell_coloring

DAY_ORDER = {
    "Senin": 1,
    "Selasa": 2,
    "Rabu": 3,
    "Kamis": 4,
    "Jumat": 5,
    "Sabtu": 6,
    "Minggu": 7,
    "Monday": 1,
    "Tuesday": 2,
    "Wednesday": 3,
    "Thursday": 4,
    "Friday": 5,
    "Saturday": 6,
    "Sunday": 7,
}


@dataclass
class ScheduleGenerationResult:
    success: bool
    activity_type: str
    graph: nx.Graph
    wp_result: WelshPowellResult
    schedule_df: pd.DataFrame
    schedule_rows: List[Dict[str, Any]] = field(default_factory=list)
    slot_labels: Dict[int, str] = field(default_factory=dict)
    error_message: str = ""
    warnings: List[str] = field(default_factory=list)


def sort_time_slots(slots_df: pd.DataFrame) -> pd.DataFrame:
    if slots_df.empty:
        return slots_df.copy()
    df = slots_df.copy()
    df["_day_ord"] = df["day"].map(lambda d: DAY_ORDER.get(str(d).strip(), 99))
    df = df.sort_values(by=["_day_ord", "start_time", "slot_id"]).drop(columns=["_day_ord"]).reset_index(drop=True)
    return df


def generate_schedule(
    db: DatabaseManager,
    activity_type: str = "course",
    include_empty_courses: bool = False,
    term: Optional[str] = None,
) -> ScheduleGenerationResult:
    """Run Welsh–Powell Graph Coloring and map colors to real time slots for the given term."""
    enrollments_df = filter_df_by_term(
        db.get_enrollments(activity_type=activity_type), term, semester_col="semester_offered"
    )
    courses_df = filter_df_by_term(db.get_courses(), term, semester_col="semester_offered")
    slots_df = sort_time_slots(db.get_time_slots(activity_type=activity_type))

    G = build_conflict_graph(
        enrollments_df=enrollments_df,
        courses_df=courses_df,
        activity_type=activity_type,
        include_empty_courses=include_empty_courses,
    )
    wp_res = welsh_powell_coloring(G)

    if G.number_of_nodes() == 0:
        return ScheduleGenerationResult(
            success=False,
            activity_type=activity_type,
            graph=G,
            wp_result=wp_res,
            schedule_df=pd.DataFrame(),
            error_message=f"Tidak ada mata kuliah terdaftar untuk aktivitas '{activity_type}'. Tambahkan data KRS terlebih dahulu.",
        )

    if not wp_res.is_valid:
        return ScheduleGenerationResult(
            success=False,
            activity_type=activity_type,
            graph=G,
            wp_result=wp_res,
            schedule_df=pd.DataFrame(),
            error_message="Validasi pewarnaan gagal: ditemukan simpul bertetangga dengan warna sama.",
        )

    if slots_df.empty:
        return ScheduleGenerationResult(
            success=False,
            activity_type=activity_type,
            graph=G,
            wp_result=wp_res,
            schedule_df=pd.DataFrame(),
            error_message=f"Tidak ada slot waktu yang tersedia untuk aktivitas '{activity_type}'. Tambahkan slot waktu terlebih dahulu.",
        )

    if wp_res.num_colors > len(slots_df):
        return ScheduleGenerationResult(
            success=False,
            activity_type=activity_type,
            graph=G,
            wp_result=wp_res,
            schedule_df=pd.DataFrame(),
            error_message=(
                f"Slot waktu tidak mencukupi! Algoritma Welsh–Powell membutuhkan {wp_res.num_colors} slot, "
                f"tetapi hanya tersedia {len(slots_df)} slot waktu untuk aktivitas '{activity_type}'. "
                f"Tambahkan minimal {wp_res.num_colors - len(slots_df)} slot waktu baru sebelum membuat jadwal."
            ),
        )

    slot_records = slots_df.to_dict(orient="records")
    slot_labels = {
        idx: f"Slot {idx + 1}: {s['day']} {s['start_time']}–{s['end_time']} ({s['slot_id']})"
        for idx, s in enumerate(slot_records)
    }

    rows: List[Dict[str, Any]] = []
    display_rows: List[Dict[str, Any]] = []

    for cid, color_idx in sorted(wp_res.coloring.items(), key=lambda x: (x[1], x[0])):
        slot = slot_records[color_idx]
        node_data = G.nodes[cid]
        rows.append(
            {
                "course_id": cid,
                "activity_type": activity_type,
                "color_index": color_idx,
                "slot_id": slot["slot_id"],
            }
        )
        display_rows.append(
            {
                "course_id": cid,
                "course_name": node_data.get("course_name", cid),
                "program_studi": node_data.get("program_studi", ""),
                "semester_offered": node_data.get("semester_offered", 0),
                "sks": node_data.get("sks", 0),
                "activity_type": activity_type,
                "slot_number": color_idx + 1,
                "color_index": color_idx,
                "slot_id": slot["slot_id"],
                "day": slot["day"],
                "start_time": slot["start_time"],
                "end_time": slot["end_time"],
                "enrolled_students": node_data.get("enrolled_students", 0),
            }
        )

    schedule_df = pd.DataFrame(display_rows)
    return ScheduleGenerationResult(
        success=True,
        activity_type=activity_type,
        graph=G,
        wp_result=wp_res,
        schedule_df=schedule_df,
        schedule_rows=rows,
        slot_labels=slot_labels,
    )


def verify_schedule_conflict_free(
    schedule_df: pd.DataFrame,
    enrollments_df: pd.DataFrame,
    courses_df: pd.DataFrame,
    activity_type: str,
) -> tuple[bool, List[tuple[str, str]]]:
    """Verify a persisted or candidate schedule against the actual conflict graph."""
    G = build_conflict_graph(enrollments_df, courses_df, activity_type=activity_type)
    if G.number_of_nodes() == 0:
        return True, []

    sub = schedule_df[schedule_df["activity_type"] == activity_type] if not schedule_df.empty else pd.DataFrame()
    coloring: Dict[str, int] = {}
    for _, r in sub.iterrows():
        coloring[str(r["course_id"])] = int(r["color_index"])

    return validate_coloring(G, coloring)


def build_timetable_matrix(schedule_df: pd.DataFrame) -> pd.DataFrame:
    """Pivot a schedule DataFrame into a clean Day x Time Range timetable grid."""
    if schedule_df is None or schedule_df.empty:
        return pd.DataFrame()

    df = schedule_df.dropna(subset=["day", "start_time", "end_time"]).copy()
    if df.empty:
        return pd.DataFrame()

    df["time_range"] = df["start_time"].astype(str) + " – " + df["end_time"].astype(str)
    df["cell_label"] = df.apply(
        lambda r: f"{r['course_id']} - {r['course_name']}"
        + (f" [{str(r['enrollment_status']).upper()}]" if "enrollment_status" in r and pd.notna(r["enrollment_status"]) else ""),
        axis=1,
    )

    days = sorted(df["day"].unique(), key=lambda d: DAY_ORDER.get(str(d), 99))
    times = sorted(df["time_range"].unique())

    grid = pd.DataFrame("", index=times, columns=days)
    grid.index.name = "Jam"

    for _, r in df.iterrows():
        t = r["time_range"]
        d = r["day"]
        existing = grid.at[t, d]
        grid.at[t, d] = f"{existing} | {r['cell_label']}" if existing else r["cell_label"]

    return grid


def get_cohort_schedule(db: DatabaseManager, angkatan: int, activity_type: str) -> pd.DataFrame:
    """Return courses taken by students in a specific cohort (angkatan) with assigned schedule."""
    enrollments_df = db.get_enrollments(activity_type=activity_type)
    sched_df = db.get_schedule(activity_type=activity_type)
    if enrollments_df.empty or sched_df.empty:
        return pd.DataFrame()

    cohort_enr = enrollments_df[enrollments_df["angkatan"] == int(angkatan)]
    if cohort_enr.empty:
        return pd.DataFrame()

    cohort_counts = (
        cohort_enr.groupby("course_id")["student_id"]
        .nunique()
        .reset_index()
        .rename(columns={"student_id": "mahasiswa_angkatan_ini"})
    )
    merged = sched_df.merge(cohort_counts, on="course_id", how="inner")
    return merged.sort_values(by=["color_index", "course_id"]).reset_index(drop=True)
