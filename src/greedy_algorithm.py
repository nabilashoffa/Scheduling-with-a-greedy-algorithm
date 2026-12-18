"""Manual Welsh–Powell Greedy Graph Coloring implementation.

This module implements the Welsh–Powell algorithm step-by-step in pure Python
using NetworkX strictly for graph representation and adjacency queries.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Tuple

import networkx as nx


@dataclass
class ColoringStep:
    step_number: int
    vertex: str
    course_name: str
    degree: int
    neighbors: List[str]
    neighbor_colors: Dict[str, int]
    used_neighbor_colors: List[int]
    selected_color: int
    explanation: str
    coloring_snapshot: Dict[str, int]


@dataclass
class WelshPowellResult:
    coloring: Dict[str, int]
    sorted_vertices: List[Tuple[str, int]]
    steps: List[ColoringStep]
    num_colors: int
    is_valid: bool
    conflicts: List[Tuple[str, str]] = field(default_factory=list)


def validate_coloring(G: nx.Graph, coloring: Dict[str, int]) -> Tuple[bool, List[Tuple[str, str]]]:
    """Verify that every vertex is colored and no adjacent vertices share a color."""
    conflicts: List[Tuple[str, str]] = []
    for node in G.nodes():
        if node not in coloring or coloring[node] is None:
            return False, [(str(node), "UNCOLORED")]

    for u, v in G.edges():
        if coloring.get(u) == coloring.get(v):
            conflicts.append((str(u), str(v)))

    return len(conflicts) == 0, conflicts


def welsh_powell_coloring(G: nx.Graph) -> WelshPowellResult:
    """Execute the Welsh–Powell Greedy Graph Coloring algorithm manually.

    Algorithm steps:
    1. Calculate the degree of every vertex in the conflict graph.
    2. Sort vertices in descending order of degree, resolving ties deterministically
       by ascending course_id.
    3. Iterate through the sorted vertices and assign each vertex the smallest
       non-negative color index (0, 1, 2, ...) not used by any of its adjacent vertices.
    4. Record every step for interactive simulation and verify conflict-free validity.

    Note:
        Greedy coloring (including Welsh–Powell) guarantees a valid conflict-free
        assignment, though it does not always guarantee the theoretical global
        chromatic number on all arbitrary graphs.
    """
    if G.number_of_nodes() == 0:
        return WelshPowellResult(
            coloring={},
            sorted_vertices=[],
            steps=[],
            num_colors=0,
            is_valid=True,
            conflicts=[],
        )

    # Step 1 & 2: Compute vertex degrees and sort descending by degree, ties by course_id
    vertex_degrees: List[Tuple[str, int]] = [(str(v), int(G.degree(v))) for v in G.nodes()]
    sorted_vertices = sorted(vertex_degrees, key=lambda item: (-item[1], item[0]))

    coloring: Dict[str, int] = {}
    steps: List[ColoringStep] = []

    # Step 3: Assign smallest available color not used by adjacent vertices
    for step_idx, (vertex, degree) in enumerate(sorted_vertices, start=1):
        neighbors = sorted([str(n) for n in G.neighbors(vertex)])
        neighbor_colors: Dict[str, int] = {
            n: coloring[n] for n in neighbors if n in coloring
        }
        used_colors = sorted(set(neighbor_colors.values()))

        # Find smallest non-negative integer not in used_colors
        selected_color = 0
        while selected_color in used_colors:
            selected_color += 1

        coloring[vertex] = selected_color
        course_name = str(G.nodes[vertex].get("course_name", vertex))

        if not neighbors:
            explanation = (
                f"Simpul {vertex} ({course_name}) bersifat terisolasi (derajat 0, tanpa konflik). "
                f"Dipilih warna terkecil yang tersedia, yaitu Slot {selected_color + 1}."
            )
        elif not used_colors:
            explanation = (
                f"Simpul {vertex} ({course_name}) memiliki derajat {degree} dengan tetangga "
                f"{', '.join(neighbors)}, namun belum ada tetangga yang diwarnai. "
                f"Dipilih warna terkecil, yaitu Slot {selected_color + 1}."
            )
        else:
            used_str = ", ".join([f"Slot {c + 1}" for c in used_colors])
            explanation = (
                f"Tetangga simpul {vertex} ({course_name}) yang sudah diwarnai menggunakan {used_str}. "
                f"Warna terkecil yang tidak bentrok dengan tetangga adalah Slot {selected_color + 1}."
            )

        steps.append(
            ColoringStep(
                step_number=step_idx,
                vertex=vertex,
                course_name=course_name,
                degree=degree,
                neighbors=neighbors,
                neighbor_colors=neighbor_colors,
                used_neighbor_colors=used_colors,
                selected_color=selected_color,
                explanation=explanation,
                coloring_snapshot=dict(coloring),
            )
        )

    num_colors = max(coloring.values(), default=-1) + 1
    is_valid, conflicts = validate_coloring(G, coloring)

    return WelshPowellResult(
        coloring=coloring,
        sorted_vertices=sorted_vertices,
        steps=steps,
        num_colors=num_colors,
        is_valid=is_valid,
        conflicts=conflicts,
    )
