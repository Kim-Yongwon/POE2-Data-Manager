"""Plan additional ordinary passive nodes from a recorded allocation."""
import argparse
from collections import defaultdict, deque
import json
from pathlib import Path
import sqlite3


def incremental_predecessors(start, allocated, kinds, adjacency):
    active = set(allocated) | {start}
    if kinds.get(start) != "START" or any(
        kinds.get(node) not in ("ORDINARY", "ATTRIBUTE_CHOICE") for node in active - {start}
    ):
        raise ValueError("Invalid existing allocation")

    seen = {start}
    queue = deque([start])
    while queue:
        node = queue.popleft()
        for neighbor in adjacency[node] & active - seen:
            seen.add(neighbor)
            queue.append(neighbor)
    if seen != active:
        raise ValueError("Existing allocation is disconnected")

    predecessor = dict.fromkeys(active)
    queue = deque(sorted(active))
    while queue:
        node = queue.popleft()
        for neighbor in sorted(adjacency[node]):
            if neighbor in predecessor or kinds[neighbor] == "START":
                continue
            predecessor[neighbor] = node
            queue.append(neighbor)
    return predecessor


def additional_path(predecessor, target):
    if target not in predecessor:
        return None
    path = []
    while predecessor[target] is not None:
        path.append(target)
        target = predecessor[target]
    return path[::-1]


def read_allocated(snapshot, kinds, graph):
    allocated = set(snapshot["allocated_node_ids"])
    indexed = allocated & kinds.keys()
    sockets = sorted(allocated - indexed)
    for node in sockets:
        record = graph.get(node, {})
        neighbors = {int(value) for value in record.get("in", []) + record.get("out", [])}
        if not record.get("isJewelSocket") or len(neighbors) != 1 or not neighbors <= indexed:
            raise ValueError(f"Recorded allocation {node} cannot be retained as an indexed leaf socket")
    return indexed, sockets


def describe_node(node, graph, kinds, overrides):
    base = graph[node]
    override = overrides.get(node)
    return {
        "passive_id": node,
        "skill_override_id": override[0] if override else None,
        "name": override[1] if override and override[1] else base["name"],
        "kind": kinds[node],
        "stats": override[2] if override else base.get("stats", []),
    }


def combine_routes(start, active, destinations, kinds, adjacency):
    results = []
    for order in (destinations, destinations[::-1]):
        selected = set(active)
        extra = []
        for target in order:
            path = additional_path(incremental_predecessors(start, selected, kinds, adjacency), target)
            if path is None:
                raise ValueError(f"Unreachable route target {target}")
            extra.extend(path)
            selected.update(path)
        results.append(extra)
    return min(results, key=lambda route: (len(route), route))


def report_routes(db, snapshot, request):
    start = snapshot["graph"]["class_start_id"]
    rows = db.execute(
        "SELECT class_index, source_sha FROM class_start_mapping WHERE passive_id=? AND class_name=?",
        (start, request["class_name"]),
    ).fetchall()
    if len(rows) != 1 or rows[0][1] != snapshot["graph"]["source_commit"]:
        return {
            "status": "GRAPH_REVISION_REVIEW_REQUIRED",
            "observed_date": snapshot["observed_date"],
            "snapshot_revision": snapshot["graph"]["source_commit"],
            "candidate_revisions": sorted({row[1] for row in rows}),
            "class_start_id": start,
        }

    class_index, source_sha = rows[0]
    graph = {node: json.loads(raw) for node, raw in db.execute(
        "SELECT id, graph_json FROM passives WHERE graph_json IS NOT NULL"
    )}
    kinds = dict(db.execute("SELECT passive_id, route_kind FROM route_nodes"))
    adjacency = defaultdict(set)
    for a, b in db.execute("SELECT a, b FROM route_edges"):
        adjacency[a].add(b)
        adjacency[b].add(a)
    overrides = {
        base: (override, name, json.loads(stats))
        for base, override, name, stats in db.execute("""
            SELECT passive_id, override_id, name, stats_json
            FROM class_passive_overrides WHERE class_index=?
        """, (class_index,))
    }
    active, sockets = read_allocated(snapshot, kinds, graph)
    budget = snapshot["observed"]["unspent_general"]
    if type(budget) is not int or budget < 0:
        raise ValueError("The snapshot must record available ordinary passive points")
    predecessor = incremental_predecessors(start, active, kinds, adjacency)
    costs = {}
    choices = []
    for target in request["targets"]:
        node = target["passive_id"]
        path = additional_path(predecessor, node)
        if path is None:
            raise ValueError(f"Cannot reach recorded planning target {node}")
        costs[node] = len(path)
        entry = describe_node(node, graph, kinds, overrides)
        entry.update({
            "goal": target["goal"],
            "additional_points": len(path),
            "within_budget": len(path) <= budget,
            "branches_from": predecessor[path[0]] if path else node,
            "steps": [describe_node(step, graph, kinds, overrides) for step in path],
        })
        choices.append(entry)

    combinations = []
    for group in request["pairs"]:
        targets = group["target_ids"]
        assert len(targets) == 2 and len(set(targets)) == 2 and set(targets) <= costs.keys()
        path = combine_routes(start, active, targets, kinds, adjacency)
        comparison = sum(costs[target] for target in targets)
        combinations.append({
            "goal": group["goal"],
            "target_ids": targets,
            "separate_route_points": comparison,
            "combined_candidate_points": len(path),
            "within_budget": len(path) <= budget,
            "steps": [describe_node(step, graph, kinds, overrides) for step in path],
        })
    return {
        "status": "STRUCTURAL_CANDIDATES",
        "observed_date": snapshot["observed_date"],
        "ggg_revision": source_sha,
        "class_name": request["class_name"],
        "class_start_id": start,
        "general_points": budget,
        "indexed_existing_nodes": len(active),
        "existing_leaf_sockets": sockets,
        "targets": choices,
        "paired_candidates": combinations,
        "scope": "One point for each new indexed ordinary or attribute-choice node. Each pair compares the two target orders. Attribute selections need build-specific confirmation.",
        "certified": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalogue", type=Path)
    parser.add_argument("case_file", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    case = json.loads(args.case_file.read_text())
    if case["schema_version"] != 1:
        parser.error("Unsupported passive route case version")
    captured = json.loads(Path(case["passive_snapshot"]).read_text())
    with sqlite3.connect(args.catalogue.resolve().as_uri() + "?mode=ro", uri=True) as db:
        report = report_routes(db, captured, case)
    encoded = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(encoded + "\n")
        print("OBSERVED_PASSIVE_ROUTES", json.dumps({
            "status": report["status"],
            "general_points": report.get("general_points"),
            "target_points": {t["passive_id"]: t["additional_points"] for t in report.get("targets", [])},
            "shared_route_points": [p["combined_candidate_points"] for p in report.get("paired_candidates", [])],
        }))
    else:
        print(encoded)
