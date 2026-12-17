#!/usr/bin/env python3
"""Count the polygons in .glb, .gltf and .obj files.

Usage:
    python polycount.py <file or folder> [more files or folders...]

Folders are searched recursively for supported files.
Only the standard library is used; geometry is never loaded into memory.
"""

import json
import os
import struct
import sys

SUPPORTED = (".glb", ".gltf", ".obj")

# glTF primitive modes
POINTS, LINES, LINE_LOOP, LINE_STRIP, TRIANGLES, TRIANGLE_STRIP, TRIANGLE_FAN = range(7)


# --------------------------------------------------------------------------- glTF

def read_glb_json(path):
    """Return the JSON chunk of a .glb file as a dict."""
    with open(path, "rb") as f:
        header = f.read(12)
        if len(header) < 12:
            raise ValueError("file is too small to be a GLB")
        magic, version, _length = struct.unpack("<4sII", header)
        if magic != b"glTF":
            raise ValueError("not a GLB file (bad magic)")
        if version != 2:
            raise ValueError(f"unsupported GLB version {version} (only 2 is supported)")
        chunk_header = f.read(8)
        if len(chunk_header) < 8:
            raise ValueError("GLB is truncated")
        chunk_length, chunk_type = struct.unpack("<I4s", chunk_header)
        if chunk_type != b"JSON":
            raise ValueError("first GLB chunk is not JSON")
        data = f.read(chunk_length)
    return json.loads(data.decode("utf-8-sig"))


def read_gltf_json(path):
    with open(path, "r", encoding="utf-8-sig") as f:
        return json.load(f)


def primitive_triangles(gltf, prim):
    accessors = gltf.get("accessors", [])
    mode = prim.get("mode", TRIANGLES)
    if "indices" in prim:
        count = accessors[prim["indices"]]["count"]
    else:
        position = prim.get("attributes", {}).get("POSITION")
        if position is None:
            return 0
        count = accessors[position]["count"]

    if mode == TRIANGLES:
        return count // 3
    if mode in (TRIANGLE_STRIP, TRIANGLE_FAN):
        return max(count - 2, 0)
    return 0  # points and lines have no polygons


def node_instance_count(gltf, node):
    """Copies drawn by EXT_mesh_gpu_instancing, or 1."""
    ext = node.get("extensions", {}).get("EXT_mesh_gpu_instancing")
    if not ext:
        return 1
    attributes = ext.get("attributes", {})
    if not attributes:
        return 1
    accessor = next(iter(attributes.values()))
    return gltf.get("accessors", [])[accessor]["count"]


def count_gltf(gltf):
    """Return (triangles placed in the scene, triangles of each mesh counted once)."""
    meshes = gltf.get("meshes", [])
    mesh_tris = [sum(primitive_triangles(gltf, p) for p in m.get("primitives", []))
                 for m in meshes]
    unique = sum(mesh_tris)

    scenes = gltf.get("scenes", [])
    if not scenes:
        return unique, unique  # nothing is placed: count every mesh once

    nodes = gltf.get("nodes", [])
    scene = scenes[gltf.get("scene", 0)]
    placed = 0
    stack = list(scene.get("nodes", []))
    visited = set()
    while stack:
        index = stack.pop()
        if index in visited:  # guard against malformed files with cycles
            continue
        visited.add(index)
        node = nodes[index]
        if "mesh" in node:
            placed += mesh_tris[node["mesh"]] * node_instance_count(gltf, node)
        stack.extend(node.get("children", []))
    return placed, unique


# --------------------------------------------------------------------------- OBJ

def count_obj(path):
    """Return (polygons, triangles) of an .obj file."""
    polygons = 0
    triangles = 0
    pending = b""
    with open(path, "rb") as f:
        for line in f:
            line = line.rstrip(b"\r\n")
            if line.endswith(b"\\"):  # line continuation
                pending += line[:-1] + b" "
                continue
            if pending:
                line = pending + line
                pending = b""
            line = line.lstrip()
            if line[:2] in (b"f ", b"f\t"):
                corners = len(line.split()) - 1
                if corners >= 3:
                    polygons += 1
                    triangles += corners - 2
    return polygons, triangles


# --------------------------------------------------------------------------- CLI

def fmt(n):
    return f"{n:,}"


def report(path):
    """Print the counts for one file. Return its triangle count."""
    ext = os.path.splitext(path)[1].lower()
    print(os.path.basename(path))
    if ext == ".obj":
        polygons, triangles = count_obj(path)
        print(f"  Polygons:  {fmt(polygons)}")
        print(f"  Triangles: {fmt(triangles)}")
    else:
        gltf = read_glb_json(path) if ext == ".glb" else read_gltf_json(path)
        placed, unique = count_gltf(gltf)
        print(f"  Triangles: {fmt(placed)}")
        if placed != unique:
            print(f"  (each mesh counted once: {fmt(unique)})")
    return triangles if ext == ".obj" else placed


def collect(paths):
    files = []
    for p in paths:
        if os.path.isdir(p):
            for root, _dirs, names in os.walk(p):
                for name in sorted(names):
                    if name.lower().endswith(SUPPORTED):
                        files.append(os.path.join(root, name))
        else:
            files.append(p)
    return files


def main(argv):
    if not argv:
        print(__doc__.strip())
        return 1

    files = collect(argv)
    if not files:
        print("No .glb, .gltf or .obj files found.")
        return 1

    total = 0
    errors = 0
    for path in files:
        if not path.lower().endswith(SUPPORTED):
            print(f"{os.path.basename(path)}\n  Skipped: not a .glb, .gltf or .obj file")
            errors += 1
            continue
        try:
            total += report(path)
        except Exception as e:  # keep going with the other files
            print(f"  Error: {e}")
            errors += 1

    counted = len(files) - errors
    if counted > 1:
        print(f"\nTotal for {counted} files: {fmt(total)} triangles")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
