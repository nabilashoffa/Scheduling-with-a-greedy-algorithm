"""Tests for Smart Rescheduling, Complaint Verification, RBAC, Publication, and Revision History."""

from __future__ import annotations

import networkx as nx
import pytest

from database.database import DatabaseManager
from src.authentication import (
    ROLE_ADMIN,
    ROLE_STUDENT,
    authenticate_user,
    can_access_admin_feature,
    enforce_student_access,
)
from src.complaint_manager import verify_complaint
from src.rescheduling import (
    approve_and_apply_revision,
    compute_smart_reschedule,
    run_rescheduling_from_db,
)
from src.schedule_generator import generate_schedule
from src.validation import check_mandatory_sem4_rule, check_term_parity_rule


@pytest.fixture()
def temp_db(tmp_path):
    db = DatabaseManager(db_path=tmp_path / "test_scheduler.db")
    db.seed_sample_data(force=True)
    res = generate_schedule(db, activity_type="course")
    assert res.success
    db.save_schedule("course", res.schedule_rows, is_published=True)
    return db


def test_student_cannot_access_another_student_record(temp_db):
    ok, user, _ = authenticate_user(temp_db, ROLE_STUDENT, "MHS001", "MHS001")
    assert ok and user is not None
    assert not can_access_admin_feature(user)

    # Own record allowed
    assert enforce_student_access(user, "MHS001") == "MHS001"

    # Another student's record strictly blocked
    with pytest.raises(PermissionError):
        enforce_student_access(user, "MHS002")


def test_admin_authentication_and_access(temp_db):
    ok, admin_user, _ = authenticate_user(temp_db, ROLE_ADMIN, "admin", "admin123")
    assert ok and admin_user is not None
    assert can_access_admin_feature(admin_user)
    assert enforce_student_access(admin_user, "MHS005") == "MHS005"


def test_valid_and_invalid_complaints(temp_db):
    # Invalid complaint: MHS001 claims conflict on SM234101, but schedule is conflict-free
    inv_comp = {
        "student_id": "MHS001",
        "course_id": "SM234101",
        "complaint_type": "Jadwal Bentrok",
    }
    vres_inv = verify_complaint(temp_db, inv_comp, activity_type="course")
    assert not vres_inv.is_valid_issue
    assert vres_inv.finding_code == "NO_CONFLICT_FOUND"

    # Valid complaint: MHS007 reports missing enrollment SD234502
    val_comp = {
        "student_id": "MHS007",
        "course_id": "SD234502",
        "complaint_type": "KRS Tidak Terdaftar",
    }
    vres_val = verify_complaint(temp_db, val_comp, activity_type="course")
    assert vres_val.is_valid_issue
    assert vres_val.finding_code == "MISSING_ENROLLMENT_CONFIRMED"


def test_mandatory_sem4_rule_sada_its():
    # Biologi, Kalkulus 1, Fisika Mekanika, Kalkulus 2 allowed up to Semester 4
    for cid in ("SB234101", "SM234101", "SF234103", "SM234201"):
        ok_sem4, _ = check_mandatory_sem4_rule(cid, 4)
        assert ok_sem4
        ok_sem5, msg = check_mandatory_sem4_rule(cid, 5)
        assert not ok_sem5
        assert "Semester 4" in msg
    # Non-TPB course allowed in Semester 5+
    ok_other, _ = check_mandatory_sem4_rule("SD234305", 5)
    assert ok_other


def test_term_ganjil_genap_separation(temp_db):
    res_ganjil = generate_schedule(temp_db, activity_type="course", term="ganjil")
    assert res_ganjil.success
    assert set(res_ganjil.schedule_df["semester_offered"].unique()).issubset({1, 3, 5, 7})

    res_genap = generate_schedule(temp_db, activity_type="course", term="genap")
    assert res_genap.success
    assert set(res_genap.schedule_df["semester_offered"].unique()).issubset({2, 4, 6})

    ok1, _ = check_term_parity_rule(3, "ganjil")
    assert ok1
    ok2, _ = check_term_parity_rule(4, "ganjil")
    assert not ok2
    ok3, _ = check_term_parity_rule(4, "genap")
    assert ok3
    ok4, _ = check_term_parity_rule(5, "genap")
    assert not ok4


def test_smart_rescheduling_preserves_unaffected_courses():
    G = nx.Graph()
    G.add_edges_from([("A", "B"), ("B", "C"), ("D", "E")])
    # Suppose previously A=0, B=1, C=0, D=0, E=1; now a new conflict (A, C) is added!
    G.add_edge("A", "C")
    prev = {"A": 0, "B": 1, "C": 0, "D": 0, "E": 1}

    res = compute_smart_reschedule(G, prev, affected_courses=["C"], num_available_slots=3)
    assert res.success
    assert res.is_valid
    assert res.strategy_used == "local_minimal"
    # Only C should change (to color 2); A, B, D, E are all preserved!
    assert res.changed_courses == ["C"]
    assert res.revised_coloring["A"] == 0
    assert res.revised_coloring["B"] == 1
    assert res.revised_coloring["D"] == 0
    assert res.revised_coloring["E"] == 1
    assert res.revised_coloring["C"] == 2


def test_impossible_schedule_revision_detected():
    # K4 clique requires 4 colors, but only 3 slots are available
    G = nx.complete_graph(["MK1", "MK2", "MK3", "MK4"])
    prev = {"MK1": 0, "MK2": 1, "MK3": 2, "MK4": 0}
    res = compute_smart_reschedule(G, prev, affected_courses=["MK4"], num_available_slots=3)
    assert not res.success
    assert not res.is_valid
    assert res.strategy_used == "infeasible"


def test_schedule_publication_and_revision_history(temp_db):
    # Add a new enrollment for MHS007 -> SD234502
    temp_db.upsert_enrollment("MHS007", "SD234502", "course", "regular")

    # Run smart rescheduling from DB
    res = run_rescheduling_from_db(temp_db, activity_type="course", affected_courses=["SD234502"])
    assert res.success
    assert res.is_valid

    # Approve and apply revision linked to CMP001
    rev_id = approve_and_apply_revision(
        db=temp_db,
        result=res,
        reason="Penambahan KRS terverifikasi MHS007 -> SD234502",
        complaint_id="CMP001",
        publish_immediately=True,
    )
    assert rev_id >= 1

    # Check revision history persisted
    hist = temp_db.get_revision_history()
    assert len(hist) == 1
    assert hist.iloc[0]["complaint_id"] == "CMP001"
    assert hist.iloc[0]["approval_status"] == "Approved"

    # Check schedule is published and complaint marked Resolved
    assert temp_db.get_metadata("course_schedule_status") == "Published"
    c_df = temp_db.get_complaints()
    cmp1 = c_df[c_df["complaint_id"] == "CMP001"].iloc[0]
    assert cmp1["status"] == "Resolved"
