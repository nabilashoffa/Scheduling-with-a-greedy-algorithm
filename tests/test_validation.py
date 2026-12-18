"""Tests for CSV & DataFrame validation rules."""

from __future__ import annotations

import pandas as pd

from src.validation import (
    validate_courses_df,
    validate_enrollments_df,
    validate_students_df,
    validate_time_slots_df,
)


def test_empty_csv_rejected():
    empty_df = pd.DataFrame()
    assert not validate_students_df(empty_df).is_valid
    assert not validate_courses_df(empty_df).is_valid
    assert not validate_enrollments_df(empty_df).is_valid
    assert not validate_time_slots_df(empty_df).is_valid


def test_missing_required_columns_rejected():
    bad_students = pd.DataFrame({"student_id": ["MHS001"], "student_name": ["Andi"]})
    res = validate_students_df(bad_students)
    assert not res.is_valid
    assert any("Kolom wajib tidak ditemukan" in e for e in res.errors)

    bad_courses = pd.DataFrame({"course_id": ["MK001"]})
    res_c = validate_courses_df(bad_courses)
    assert not res_c.is_valid


def test_missing_student_id_and_course_id_in_enrollments():
    df = pd.DataFrame(
        [
            {"student_id": "", "course_id": "MK001", "activity_type": "course", "enrollment_status": "regular"},
            {"student_id": "MHS001", "course_id": "", "activity_type": "course", "enrollment_status": "regular"},
        ]
    )
    res = validate_enrollments_df(df, valid_student_ids=["MHS001"], valid_course_ids=["MK001"])
    assert not res.is_valid
    assert any("student_id" in e for e in res.errors)
    assert any("course_id" in e for e in res.errors)


def test_missing_foreign_references_in_enrollments():
    df = pd.DataFrame(
        [
            {"student_id": "MHS999", "course_id": "MK001", "activity_type": "course", "enrollment_status": "regular"},
            {"student_id": "MHS001", "course_id": "MK999", "activity_type": "course", "enrollment_status": "regular"},
        ]
    )
    res = validate_enrollments_df(df, valid_student_ids=["MHS001"], valid_course_ids=["MK001"])
    assert not res.is_valid
    assert any("MHS999" in e for e in res.errors)
    assert any("MK999" in e for e in res.errors)


def test_duplicate_enrollment_rejected():
    df = pd.DataFrame(
        [
            {"student_id": "MHS001", "course_id": "MK001", "activity_type": "course", "enrollment_status": "regular"},
            {"student_id": "MHS001", "course_id": "MK001", "activity_type": "course", "enrollment_status": "retake"},
        ]
    )
    res = validate_enrollments_df(df, valid_student_ids=["MHS001"], valid_course_ids=["MK001"])
    assert not res.is_valid
    assert any("Duplikat enrollment" in e for e in res.errors)


def test_invalid_categories_and_time_slots():
    bad_enr = pd.DataFrame(
        [{"student_id": "MHS001", "course_id": "MK001", "activity_type": "lab", "enrollment_status": "audit"}]
    )
    res_e = validate_enrollments_df(bad_enr, valid_student_ids=["MHS001"], valid_course_ids=["MK001"])
    assert not res_e.is_valid
    assert len(res_e.errors) >= 2

    bad_slots = pd.DataFrame(
        [{"slot_id": "SL1", "day": "Senin", "start_time": "12:00", "end_time": "10:00", "activity_type": "course"}]
    )
    res_s = validate_time_slots_df(bad_slots)
    assert not res_s.is_valid
