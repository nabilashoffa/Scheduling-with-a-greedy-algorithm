"""Conflict graph construction and Plotly visualization using NetworkX."""

from __future__ import annotations

import math
from itertools import combinations
from typing import Any, Dict, List, Optional

import networkx as nx
import pandas as pd
import plotly.graph_objects as go

COLOR_PALETTE = [
    "#3B82F6",  # Electric Blue
    "#10B981",  # Emerald
    "#F59E0B",  # Amber Gold
    "#EC4899",  # Rose Pink
    "#8B5CF6",  # Violet
    "#06B6D4",  # Cyan
    "#F97316",  # Coral Orange
    "#6366F1",  # Indigo
    "#14B8A6",  # Teal
    "#84CC16",  # Lime
    "#EF4444",  # Crimson
    "#A855F7",  # Purple
]


def _hex_to_rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    if len(h) != 6:
        return f"rgba(148, 163, 184, {alpha})"
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r}, {g}, {b}, {alpha})"


def _quadratic_bezier(p0: tuple, p1: tuple, curvature: float = 0.14, steps: int = 16) -> tuple[List[float], List[float], float, float]:
    """Compute smooth quadratic Bezier arc points between p0 and p1 plus its visual midpoint."""
    x0, y0 = p0
    x1, y1 = p1
    dx, dy = x1 - x0, y1 - y0
    mx, my = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    # Perpendicular control point
    cx = mx - dy * curvature
    cy = my + dx * curvature

    xs: List[float] = []
    ys: List[float] = []
    for i in range(steps + 1):
        t = i / steps
        inv = 1.0 - t
        bx = inv * inv * x0 + 2 * inv * t * cx + t * t * x1
        by = inv * inv * y0 + 2 * inv * t * cy + t * t * y1
        xs.append(bx)
        ys.append(by)

    # Visual midpoint at t = 0.5
    mid_x = 0.25 * x0 + 0.5 * cx + 0.25 * x1
    mid_y = 0.25 * y0 + 0.5 * cy + 0.25 * y1
    return xs, ys, mid_x, mid_y


def get_color_hex(color_index: Optional[int]) -> str:
    if color_index is None or color_index < 0:
        return "#94A3B8"  # Slate 400 (uncolored)
    return COLOR_PALETTE[color_index % len(COLOR_PALETTE)]


def build_conflict_graph(
    enrollments_df: pd.DataFrame,
    courses_df: Optional[pd.DataFrame] = None,
    activity_type: str = "course",
    include_empty_courses: bool = False,
) -> nx.Graph:
    """Construct a conflict graph for a specific activity_type ('course' or 'exam').

    - Vertex = course_id
    - Edge = two courses share at least one enrolled student in the same activity_type
    - Activities of different types ('course' vs 'exam') never conflict with each other.
    """
    G = nx.Graph(activity_type=activity_type)

    course_meta: Dict[str, Dict[str, Any]] = {}
    if courses_df is not None and not courses_df.empty:
        for _, r in courses_df.iterrows():
            cid = str(r["course_id"]).strip()
            course_meta[cid] = {
                "course_name": str(r.get("course_name", cid)),
                "semester_offered": int(r["semester_offered"]) if pd.notna(r.get("semester_offered")) else 0,
                "sks": int(r["sks"]) if pd.notna(r.get("sks")) else 0,
                "program_studi": str(r.get("program_studi", "")),
            }

    if enrollments_df is None or enrollments_df.empty:
        if include_empty_courses:
            for cid, meta in sorted(course_meta.items()):
                G.add_node(cid, enrolled_students=0, students=[], **meta)
        return G

    filtered = enrollments_df[
        enrollments_df["activity_type"].astype(str).str.lower() == activity_type.lower()
    ].copy()

    # Map course -> set of students, and student -> set of courses
    course_to_students: Dict[str, set] = {}
    student_to_courses: Dict[str, set] = {}

    for _, row in filtered.iterrows():
        sid = str(row["student_id"]).strip()
        cid = str(row["course_id"]).strip()
        if not sid or not cid:
            continue
        course_to_students.setdefault(cid, set()).add(sid)
        student_to_courses.setdefault(sid, set()).add(cid)

    # Determine vertices
    vertex_ids = set(course_to_students.keys())
    if include_empty_courses:
        vertex_ids.update(course_meta.keys())

    for cid in sorted(vertex_ids):
        students = sorted(course_to_students.get(cid, set()))
        meta = course_meta.get(
            cid,
            {
                "course_name": cid,
                "semester_offered": 0,
                "sks": 0,
                "program_studi": "",
            },
        )
        G.add_node(cid, enrolled_students=len(students), students=students, **meta)

    # Add conflict edges for every pair of courses sharing >= 1 student
    pair_students: Dict[tuple, set] = {}
    for sid, cset in student_to_courses.items():
        if len(cset) < 2:
            continue
        for c1, c2 in combinations(sorted(cset), 2):
            pair_students.setdefault((c1, c2), set()).add(sid)

    for (c1, c2), shared in sorted(pair_students.items()):
        shared_sorted = sorted(shared)
        G.add_edge(c1, c2, weight=len(shared_sorted), shared_students=shared_sorted)

    return G


