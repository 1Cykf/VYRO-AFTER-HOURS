"""Readers for the source models used by convert-car.py.

Each reader returns a list of parts:
    {"name": node path, "mat": material name, "pos": (N,3) float64 world
     positions, "nrm": (N,3) float64 world normals or None, "tri": (M,3) int}
Only geometry is read; textures are ignored because the game's car shader
works from material tags rather than image maps.
"""
import json
import os
import struct
import zlib

import numpy as np

# --------------------------------------------------------------------- glTF

_COMP = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16,
         5125: np.uint32, 5126: np.float32}
_NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def _quat_mat(q):
    x, y, z, w = q
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def load_glb(path):
    data = open(path, "rb").read()
    if data[:4] != b"glTF":
        raise ValueError("not a GLB file")
    jlen, = struct.unpack_from("<I", data, 12)
    gl = json.loads(data[20:20 + jlen])
    off = 20 + jlen
    blen, = struct.unpack_from("<I", data, off)
    binchunk = data[off + 8:off + 8 + blen]

    def accessor(i):
        a = gl["accessors"][i]
        bv = gl["bufferViews"][a["bufferView"]]
        dt = np.dtype(_COMP[a["componentType"]])
        n = _NCOMP[a["type"]]
        start = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        stride = bv.get("byteStride", 0) or dt.itemsize * n
        count = a["count"]
        raw = np.frombuffer(binchunk, np.uint8, stride * (count - 1) + dt.itemsize * n, start)
        arr = np.lib.stride_tricks.as_strided(
            raw.view(dt) if stride % dt.itemsize == 0 and start % dt.itemsize == 0 else
            np.frombuffer(bytes(raw), dt), shape=(count, n),
            strides=(stride, dt.itemsize)).astype(np.float64 if dt == np.float32 else np.int64)
        if a.get("normalized") and dt != np.float32:
            arr = arr / float(np.iinfo(dt).max)
        return arr

    mats = [m.get("name", "mat%d" % i) for i, m in enumerate(gl.get("materials", []))]
    images, full = {}, {}

    def image(ti):
        tex = gl["textures"][ti]
        src = tex.get("source")
        if src is None:
            return None
        if src not in images:
            img = gl["images"][src]
            try:
                from PIL import Image
                import io
                if "bufferView" in img:
                    bv = gl["bufferViews"][img["bufferView"]]
                    raw = binchunk[bv.get("byteOffset", 0):bv.get("byteOffset", 0) + bv["byteLength"]]
                    im = Image.open(io.BytesIO(raw)).convert("RGBA")
                else:
                    im = None
                if im is not None:
                    full[src] = im.copy()
                    im.thumbnail((256, 256))
                    images[src] = np.asarray(im, np.float64) / 255.0
                else:
                    images[src] = None
            except Exception:
                images[src] = None
        return images[src]

    def look(mi, uv):
        """Per-vertex albedo (RGB 0-1, sRGB), opacity, metalness, roughness."""
        m = gl["materials"][mi] if mi is not None else {}
        pbr = m.get("pbrMetallicRoughness", {})
        f = np.array(pbr.get("baseColorFactor", [1, 1, 1, 1]), float)
        n = len(uv) if uv is not None else 0
        col = np.tile(f, (max(n, 1), 1))
        t = pbr.get("baseColorTexture")
        if t is not None and uv is not None:
            img = image(t["index"])
            if img is not None:
                h, w = img.shape[:2]
                x = (np.mod(uv[:, 0], 1) * (w - 1)).astype(int)
                y = (np.mod(uv[:, 1], 1) * (h - 1)).astype(int)
                col = img[y, x] * f
        bump = m.get("normalTexture")
        if bump is not None:
            image(bump["index"])
        glow = m.get("emissiveTexture")
        if glow is not None:
            image(glow["index"])
        return {"rgba": col, "bump": gl["textures"][bump["index"]].get("source") if bump is not None else None,
                "metal": pbr.get("metallicFactor", 1.0) if pbr.get("metallicFactor") is not None else 1.0,
                "rough": pbr.get("roughnessFactor", 1.0) if pbr.get("roughnessFactor") is not None else 1.0,
                "blend": m.get("alphaMode") == "BLEND", "tex": t is not None, "factor": f,
                "img": gl["textures"][t["index"]].get("source") if t is not None and uv is not None else None}

    parts = []

    def walk(ni, parent, path):
        node = gl["nodes"][ni]
        if "matrix" in node:
            local = np.array(node["matrix"], float).reshape(4, 4).T
        else:
            local = np.eye(4)
            s = np.array(node.get("scale", [1, 1, 1]), float)
            r = _quat_mat(node.get("rotation", [0, 0, 0, 1]))
            local[:3, :3] = r * s
            local[:3, 3] = node.get("translation", [0, 0, 0])
        world = parent @ local
        name = path + "/" + node.get("name", str(ni))
        if "mesh" in node:
            mesh = gl["meshes"][node["mesh"]]
            for prim in mesh["primitives"]:
                if prim.get("mode", 4) != 4:
                    continue
                pos = accessor(prim["attributes"]["POSITION"])
                nrm = accessor(prim["attributes"]["NORMAL"]) if "NORMAL" in prim["attributes"] else None
                if "indices" in prim:
                    tri = accessor(prim["indices"]).reshape(-1, 3)
                else:
                    tri = np.arange(len(pos)).reshape(-1, 3)
                P = pos @ world[:3, :3].T + world[:3, 3]
                N = None
                if nrm is not None:
                    nm = np.linalg.inv(world[:3, :3]).T
                    N = nrm @ nm.T
                    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
                if np.linalg.det(world[:3, :3]) < 0:
                    tri = tri[:, ::-1]
                m = prim.get("material")
                uv = accessor(prim["attributes"]["TEXCOORD_0"]) if "TEXCOORD_0" in prim["attributes"] else None
                lk = look(m, uv)
                rgba = lk.pop("rgba")
                if len(rgba) != len(P):
                    rgba = np.tile(rgba[0], (len(P), 1))
                parts.append({"name": name + "|" + mesh.get("name", ""),
                              "mat": mats[m] if m is not None else "",
                              "pos": P, "nrm": N, "tri": tri.astype(np.int64), "rgba": rgba, "uv": uv, **lk})
        for c in node.get("children", []):
            walk(c, world, name)

    scene = gl["scenes"][gl.get("scene", 0)]
    for r in scene["nodes"]:
        walk(r, np.eye(4), "")
    INFO = {"up": "y", "unit": 1.0}
    INFO["images"] = full
    return parts, INFO


