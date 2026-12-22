"""Smart Incremental Rescheduling module.

Note on algorithmic distinction:
- Initial schedule generation uses the mandatory Welsh–Powell Greedy Graph Coloring algorithm.
- Smart Rescheduling uses a separate controlled incremental revision procedure that prioritizes
  preserving unaffected course assignments and only expands to neighboring vertices if no valid
  local reassignment exists.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

import networkx as nx
import pandas as pd

from database.database import DatabaseManager
from src.data_processing import filter_df_by_term
from src.graph_builder import build_conflict_graph
from src.greedy_algorithm import validate_coloring
from src.schedule_generator import sort_time_slots


@dataclass
class ReschedulingResult:
    success: bool
    activity_type: str
    strategy_used: str
    message: str
    previous_coloring: Dict[str, int]
    revised_coloring: Dict[str, int]
    affected_courses: List[str] = field(default_factory=list)
    changed_courses: List[str] = field(default_factory=list)
    preserved_courses: List[str] = field(default_factory=list)
    comparison_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    schedule_rows: List[Dict[str, Any]] = field(default_factory=list)
    is_valid: bool = False


def _backtrack_assign(
    G: nx.Graph,
    mutable_nodes: List[str],
    fixed_coloring: Dict[str, int],
    previous_coloring: Dict[str, int],
    num_slots: int,
    max_steps: int = 50000,
) -> Optional[Dict[str, int]]:
    """Bounded backtracking search for mutable_nodes while keeping fixed_coloring intact.

    Tries each node's previous color first (if valid) to minimize unnecessary changes.
    """
    assignment = dict(fixed_coloring)
    # Order mutable nodes by descending degree in G (most constrained first)
    ordered = sorted(mutable_nodes, key=lambda n: (-G.degree(n), str(n)))
    steps = [0]

    def dfs(idx: int) -> bool:
        steps[0] += 1
        if steps[0] > max_steps:
            return False
        if idx == len(ordered):
            return True

        node = ordered[idx]
        neighbor_colors = {assignment[nbr] for nbr in G.neighbors(node) if nbr in assignment}

        # Prefer keeping previous color first if it is within range, then smallest available slots
        prev_c = previous_coloring.get(node)
        candidate_colors: List[int] = []
        if prev_c is not None and 0 <= prev_c < num_slots:
            candidate_colors.append(prev_c)
        for c in range(num_slots):
            if c not in candidate_colors:
                candidate_colors.append(c)

        for c in candidate_colors:
            if c not in neighbor_colors:
                assignment[node] = c
                if dfs(idx + 1):
                    return True
                del assignment[node]
        return False

    if dfs(0):
        return assignment
    return None


def compute_smart_reschedule(
    G: nx.Graph,
    previous_coloring: Dict[str, int],
    affected_courses: List[str],
    num_available_slots: int,
    activity_type: str = "course",
    slots_df: Optional[pd.DataFrame] = None,
) -> ReschedulingResult:
    """Perform incremental minimal-disruption rescheduling on conflict graph G.

    Stages:
    1. Local revision: move only affected/unassigned/conflicting courses; freeze all others.
    2. Neighborhood expansion (1-hop): allow immediate neighbors of affected courses to move.
    3. Connected-component revision: allow connected components containing affected courses to move.
    If no valid solution fits within `num_available_slots`, notify administrator clearly.
    """
    all_nodes = sorted([str(n) for n in G.nodes()])
    if not all_nodes:
        return ReschedulingResult(
            success=False,
            activity_type=activity_type,
            strategy_used="none",
            message="Graf konflik kosong. Tidak ada mata kuliah untuk dijadwal ulang.",
            previous_coloring=dict(previous_coloring),
            revised_coloring={},
            is_valid=False,
        )

    if num_available_slots <= 0:
        return ReschedulingResult(
            success=False,
            activity_type=activity_type,
            strategy_used="none",
            message="Tidak ada slot waktu yang tersedia untuk revisi jadwal.",
            previous_coloring=dict(previous_coloring),
            revised_coloring=dict(previous_coloring),
            affected_courses=list(affected_courses),
            is_valid=False,
        )

    # Identify nodes that MUST be considered: explicitly affected, newly added/unassigned, or currently conflicting
    must_handle: Set[str] = {c for c in affected_courses if c in G}
    for node in all_nodes:
        if node not in previous_coloring or previous_coloring[node] is None or previous_coloring[node] >= num_available_slots:
            must_handle.add(node)

    for u, v in G.edges():
        if previous_coloring.get(u) is not None and previous_coloring.get(u) == previous_coloring.get(v):
            # Prefer moving the one in affected_courses; if neither, include both
            if u in must_handle or v in must_handle:
                pass
            else:
                must_handle.add(str(u))
                must_handle.add(str(v))

    # If the schedule is already valid and no affected course needs moving, check if affected courses can stay or move
    is_prev_valid, _ = validate_coloring(G, {n: previous_coloring[n] for n in all_nodes if n in previous_coloring})
    if not must_handle and is_prev_valid:
        return _build_result(
            success=True,
            activity_type=activity_type,
            strategy_used="no_change_needed",
            message="Jadwal saat ini sudah bebas bentrok untuk seluruh mata kuliah.",
            G=G,
            previous_coloring=previous_coloring,
            revised_coloring={n: previous_coloring[n] for n in all_nodes},
            affected_courses=[],
            slots_df=slots_df,
        )

    # Stage 1: Local revision (only must_handle nodes can change)
    fixed_stage1 = {n: previous_coloring[n] for n in all_nodes if n not in must_handle and n in previous_coloring}
    # Verify fixed_stage1 itself has no internal conflicts
    fixed_sub = G.subgraph(fixed_stage1.keys())
    stage1_fixed_ok, _ = validate_coloring(fixed_sub, fixed_stage1)

    revised: Optional[Dict[str, int]] = None
    strategy = ""

    if stage1_fixed_ok:
        revised = _backtrack_assign(
            G=G,
            mutable_nodes=sorted(must_handle),
            fixed_coloring=fixed_stage1,
            previous_coloring=previous_coloring,
            num_slots=num_available_slots,
        )
        if revised is not None:
            strategy = "local_minimal"

    # Stage 2: Expand to 1-hop neighbors of must_handle
    if revised is None:
        expanded: Set[str] = set(must_handle)
        for node in list(must_handle):
            expanded.update(str(nbr) for nbr in G.neighbors(node))
        fixed_stage2 = {n: previous_coloring[n] for n in all_nodes if n not in expanded and n in previous_coloring}
        fixed_sub2 = G.subgraph(fixed_stage2.keys())
        stage2_fixed_ok, _ = validate_coloring(fixed_sub2, fixed_stage2)
        if stage2_fixed_ok:
            revised = _backtrack_assign(
                G=G,
                mutable_nodes=sorted(expanded),
                fixed_coloring=fixed_stage2,
                previous_coloring=previous_coloring,
                num_slots=num_available_slots,
            )
            if revised is not None:
                strategy = "neighbor_expansion"

    # Stage 3: Expand to full connected components touching must_handle
    if revised is None:
        comp_nodes: Set[str] = set()
        for comp in nx.connected_components(G):
            comp_str = {str(x) for x in comp}
            if comp_str & must_handle:
                comp_nodes.update(comp_str)
        fixed_stage3 = {n: previous_coloring[n] for n in all_nodes if n not in comp_nodes and n in previous_coloring}
        fixed_sub3 = G.subgraph(fixed_stage3.keys())
        stage3_fixed_ok, _ = validate_coloring(fixed_sub3, fixed_stage3)
        if stage3_fixed_ok:
            revised = _backtrack_assign(
                G=G,
                mutable_nodes=sorted(comp_nodes),
                fixed_coloring=fixed_stage3,
                previous_coloring=previous_coloring,
                num_slots=num_available_slots,
            )
            if revised is not None:
                strategy = "component_rebalance"

    if revised is None:
        return ReschedulingResult(
            success=False,
            activity_type=activity_type,
            strategy_used="infeasible",
            message=(
                f"Revisi jadwal tidak memungkinkan dengan {num_available_slots} slot waktu yang tersedia. "
                f"Graf konflik saat ini membutuhkan lebih banyak slot untuk menyelesaikan bentrok pada {', '.join(sorted(must_handle))}. "
                f"Tambahkan slot waktu baru terlebih dahulu."
            ),
            previous_coloring=dict(previous_coloring),
            revised_coloring=dict(previous_coloring),
            affected_courses=sorted(must_handle),
            is_valid=False,
        )

    valid, conflicts = validate_coloring(G, revised)
    if not valid:
        return ReschedulingResult(
            success=False,
            activity_type=activity_type,
            strategy_used="validation_failed",
            message=f"Revisi gagal validasi bentrok: {conflicts}",
            previous_coloring=dict(previous_coloring),
            revised_coloring=dict(previous_coloring),
            affected_courses=sorted(must_handle),
            is_valid=False,
        )

    strategy_desc = {
        "local_minimal": "Revisi Lokal Minimal (hanya mata kuliah terdampak yang disesuaikan, jadwal lain dipertahankan).",
        "neighbor_expansion": "Revisi Perluasan Tetangga 1-Hop (solusi lokal tidak cukup, penyesuaian diperluas ke tetangga langsung).",
        "component_rebalance": "Revisi Komponen Terhubung (penyesuaian dilakukan pada komponen graf konflik terkait).",
    }.get(strategy, strategy)

    return _build_result(
        success=True,
        activity_type=activity_type,
        strategy_used=strategy,
        message=f"Solusi revisi bebas bentrok ditemukan. Strategi: {strategy_desc}",
        G=G,
        previous_coloring=previous_coloring,
        revised_coloring=revised,
        affected_courses=sorted(must_handle),
        slots_df=slots_df,
    )


def _build_result(
    success: bool,
    activity_type: str,
    strategy_used: str,
    message: str,
    G: nx.Graph,
    previous_coloring: Dict[str, int],
    revised_coloring: Dict[str, int],
    affected_courses: List[str],
    slots_df: Optional[pd.DataFrame] = None,
) -> ReschedulingResult:
    slot_records = sort_time_slots(slots_df).to_dict(orient="records") if slots_df is not None and not slots_df.empty else []

    def fmt_slot(c_idx: Optional[int]) -> str:
        if c_idx is None:
            return "Belum Terjadwal"
        if 0 <= c_idx < len(slot_records):
            s = slot_records[c_idx]
            return f"Slot {c_idx + 1} ({s['day']} {s['start_time']}–{s['end_time']})"
        return f"Slot {c_idx + 1}"

    changed: List[str] = []
    preserved: List[str] = []
    comp_rows: List[Dict[str, Any]] = []
    schedule_rows: List[Dict[str, Any]] = []

    for cid in sorted(G.nodes()):
        prev_c = previous_coloring.get(cid)
        new_c = revised_coloring[cid]
        is_changed = prev_c != new_c
        if is_changed:
            changed.append(cid)
        else:
            preserved.append(cid)

        comp_rows.append(
            {
                "course_id": cid,
                "course_name": G.nodes[cid].get("course_name", cid),
                "jadwal_sebelum": fmt_slot(prev_c),
                "jadwal_sesudah": fmt_slot(new_c),
                "status_perubahan": "Berubah" if is_changed else "Dipertahankan",
            }
        )

        slot_id = slot_records[new_c]["slot_id"] if 0 <= new_c < len(slot_records) else f"SLOT_{new_c + 1}"
        schedule_rows.append(
            {
                "course_id": cid,
                "activity_type": activity_type,
                "color_index": new_c,
                "slot_id": slot_id,
            }
        )

    return ReschedulingResult(
        success=success,
        activity_type=activity_type,
        strategy_used=strategy_used,
        message=message,
        previous_coloring=dict(previous_coloring),
        revised_coloring=dict(revised_coloring),
        affected_courses=affected_courses,
        changed_courses=changed,
        preserved_courses=preserved,
        comparison_df=pd.DataFrame(comp_rows),
        schedule_rows=schedule_rows,
        is_valid=True,
    )


def run_rescheduling_from_db(
    db: DatabaseManager,
    activity_type: str,
    affected_courses: List[str],
    term: Optional[str] = None,
) -> ReschedulingResult:
    """Convenience wrapper that loads live DB data for the active term and computes a smart reschedule."""
    enrollments_df = filter_df_by_term(
        db.get_enrollments(activity_type=activity_type), term, semester_col="semester_offered"
    )
    courses_df = filter_df_by_term(db.get_courses(), term, semester_col="semester_offered")
    slots_df = sort_time_slots(db.get_time_slots(activity_type=activity_type))
    current_sched = filter_df_by_term(
        db.get_schedule(activity_type=activity_type), term, semester_col="semester_offered"
    )

    G = build_conflict_graph(enrollments_df, courses_df, activity_type=activity_type)
    prev_coloring: Dict[str, int] = {}
    if not current_sched.empty:
        for _, r in current_sched.iterrows():
            prev_coloring[str(r["course_id"])] = int(r["color_index"])

    return compute_smart_reschedule(
        G=G,
        previous_coloring=prev_coloring,
        affected_courses=affected_courses,
        num_available_slots=len(slots_df),
        activity_type=activity_type,
        slots_df=slots_df,
    )


def approve_and_apply_revision(
    db: DatabaseManager,
    result: ReschedulingResult,
    reason: str,
    complaint_id: str = "",
    publish_immediately: bool = True,
) -> int:
    """Persist an administrator-approved schedule revision and log revision history."""
    if not result.success or not result.is_valid:
        raise ValueError("Tidak dapat menerapkan revisi yang tidak valid.")

    db.save_schedule(
        activity_type=result.activity_type,
        schedule_rows=result.schedule_rows,
        is_published=publish_immediately,
    )

    rev_id = db.add_revision_history(
        activity_type=result.activity_type,
        affected_courses=result.changed_courses or result.affected_courses,
        reason=reason,
        previous_schedule=result.previous_coloring,
        revised_schedule=result.revised_coloring,
        approval_status="Approved",
        complaint_id=complaint_id,
    )

    if complaint_id:
        db.update_complaint(
            complaint_id=complaint_id,
            status="Resolved",
            admin_notes=f"Jadwal telah direvisi (Revisi #{rev_id}). Mata kuliah berubah: {', '.join(result.changed_courses) or 'Tidak ada'}.",
        )

    return rev_id