def get_graph_summary(G: nx.Graph) -> Dict[str, Any]:
    num_v = G.number_of_nodes()
    num_e = G.number_of_edges()
    isolated = sorted([n for n in G.nodes() if G.degree(n) == 0])
    max_deg = max((G.degree(n) for n in G.nodes()), default=0)
    avg_deg = round((2 * num_e / num_v), 2) if num_v > 0 else 0.0
    density = round(nx.density(G), 4) if num_v > 1 else 0.0
    return {
        "num_vertices": num_v,
        "num_edges": num_e,
        "isolated_vertices": isolated,
        "num_isolated": len(isolated),
        "max_degree": max_deg,
        "avg_degree": avg_deg,
        "density": density,
    }


def get_vertex_degrees_df(G: nx.Graph, coloring: Optional[Dict[str, int]] = None) -> pd.DataFrame:
    rows = []
    for node in sorted(G.nodes(), key=lambda n: (-G.degree(n), str(n))):
        data = G.nodes[node]
        neighbors = sorted(G.neighbors(node))
        row = {
            "course_id": node,
            "course_name": data.get("course_name", node),
            "enrolled_students": data.get("enrolled_students", 0),
            "degree": G.degree(node),
            "neighbors": ", ".join(neighbors) if neighbors else "-",
        }
        if coloring is not None:
            c = coloring.get(node)
            row["color_slot"] = f"Slot {c + 1}" if c is not None else "Belum Diwarnai"
        rows.append(row)
    return pd.DataFrame(rows)


def get_conflict_edges_df(G: nx.Graph) -> pd.DataFrame:
    rows = []
    for u, v, data in sorted(G.edges(data=True), key=lambda x: (-x[2].get("weight", 1), x[0], x[1])):
        shared = data.get("shared_students", [])
        rows.append(
            {
                "course_a": u,
                "course_a_name": G.nodes[u].get("course_name", u),
                "course_b": v,
                "course_b_name": G.nodes[v].get("course_name", v),
                "shared_student_count": len(shared),
                "shared_students": ", ".join(shared),
            }
        )
    return pd.DataFrame(rows)


def _order_nodes_for_ring(G: nx.Graph, nodes: List[str]) -> List[str]:
    """Order nodes using BFS from highest-degree node to reduce edge crossings on a ring."""
    remaining = set(nodes)
    ordered: List[str] = []
    while remaining:
        start = sorted(remaining, key=lambda n: (-G.degree(n), str(n)))[0]
        queue = [start]
        remaining.remove(start)
        while queue:
            curr = queue.pop(0)
            ordered.append(curr)
            nbrs = sorted([n for n in G.neighbors(curr) if n in remaining], key=lambda n: (-G.degree(n), str(n)))
            for nb in nbrs:
                remaining.remove(nb)
                queue.append(nb)
    return ordered