# ---------------------------------------------------------------------- FBX


def _fbx_nodes(data):
    version, = struct.unpack_from("<I", data, 23)
    wide = version >= 7500
    hdr = struct.Struct("<QQQB" if wide else "<IIIB")

    def read_prop(o):
        t = chr(data[o]); o += 1
        if t == "Y": return struct.unpack_from("<h", data, o)[0], o + 2
        if t == "C": return bool(data[o]), o + 1
        if t == "I": return struct.unpack_from("<i", data, o)[0], o + 4
        if t == "F": return struct.unpack_from("<f", data, o)[0], o + 4
        if t == "D": return struct.unpack_from("<d", data, o)[0], o + 8
        if t == "L": return struct.unpack_from("<q", data, o)[0], o + 8
        if t in "SR":
            n, = struct.unpack_from("<I", data, o); o += 4
            v = data[o:o + n]
            return (v.decode("utf-8", "replace") if t == "S" else v), o + n
        if t in "fdlib":
            n, enc, clen = struct.unpack_from("<III", data, o); o += 12
            raw = data[o:o + clen]
            if enc == 1:
                raw = zlib.decompress(raw)
            dt = {"f": "<f4", "d": "<f8", "l": "<i8", "i": "<i4", "b": "u1"}[t]
            return np.frombuffer(raw, dt, n), o + clen
        raise ValueError("bad FBX property type %r" % t)

    def read_node(o):
        end, nprops, plen, nlen = hdr.unpack_from(data, o)
        if end == 0:
            return None, o + hdr.size
        o += hdr.size
        name = data[o:o + nlen].decode(); o += nlen
        props = []
        for _ in range(nprops):
            v, o = read_prop(o)
            props.append(v)
        children = []
        while o < end:
            c, o = read_node(o)
            if c is None:
                break
            children.append(c)
        return {"name": name, "props": props, "children": children}, end

    o = 27
    top = []
    while o < len(data) - hdr.size:
        n, o2 = read_node(o)
        if n is None:
            break
        top.append(n)
        o = o2
    return top


