"""Tests for manual Welsh–Powell Greedy Graph Coloring algorithm."""

from __future__ import annotations

import networkx as nx

from src.greedy_algorithm import validate_coloring, welsh_powell_coloring


def test_welsh_powell_no_edges_uses_single_color():
    G = nx.Graph()
    G.add_nodes_from(["MK001", "MK002", "MK003"])
    res = welsh_powell_coloring(G)
    assert res.is_valid
    assert res.num_colors == 1
    assert all(c == 0 for c in res.coloring.values())
    # Deterministic tie-breaking by course_id
    assert [v for v, _ in res.sorted_vertices] == ["MK001", "MK002", "MK003"]


def test_welsh_powell_multiple_conflicts_and_isolated_vertex():
    G = nx.Graph()
    # K4 clique + 1 isolated vertex
    G.add_edges_from(
        [
            ("MK001", "MK002"),
            ("MK001", "MK003"),
            ("MK001", "MK004"),
            ("MK002", "MK003"),
            ("MK002", "MK004"),
            ("MK003", "MK004"),
        ]
    )
    G.add_node("MK012")  # isolated

    res = welsh_powell_coloring(G)
    assert res.is_valid
    assert res.conflicts == []
    assert res.num_colors == 4
    # Every adjacent pair has distinct colors
    for u, v in G.edges():
        assert res.coloring[u] != res.coloring[v]
    # Isolated vertex gets smallest color 0
    assert res.coloring["MK012"] == 0
    # Steps recorded for every vertex
    assert len(res.steps) == 5


def test_welsh_powell_deterministic_tie_breaking_and_validation():
    G = nx.Graph()
    G.add_edges_from([("MK002", "MK003"), ("MK001", "MK004")])
    res = welsh_powell_coloring(G)
    assert res.is_valid
    # All have degree 1 -> sorted alphabetically by course_id
    assert [v for v, _ in res.sorted_vertices] == ["MK001", "MK002", "MK003", "MK004"]

    # Deliberately corrupt coloring to ensure validator catches conflicts
    bad = dict(res.coloring)
    bad["MK003"] = bad["MK002"]
    ok, conflicts = validate_coloring(G, bad)
    assert not ok
    assert ("MK002", "MK003") in conflicts or ("MK003", "MK002") in conflicts