def compute_graph_layout(
    G: nx.Graph,
    layout_mode: str = "circular",
    coloring: Optional[Dict[str, int]] = None,
) -> Dict[str, tuple]:
    """Deterministic, auto-tidy 2D node layout for Plotly.

    Modes:
    - 'circular' (default): Symmetric chord-style ring with BFS ordering to minimize crossings.
    - 'slot_columns': Groups courses into clean vertical columns by assigned color/slot.
    - 'kamada_kawai': Structured force-directed layout with isolated nodes placed neatly.
    """
    if G.number_of_nodes() == 0:
        return {}
    if G.number_of_nodes() == 1:
        node = next(iter(G.nodes()))
        return {node: (0.0, 0.0)}

    # Mode 1: Grouped vertical columns per assigned slot/color
    if layout_mode == "slot_columns" and coloring:
        groups: Dict[int, List[str]] = {}
        for n in sorted(G.nodes()):
            c = coloring.get(n, -1)
            groups.setdefault(c, []).append(str(n))

        sorted_cols = sorted(groups.keys())
        n_cols = len(sorted_cols)
        pos: Dict[str, tuple] = {}
        col_spacing = 1.15
        for col_idx, c_key in enumerate(sorted_cols):
            col_nodes = sorted(groups[c_key], key=lambda n: (-G.degree(n), n))
            x = (col_idx - (n_cols - 1) / 2.0) * col_spacing
            m = len(col_nodes)
            for row_idx, node in enumerate(col_nodes):
                y = 0.0 if m == 1 else (0.95 - (1.9 * row_idx / (m - 1)))
                pos[node] = (x, y)
        return pos

    # Mode 2: Concentric Shell layout (high-degree hub courses in inner ring, others outer ring)
    if layout_mode == "kamada_kawai" and G.number_of_edges() > 0:
        sorted_by_deg = sorted(G.nodes(), key=lambda n: (-G.degree(n), str(n)))
        split_idx = max(1, min(4, len(sorted_by_deg) // 3))
        inner = sorted_by_deg[:split_idx]
        outer = sorted_by_deg[split_idx:]
        shells = [inner, outer] if outer else [inner]
        raw_pos = nx.shell_layout(G, nlist=shells, scale=1.45)
        return {str(n): (float(x) * 1.15, float(y)) for n, (x, y) in raw_pos.items()}

    # Default Mode: Auto-tidy Symmetric Chord Ring (zero overlaps, crystal-clear readability)
    ordered = _order_nodes_for_ring(G, [str(n) for n in G.nodes()])
    n_total = len(ordered)
    rx, ry = 1.55, 1.22
    pos = {}
    for idx, node in enumerate(ordered):
        angle = (math.pi / 2.0) - (2.0 * math.pi * idx / n_total)
        pos[node] = (rx * math.cos(angle), ry * math.sin(angle))
    return pos


def _quadratic_bezier_toward_center(
    p0: tuple, p1: tuple, pull: float = 0.35, steps: int = 18
) -> tuple[List[float], List[float], float, float]:
    """Draw a smooth chord-style curve pulling gently toward (0, 0) for ring layouts."""
    x0, y0 = p0
    x1, y1 = p1
    mx, my = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    cx = mx * (1.0 - pull)
    cy = my * (1.0 - pull)

    xs: List[float] = []
    ys: List[float] = []
    for i in range(steps + 1):
        t = i / steps
        inv = 1.0 - t
        xs.append(inv * inv * x0 + 2 * inv * t * cx + t * t * x1)
        ys.append(inv * inv * y0 + 2 * inv * t * cy + t * t * y1)

    mid_x = 0.25 * x0 + 0.5 * cx + 0.25 * x1
    mid_y = 0.25 * y0 + 0.5 * cy + 0.25 * y1
    return xs, ys, mid_x, mid_y


def build_graph_figure(
    G: nx.Graph,
    coloring: Optional[Dict[str, int]] = None,
    slot_labels: Optional[Dict[int, str]] = None,
    highlight_vertex: Optional[str] = None,
    title: str = "Visualisasi Graf Konflik Akademik",
    pos: Optional[Dict[str, tuple]] = None,
    dark_mode: Optional[bool] = None,
    layout_mode: str = "circular",
) -> go.Figure:
    """Create a tidy, dimensional 3D-glow Plotly visualization of the conflict graph."""
    if dark_mode is None:
        try:
            import streamlit as st

            dark_mode = bool(st.session_state.get("dark_mode", False))
        except Exception:
            dark_mode = False

    text_color = "#F1F5F9" if dark_mode else "#0B1437"
    sub_text_color = "#CBD5E1" if dark_mode else "#475569"
    edge_soft = "rgba(148, 163, 184, 0.30)" if dark_mode else "rgba(100, 116, 139, 0.28)"
    edge_strong = "rgba(96, 165, 250, 0.65)" if dark_mode else "rgba(37, 99, 235, 0.52)"
    shadow_color = "rgba(2, 6, 23, 0.55)" if dark_mode else "rgba(30, 58, 138, 0.16)"
    highlight_ring = "#FFFFFF" if dark_mode else "#0F172A"
    normal_ring = "rgba(255, 255, 255, 0.88)" if not dark_mode else "rgba(241, 245, 249, 0.78)"

    fig = go.Figure()

    if G.number_of_nodes() == 0:
        fig.add_annotation(
            text="Belum ada simpul mata kuliah untuk divisualisasikan.",
            xref="paper",
            yref="paper",
            x=0.5,
            y=0.5,
            showarrow=False,
            font=dict(size=14, color="#94A3B8"),
        )
        fig.update_layout(
            title=dict(text=title, font=dict(size=15, color=text_color)),
            xaxis=dict(visible=False),
            yaxis=dict(visible=False),
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            height=480,
        )
        return fig

    layout_pos = pos if pos is not None else compute_graph_layout(G, layout_mode=layout_mode, coloring=coloring)
    is_ring = layout_mode == "circular"

    # 1. Curved Bezier Edges (inward chord arcs for ring; clean subtle curves otherwise)
    soft_x: List[Optional[float]] = []
    soft_y: List[Optional[float]] = []
    strong_x: List[Optional[float]] = []
    strong_y: List[Optional[float]] = []
    mid_x: List[float] = []
    mid_y: List[float] = []
    mid_hover: List[str] = []
    mid_sizes: List[int] = []

    for idx_e, (u, v, data) in enumerate(G.edges(data=True)):
        if is_ring:
            bx, by, mx, my = _quadratic_bezier_toward_center(layout_pos[u], layout_pos[v], pull=0.38)
        else:
            curvature = 0.12 if idx_e % 2 == 0 else -0.12
            bx, by, mx, my = _quadratic_bezier(layout_pos[u], layout_pos[v], curvature=curvature)
        shared = data.get("shared_students", [])
        w = len(shared)
        if w >= 2:
            strong_x.extend(bx + [None])
            strong_y.extend(by + [None])
        else:
            soft_x.extend(bx + [None])
            soft_y.extend(by + [None])

        mid_x.append(mx)
        mid_y.append(my)
        mid_sizes.append(11 if w >= 2 else 7)
        mid_hover.append(
            f"<b>Konflik: {u} ↔ {v}</b><br>"
            f"Mahasiswa Bersama: <b>{w}</b><br>"
            f"NIM: {', '.join(shared[:8])}{'...' if len(shared) > 8 else ''}"
        )

    if soft_x:
        fig.add_trace(
            go.Scatter(
                x=soft_x,
                y=soft_y,
                line=dict(width=1.7, color=edge_soft),
                hoverinfo="none",
                mode="lines",
                showlegend=False,
            )
        )
    if strong_x:
        fig.add_trace(
            go.Scatter(
                x=strong_x,
                y=strong_y,
                line=dict(width=2.8, color=edge_strong),
                hoverinfo="none",
                mode="lines",
                showlegend=False,
            )
        )

    if mid_x:
        fig.add_trace(
            go.Scatter(
                x=mid_x,
                y=mid_y,
                mode="markers",
                marker=dict(
                    size=mid_sizes,
                    color="rgba(59, 130, 246, 0.18)",
                    line=dict(width=1, color="rgba(59, 130, 246, 0.42)"),
                ),
                hoverinfo="text",
                text=mid_hover,
                showlegend=False,
            )
        )

    # 2. Multi-layered 3D Glowing Nodes with Radially Outside Labels (zero overlap!)
    node_x: List[float] = []
    node_y: List[float] = []
    shadow_x: List[float] = []
    shadow_y: List[float] = []
    spec_x: List[float] = []
    spec_y: List[float] = []
    sub_x: List[float] = []
    sub_y: List[float] = []
    node_ids: List[str] = []
    node_subtitles: List[str] = []
    node_hover: List[str] = []
    node_colors: List[str] = []
    halo_colors: List[str] = []
    node_sizes: List[int] = []
    halo_sizes: List[int] = []
    shadow_sizes: List[int] = []
    line_widths: List[float] = []
    line_colors: List[str] = []

    used_color_indices: set[int] = set()

    for node in G.nodes():
        x, y = layout_pos[node]
        data = G.nodes[node]
        deg = G.degree(node)
        cname = str(data.get("course_name", node))
        short_name = cname if len(cname) <= 18 else cname[:16].rstrip() + "…"
        enrolled = data.get("enrolled_students", 0)
        neighbors = sorted(G.neighbors(node))

        c_idx = coloring.get(node) if coloring else None
        if c_idx is not None:
            used_color_indices.add(c_idx)
        color_hex = get_color_hex(c_idx)
        if c_idx is not None:
            slot_desc = slot_labels.get(c_idx, f"Slot {c_idx + 1}") if slot_labels else f"Slot {c_idx + 1}"
        else:
            slot_desc = "Belum diwarnai"

        is_highlight = highlight_vertex == node
        base_size = 44 if is_highlight else min(44, 34 + deg * 2)

        node_x.append(x)
        node_y.append(y)
        shadow_x.append(x + 0.025)
        shadow_y.append(y - 0.032)
        spec_x.append(x - 0.030)
        spec_y.append(y + 0.030)

        # Place course subtitle radially OUTSIDE the ring so it never crosses edges!
        if is_ring:
            dist = math.hypot(x, y) or 1.0
            ux, uy = x / dist, y / dist
            sub_x.append(x + ux * 0.34)
            sub_y.append(y + uy * 0.26)
        else:
            sub_x.append(x)
            sub_y.append(y - 0.19)

        node_ids.append(str(node))
        node_subtitles.append(short_name)
        node_colors.append(color_hex)
        halo_colors.append(_hex_to_rgba(color_hex, 0.30 if is_highlight else 0.22))
        node_sizes.append(base_size)
        halo_sizes.append(base_size + (26 if is_highlight else 18))
        shadow_sizes.append(base_size + 4)
        line_widths.append(4.0 if is_highlight else 2.4)
        line_colors.append(highlight_ring if is_highlight else normal_ring)

        node_hover.append(
            f"<b>{node} — {cname}</b><br>"
            f"Derajat Konflik: <b>{deg}</b><br>"
            f"Mahasiswa Terdaftar: <b>{enrolled}</b><br>"
            f"Tetangga Konflik: {', '.join(neighbors) if neighbors else 'Tidak ada (Terisolasi)'}<br>"
            f"Penugasan: <b>{slot_desc}</b>"
        )

    # Layer A: Soft Drop Shadow
    fig.add_trace(
        go.Scatter(
            x=shadow_x,
            y=shadow_y,
            mode="markers",
            hoverinfo="none",
            marker=dict(size=shadow_sizes, color=shadow_color, line=dict(width=0)),
            showlegend=False,
        )
    )

    # Layer B: Luminous Outer Glow Halo
    fig.add_trace(
        go.Scatter(
            x=node_x,
            y=node_y,
            mode="markers",
            hoverinfo="none",
            marker=dict(size=halo_sizes, color=halo_colors, line=dict(width=0)),
            showlegend=False,
        )
    )

    # Layer C: Main 3D Orb with Course ID centered inside
    fig.add_trace(
        go.Scatter(
            x=node_x,
            y=node_y,
            mode="markers+text",
            text=node_ids,
            textposition="middle center",
            textfont=dict(size=10.5, color="#FFFFFF", family="Plus Jakarta Sans, sans-serif", weight="bold"),
            hoverinfo="text",
            hovertext=node_hover,
            marker=dict(
                size=node_sizes,
                color=node_colors,
                line=dict(width=line_widths, color=line_colors),
            ),
            showlegend=False,
        )
    )

    # Layer D: Subtle Glossy Specular Highlight
    fig.add_trace(
        go.Scatter(
            x=spec_x,
            y=spec_y,
            mode="markers",
            hoverinfo="none",
            marker=dict(size=8, color="rgba(255, 255, 255, 0.35)", line=dict(width=0)),
            showlegend=False,
        )
    )

    # Layer E: Crisp Course Name Subtitle placed outside
    fig.add_trace(
        go.Scatter(
            x=sub_x,
            y=sub_y,
            mode="text",
            text=node_subtitles,
            textposition="middle center",
            textfont=dict(size=10.5, color=sub_text_color, family="Plus Jakarta Sans, sans-serif"),
            hoverinfo="none",
            showlegend=False,
        )
    )

    # Column header annotations when in slot_columns mode
    if layout_mode == "slot_columns" and coloring:
        col_x_map: Dict[int, float] = {}
        for n, (nx_val, _) in layout_pos.items():
            col_x_map[coloring.get(n, -1)] = nx_val
        max_y_val = max(p[1] for p in layout_pos.values())
        for c_key, cx_val in sorted(col_x_map.items()):
            col_title = f"Slot {c_key + 1}" if c_key >= 0 else "Belum Diwarnai"
            fig.add_annotation(
                x=cx_val,
                y=max_y_val + 0.35,
                text=f"<b>{col_title}</b>",
                showarrow=False,
                font=dict(size=12, color=get_color_hex(c_key) if c_key >= 0 else sub_text_color),
            )

    # Legend entries for assigned color slots
    for c_idx in sorted(used_color_indices):
        lbl = slot_labels.get(c_idx, f"Slot {c_idx + 1}") if slot_labels else f"Slot {c_idx + 1}"
        short_lbl = lbl.split(" (")[0]
        fig.add_trace(
            go.Scatter(
                x=[None],
                y=[None],
                mode="markers",
                name=short_lbl,
                marker=dict(
                    size=12,
                    color=get_color_hex(c_idx),
                    line=dict(width=1.5, color=normal_ring),
                ),
                showlegend=True,
            )
        )

    all_xs = node_x + sub_x
    all_ys = node_y + sub_y
    span_x = max(max(all_xs) - min(all_xs), 1.0)
    span_y = max(max(all_ys) - min(all_ys), 1.0)
    pad_x = span_x * 0.16
    pad_y_bottom = span_y * 0.18
    pad_y_top = span_y * 0.22

    fig.update_layout(
        title=dict(text=f"<b>{title}</b>", font=dict(size=15, color=text_color), x=0.02, y=0.96),
        hovermode="closest",
        margin=dict(b=46, l=20, r=20, t=58),
        xaxis=dict(
            showgrid=False,
            zeroline=False,
            showticklabels=False,
            range=[min(all_xs) - pad_x, max(all_xs) + pad_x],
        ),
        yaxis=dict(
            showgrid=False,
            zeroline=False,
            showticklabels=False,
            range=[min(all_ys) - pad_y_bottom, max(all_ys) + pad_y_top],
        ),
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.02,
            xanchor="center",
            x=0.5,
            font=dict(size=11, color=sub_text_color),
            bgcolor="rgba(0,0,0,0)",
        ),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        height=580,
    )
    return fig
