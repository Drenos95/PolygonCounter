# PolygonCounter
Simply counts and tells the polygons of a `.gltf`, `.glb` or `.obj` files.

**Needs Python 3** (no extra packages).

## Usage

Drag files or folders onto `polycount.bat`, or run:

`python polycount.py "path\to\folder"`

- **.glb / .gltf**: reports triangles as placed in the scene, so a mesh used twice counts twice
  (when that differs, the count with each mesh counted once is shown too).
- **.obj**: reports polygons (faces) and triangles.
- **Folders** are searched recursively and a **prints the total** of all. Folders can contain non-compliant files, they will simply be ignored.
