"""Tests for NetworkX conflict graph construction."""

from __future__ import annotations

import pandas as pd

from src.graph_builder import build_conflict_graph, get_graph_summary


def _sample_courses():
    return pd.DataFrame(
        [
            {"course_id": "MK001", "course_name": "Algoritma", "semester_offered": 2, "sks": 3, "program_studi": "IF"},
            {"course_id": "MK002", "course_name": "Diskrit", "semester_offered": 2, "sks": 3, "program_studi": "IF"},
            {"course_id": "MK003", "course_name": "Struktur Data", "semester_offered": 4, "sks": 3, "program_studi": "IF"},
            {"course_id": "MK004", "course_name": "Kapita Selekta", "semester_offered": 8, "sks": 2, "program_studi": "IF"},
        ]
    )


def test_student_with_no_enrollment_and_course_with_no_students():
    courses = _sample_courses()
    enrollments = pd.DataFrame(
        [{"student_id": "MHS001", "course_id": "MK001", "activity_type": "course", "enrollment_status": "regular"}]
    )
    # Default excludes courses with 0 students
    G_active = build_conflict_graph(enrollments, courses, activity_type="course", include_empty_courses=False)
    assert set(G_active.nodes()) == {"MK001"}
    assert G_active.number_of_edges() == 0

    # include_empty_courses=True includes courses with no students as isolated vertices
    G_all = build_conflict_graph(enrollments, courses, activity_type="course", include_empty_courses=True)
    assert set(G_all.nodes()) == {"MK001", "MK002", "MK003", "MK004"}
    assert G_all.nodes["MK004"]["enrolled_students"] == 0
    assert G_all.degree("MK004") == 0


def test_graph_with_no_edges():
    courses = _sample_courses()
    enrollments = pd.DataFrame(
        [
            {"student_id": "MHS001", "course_id": "MK001", "activity_type": "course", "enrollment_status": "regular"},
            {"student_id": "MHS002", "course_id": "MK002", "activity_type": "course", "enrollment_status": "regular"},
            {"student_id": "MHS003", "course_id": "MK003", "activity_type": "course", "enrollment_status": "regular"},
        ]
    )
    G = build_conflict_graph(enrollments, courses, activity_type="course")
    assert G.number_of_nodes() == 3
    assert G.number_of_edges() == 0
    summary = get_graph_summary(G)
    assert summary["num_isolated"] == 3


def test_cross_semester_and_retake_create_conflicts():
    courses = _sample_courses()
    # Student MHS005 (sem 4) retakes MK002 (sem 2) and takes MK003 (sem 4) and cross-semester MK004 (sem 8)
    enrollments = pd.DataFrame(
        [
            {"student_id": "MHS005", "course_id": "MK002", "activity_type": "course", "enrollment_status": "retake"},
            {"student_id": "MHS005", "course_id": "MK003", "activity_type": "course", "enrollment_status": "regular"},
            {"student_id": "MHS005", "course_id": "MK004", "activity_type": "course", "enrollment_status": "regular"},
        ]
    )
    G = build_conflict_graph(enrollments, courses, activity_type="course")
    assert G.has_edge("MK002", "MK003")
    assert G.has_edge("MK002", "MK004")
    assert G.has_edge("MK003", "MK004")
    assert G["MK002"]["MK003"]["shared_students"] == ["MHS005"]


def test_course_and_exam_graphs_are_separate():
    courses = _sample_courses()
    enrollments = pd.DataFrame(
        [
            {"student_id": "MHS001", "course_id": "MK001", "activity_type": "course", "enrollment_status": "regular"},
            {"student_id": "MHS001", "course_id": "MK002", "activity_type": "exam", "enrollment_status": "regular"},
        ]
    )
    G_course = build_conflict_graph(enrollments, courses, activity_type="course")
    G_exam = build_conflict_graph(enrollments, courses, activity_type="exam")
    assert set(G_course.nodes()) == {"MK001"}
    assert G_course.number_of_edges() == 0
    assert set(G_exam.nodes()) == {"MK002"}
    assert G_exam.number_of_edges() == 0