def _child(node, name):
    for c in node["children"]:
        if c["name"] == name:
            return c
    return None


def _props70(node):
    out = {}
    p = _child(node, "Properties70")
    if p:
        for c in p["children"]:
            if c["name"] == "P":
                out[c["props"][0]] = c["props"][4:]
    return out


def _euler(r, order=0):
    rx, ry, rz = np.radians(r)
    X = np.array([[1, 0, 0], [0, np.cos(rx), -np.sin(rx)], [0, np.sin(rx), np.cos(rx)]])
    Y = np.array([[np.cos(ry), 0, np.sin(ry)], [0, 1, 0], [-np.sin(ry), 0, np.cos(ry)]])
    Z = np.array([[np.cos(rz), -np.sin(rz), 0], [np.sin(rz), np.cos(rz), 0], [0, 0, 1]])
    return Z @ Y @ X  # eEulerXYZ: X applied first


def load_fbx(path):
    data = open(path, "rb").read()
    if not data.startswith(b"Kaydara FBX Binary"):
        raise ValueError("only binary FBX is supported")
    top = _fbx_nodes(data)
    byname = {n["name"]: n for n in top}
    gs = _props70(byname["GlobalSettings"])
    info = {"up": "y", "unit": float(gs.get("UnitScaleFactor", [1.0])[0]) / 100.0,
            "upAxis": int(gs.get("UpAxis", [1])[0]), "upSign": int(gs.get("UpAxisSign", [1])[0]),
            "frontAxis": int(gs.get("FrontAxis", [2])[0]), "frontSign": int(gs.get("FrontAxisSign", [1])[0]),
            "coordAxis": int(gs.get("CoordAxis", [0])[0]), "coordSign": int(gs.get("CoordAxisSign", [1])[0])}

    objects = byname["Objects"]["children"]
    geoms, models, mats, mat_props = {}, {}, {}, {}
    for o in objects:
        uid = o["props"][0]
        if o["name"] == "Geometry" and o["props"][2] == "Mesh":
            geoms[uid] = o
        elif o["name"] == "Model":
            models[uid] = o
        elif o["name"] == "Material":
            mname = o["props"][1].split("\x00")[0]
            mats[uid] = mname
            mp = _props70(o)
            dc = mp.get("DiffuseColor", [0.5, 0.5, 0.5])[:3]
            op = mp.get("Opacity", [1.0])[0]
            if "TransparencyFactor" in mp and "Opacity" not in mp:
                op = max(0.0, 1.0 - float(mp["TransparencyFactor"][0]))
            sh = float(mp.get("ShininessExponent", mp.get("Shininess", [20.0]))[0])
            mat_props[mname] = (
                np.array([float(dc[0]), float(dc[1]), float(dc[2]), float(op)], float),
                max(0.05, min(1.0, 1.0 - np.log2(max(sh, 1.0)) / 10.0)),
            )
    tex_file, mat_tex = {}, {}
    for o in objects:
        if o["name"] == "Texture":
            c = _child(o, "RelativeFilename") or _child(o, "FileName")
            if c:
                tex_file[o["props"][0]] = os.path.basename(c["props"][0].replace("\\", "/"))
    for c in byname["Connections"]["children"]:
        if c["props"][0] == "OP" and c["props"][1] in tex_file and c["props"][2] in mats:
            prop = str(c["props"][3]).lower()
            mname = mats[c["props"][2]]
            if prop == "diffusecolor":
                mat_tex[mname] = tex_file[c["props"][1]]
            elif mname not in mat_tex and any(k in prop for k in ("diffuse", "basecolor", "base_color", "albedo")):
                mat_tex[mname] = tex_file[c["props"][1]]
    info["images"] = {}
    info["img_arr"] = {}
    here = os.path.dirname(path)
    parent = os.path.dirname(here)
    file_index = {}
    for base_dir in (here, parent):
        if base_dir and os.path.isdir(base_dir):
            for r_dir, _, f_names in os.walk(base_dir):
                for fn in f_names:
                    file_index.setdefault(fn.lower(), os.path.join(r_dir, fn))
    for name in set(mat_tex.values()):
        fp = file_index.get(name.lower())
        if fp:
            try:
                from PIL import Image
                im = Image.open(fp).convert("RGBA")
                info["images"][name] = im
                info["img_arr"][name] = np.asarray(im, np.float64) / 255.0
            except Exception:
                pass
    parent = {}
    geom_model = {}
    model_mats = {}
    for c in byname["Connections"]["children"]:
        if c["props"][0] != "OO":
            continue
        a, b = c["props"][1], c["props"][2]
        if a in models and (b in models or b == 0):
            parent[a] = b
        elif a in geoms and b in models:
            geom_model[a] = b
        elif a in mats and b in models:
            model_mats.setdefault(b, []).append(mats[a])

    cache = {}

    def world(uid):
        if uid == 0 or uid not in models:
            return np.eye(4)
        if uid in cache:
            return cache[uid]
        p = _props70(models[uid])
        T = np.array(p.get("Lcl Translation", [0, 0, 0]), float)
        R = np.array(p.get("Lcl Rotation", [0, 0, 0]), float)
        S = np.array(p.get("Lcl Scaling", [1, 1, 1]), float)
        pre = np.array(p.get("PreRotation", [0, 0, 0]), float)
        post = np.array(p.get("PostRotation", [0, 0, 0]), float)
        Roff = np.array(p.get("RotationOffset", [0, 0, 0]), float)
        Rpiv = np.array(p.get("RotationPivot", [0, 0, 0]), float)
        Soff = np.array(p.get("ScalingOffset", [0, 0, 0]), float)
        Spiv = np.array(p.get("ScalingPivot", [0, 0, 0]), float)

        def m3(m, t=None):
            M = np.eye(4); M[:3, :3] = m
            if t is not None: M[:3, 3] = t
            return M

        def tr(t):
            return m3(np.eye(3), t)
        L = (tr(T) @ tr(Roff) @ tr(Rpiv) @ m3(_euler(pre)) @ m3(_euler(R)) @
             np.linalg.inv(m3(_euler(post))) @ tr(-Rpiv) @ tr(Soff) @ tr(Spiv) @
             m3(np.diag(S)) @ tr(-Spiv))
        W = world(parent.get(uid, 0)) @ L
        cache[uid] = W
        return W

    parts = []
    for gid, g in geoms.items():
        mid = geom_model.get(gid)
        if mid is None:
            continue
        mp = _props70(models[mid])
        gT = np.array(mp.get("GeometricTranslation", [0, 0, 0]), float)
        gR = np.array(mp.get("GeometricRotation", [0, 0, 0]), float)
        gS = np.array(mp.get("GeometricScaling", [1, 1, 1]), float)
        G = np.eye(4); G[:3, :3] = _euler(gR) * gS; G[:3, 3] = gT
        W = world(mid) @ G
        if _child(g, "Vertices") is None or _child(g, "PolygonVertexIndex") is None:
            continue
        V = _child(g, "Vertices")["props"][0].reshape(-1, 3).astype(float)
        PVI = _child(g, "PolygonVertexIndex")["props"][0].astype(np.int64)
        ends = PVI < 0
        idx = np.where(ends, ~PVI, PVI)
        # polygon id for every polygon-vertex
        poly_id = np.concatenate([[0], np.cumsum(ends)[:-1]])
        starts = np.concatenate([[0], np.nonzero(ends)[0][:-1] + 1])
        # normals, per polygon-vertex or per control point
        N = None
        ln = _child(g, "LayerElementNormal")
        if ln:
            arr = _child(ln, "Normals")["props"][0].reshape(-1, 3).astype(float)
            mapping = _child(ln, "MappingInformationType")["props"][0]
            ref = _child(ln, "ReferenceInformationType")["props"][0]
            if ref == "IndexToDirect":
                arr = arr[_child(ln, "NormalsIndex")["props"][0]]
            if mapping == "ByPolygonVertex":
                N = arr
            elif mapping in ("ByVertex", "ByVertice", "ByControlPoint"):
                N = arr[idx]
        UV = None
        lu = _child(g, "LayerElementUV")
        if lu:
            arr = _child(lu, "UV")["props"][0].reshape(-1, 2).astype(float)
            if _child(lu, "ReferenceInformationType")["props"][0] == "IndexToDirect":
                arr = arr[_child(lu, "UVIndex")["props"][0]]
            UV = arr if _child(lu, "MappingInformationType")["props"][0] == "ByPolygonVertex" else arr[idx]
            UV = np.stack([UV[:, 0], 1 - UV[:, 1]], 1)
        # materials per polygon
        names = model_mats.get(mid, [""])
        pm = np.zeros(int(ends.sum()), np.int64)
        lm = _child(g, "LayerElementMaterial")
        if lm:
            mm = _child(lm, "Materials")["props"][0].astype(np.int64)
            if _child(lm, "MappingInformationType")["props"][0] == "ByPolygon":
                pm = mm
            else:
                pm[:] = mm[0] if len(mm) else 0
        # fan triangulation
        counts = np.diff(np.append(starts, len(PVI)))
        tris, tmat = [], []
        for k in range(1, counts.max() - 1 if len(counts) else 0):
            sel = counts > k + 1
            s0 = starts[sel]
            tris.append(np.stack([s0, s0 + k, s0 + k + 1], 1))
            tmat.append(pm[sel])
        if not tris:
            continue
        tris = np.concatenate(tris)
        tmat = np.concatenate(tmat)
        P = V[idx] @ W[:3, :3].T + W[:3, 3]
        NN = None
        if N is not None:
            NN = N @ np.linalg.inv(W[:3, :3])
            NN /= np.maximum(np.linalg.norm(NN, axis=1, keepdims=True), 1e-12)
        if np.linalg.det(W[:3, :3]) < 0:
            tris = tris[:, ::-1]
        mname = models[mid]["props"][1].split("\x00")[0]
        for mi in np.unique(tmat):
            t = tris[tmat == mi]
            used = np.unique(t)
            remap = np.full(len(P), -1, np.int64); remap[used] = np.arange(len(used))
            mat_n = names[mi] if mi < len(names) else ""
            tname = mat_tex.get(mat_n)
            uv_u = UV[used] if UV is not None else None
            factor, rough = mat_props.get(mat_n, (np.array([0.5, 0.5, 0.5, 1.0]), 0.5))
            if tname and tname in info["img_arr"] and uv_u is not None:
                arr = info["img_arr"][tname]
                h, w = arr.shape[:2]
                ix = np.clip(np.round(np.mod(uv_u[:, 0], 1.0) * (w - 1)), 0, w - 1).astype(int)
                iy = np.clip(np.round(np.mod(uv_u[:, 1], 1.0) * (h - 1)), 0, h - 1).astype(int)
                rgba_u = arr[iy, ix]
            else:
                rgba_u = np.tile(factor, (len(used), 1))
            parts.append({"name": mname, "mat": mat_n,
                          "pos": P[used], "nrm": NN[used] if NN is not None else None,
                          "tri": remap[t], "uv": uv_u,
                          "img": tname, "rgba": rgba_u,
                          "metal": 0.0, "rough": rough, "blend": factor[3] < 0.99})
    return parts, info


def load(path):
    if path.lower().endswith(".glb"):
        return load_glb(path)
    if path.lower().endswith(".fbx"):
        return load_fbx(path)
    raise ValueError("unsupported model format: " + path)
