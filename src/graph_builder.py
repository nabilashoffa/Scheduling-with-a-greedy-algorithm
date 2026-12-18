"""Conflict graph construction and Plotly visualization using NetworkX."""

from __future__ import annotations

from itertools import combinations
from typing import Any, Dict, List, Optional

import networkx as nx
import pandas as pd
import plotly.graph_objects as go

COLOR_PALETTE = [
    "#1E40AF",  # Blue 800
    "#059669",  # Emerald 600
    "#D97706",  # Amber 600
    "#DC2626",  # Red 600
    "#7C3AED",  # Violet 600
    "#0891B2",  # Cyan 600
    "#DB2777",  # Pink 600
    "#4F46E5",  # Indigo 600
    "#65A30D",  # Lime 600
    "#EA580C",  # Orange 600
    "#0D9488",  # Teal 600
    "#9333EA",  # Purple 600
]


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


def compute_graph_layout(G: nx.Graph) -> Dict[str, tuple]:
    """Deterministic, well-centered 2D node layout for Plotly.

    Handles disconnected/isolated vertices gracefully so isolated nodes never
    push the main connected component to the corner of the canvas.
    """
    if G.number_of_nodes() == 0:
        return {}
    if G.number_of_nodes() == 1:
        node = next(iter(G.nodes()))
        return {node: (0.0, 0.0)}
    if G.number_of_edges() == 0:
        return nx.circular_layout(G, scale=1.0)

    connected_nodes = [n for n in G.nodes() if G.degree(n) > 0]
    isolated_nodes = sorted([n for n in G.nodes() if G.degree(n) == 0])

    pos: Dict[str, tuple] = {}

    if connected_nodes:
        sub = G.subgraph(connected_nodes)
        raw_pos = nx.spring_layout(
            sub,
            seed=42,
            k=1.15 / max(1.0, (len(connected_nodes) ** 0.4)),
            iterations=120,
        )
        xs = [p[0] for p in raw_pos.values()]
        ys = [p[1] for p in raw_pos.values()]
        cx = (min(xs) + max(xs)) / 2.0
        cy = (min(ys) + max(ys)) / 2.0
        span_x = max(max(xs) - min(xs), 1e-6)
        span_y = max(max(ys) - min(ys), 1e-6)
        for n, (x, y) in raw_pos.items():
            pos[n] = (((x - cx) / span_x) * 2.0, ((y - cy) / span_y) * 1.6)

    if isolated_nodes:
        n_iso = len(isolated_nodes)
        iso_x = 1.45 if connected_nodes else 0.0
        for idx, node in enumerate(isolated_nodes):
            if n_iso == 1:
                iso_y = 0.0
            else:
                iso_y = 0.75 - (1.5 * idx / (n_iso - 1))
            pos[node] = (iso_x, iso_y)

    # Re-center the combined layout around (0, 0)
    all_x = [p[0] for p in pos.values()]
    all_y = [p[1] for p in pos.values()]
    mid_x = (min(all_x) + max(all_x)) / 2.0
    mid_y = (min(all_y) + max(all_y)) / 2.0
    return {n: (x - mid_x, y - mid_y) for n, (x, y) in pos.items()}


def build_graph_figure(
    G: nx.Graph,
    coloring: Optional[Dict[str, int]] = None,
    slot_labels: Optional[Dict[int, str]] = None,
    highlight_vertex: Optional[str] = None,
    title: str = "Visualisasi Graf Konflik Akademik",
    pos: Optional[Dict[str, tuple]] = None,
    dark_mode: Optional[bool] = None,
) -> go.Figure:
    """Create an interactive Plotly visualization of the conflict graph."""
    if dark_mode is None:
        try:
            import streamlit as st

            dark_mode = bool(st.session_state.get("dark_mode", False))
        except Exception:
            dark_mode = False

    text_color = "#F1F5F9" if dark_mode else "#0B1437"
    edge_color = "rgba(148, 163, 184, 0.42)" if dark_mode else "#CBD5E1"
    highlight_ring = "#F8FAFC" if dark_mode else "#0F172A"
    normal_ring = "#0F172A" if dark_mode else "#FFFFFF"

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
            height=460,
        )
        return fig

    layout_pos = pos if pos is not None else compute_graph_layout(G)

    # Edges trace
    edge_x: List[Optional[float]] = []
    edge_y: List[Optional[float]] = []
    mid_x: List[float] = []
    mid_y: List[float] = []
    mid_hover: List[str] = []

    for u, v, data in G.edges(data=True):
        x0, y0 = layout_pos[u]
        x1, y1 = layout_pos[v]
        edge_x.extend([x0, x1, None])
        edge_y.extend([y0, y1, None])
        shared = data.get("shared_students", [])
        mid_x.append((x0 + x1) / 2.0)
        mid_y.append((y0 + y1) / 2.0)
        mid_hover.append(
            f"<b>Konflik: {u} ↔ {v}</b><br>"
            f"Jumlah Mahasiswa Bersama: {len(shared)}<br>"
            f"Mahasiswa: {', '.join(shared[:8])}{'...' if len(shared) > 8 else ''}"
        )

    fig.add_trace(
        go.Scatter(
            x=edge_x,
            y=edge_y,
            line=dict(width=1.8, color=edge_color),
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
                marker=dict(size=8, color="rgba(148,163,184,0.28)"),
                hoverinfo="text",
                text=mid_hover,
                showlegend=False,
            )
        )

    # Nodes trace
    node_x: List[float] = []
    node_y: List[float] = []
    node_labels: List[str] = []
    node_hover: List[str] = []
    node_colors: List[str] = []
    node_sizes: List[int] = []
    line_widths: List[float] = []
    line_colors: List[str] = []

    for node in G.nodes():
        x, y = layout_pos[node]
        data = G.nodes[node]
        deg = G.degree(node)
        cname = data.get("course_name", node)
        enrolled = data.get("enrolled_students", 0)
        neighbors = sorted(G.neighbors(node))

        c_idx = coloring.get(node) if coloring else None
        color_hex = get_color_hex(c_idx)
        if c_idx is not None:
            slot_desc = slot_labels.get(c_idx, f"Warna / Slot {c_idx + 1}") if slot_labels else f"Warna / Slot {c_idx + 1}"
        else:
            slot_desc = "Belum diwarnai"

        is_highlight = highlight_vertex == node
        node_x.append(x)
        node_y.append(y)
        node_labels.append(node)
        node_colors.append(color_hex)
        node_sizes.append(36 if is_highlight else min(34, 22 + deg * 2))
        line_widths.append(4.0 if is_highlight else 2.2)
        line_colors.append(highlight_ring if is_highlight else normal_ring)
        node_hover.append(
            f"<b>{node} — {cname}</b><br>"
            f"Derajat Konflik: {deg}<br>"
            f"Mahasiswa Terdaftar: {enrolled}<br>"
            f"Tetangga Konflik: {', '.join(neighbors) if neighbors else 'Tidak ada'}<br>"
            f"Penugasan: {slot_desc}"
        )

    fig.add_trace(
        go.Scatter(
            x=node_x,
            y=node_y,
            mode="markers+text",
            text=node_labels,
            textposition="top center",
            textfont=dict(size=11.5, color=text_color, family="Plus Jakarta Sans, sans-serif"),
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

    xs = [p[0] for p in layout_pos.values()]
    ys = [p[1] for p in layout_pos.values()]
    span_x = max(max(xs) - min(xs), 1.0)
    span_y = max(max(ys) - min(ys), 1.0)
    pad_x = span_x * 0.16
    pad_y_bottom = span_y * 0.16
    pad_y_top = span_y * 0.24

    fig.update_layout(
        title=dict(text=f"<b>{title}</b>", font=dict(size=15, color=text_color), x=0.02),
        hovermode="closest",
        margin=dict(b=20, l=20, r=20, t=54),
        xaxis=dict(
            showgrid=False,
            zeroline=False,
            showticklabels=False,
            range=[min(xs) - pad_x, max(xs) + pad_x],
        ),
        yaxis=dict(
            showgrid=False,
            zeroline=False,
            showticklabels=False,
            range=[min(ys) - pad_y_bottom, max(ys) + pad_y_top],
        ),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        height=520,
    )
    return fig
