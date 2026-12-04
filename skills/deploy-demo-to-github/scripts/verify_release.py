#!/usr/bin/env python3
"""Manifest a static release, then compare it with full recursive GitHub Git trees."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import unicodedata

FORMAT = "github-pages-demo-manifest-v1"
PRIVATE = {".git", ".hg", ".svn", ".ssh", ".aws", ".gnupg", ".codex", ".agents",
           ".npmrc", ".pypirc", ".netrc", ".docker", ".ds_store", "__macosx",
           "node_modules", "id_rsa", "id_ed25519"}
MODES = {"040000": "tree", "100644": "blob", "100755": "blob", "120000": "blob",
         "160000": "commit"}


def path_check(value, public=False):
    if not isinstance(value, str) or not value or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValueError(f"Invalid Git path: {value!r}")
    parts = value.split("/")
    if any(part in {"", ".", ".."} for part in parts) or "\\" in value or re.match(r"^[A-Za-z]:", value):
        raise ValueError(f"Unsafe Git path: {value!r}")
    if public and any(p.casefold() in PRIVATE or p.casefold() == ".env"
                      or p.casefold().startswith(".env.") or p.casefold().endswith((".p12", ".pfx", ".key"))
                      for p in parts):
        raise ValueError(f"Review private or non-release entry: {value!r}")
    return value


def hex_check(value, length):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{%d}" % length, value) is not None


def file_entry(file, path):
    metadata = file.stat()
    size = metadata.st_size
    mode = "100755" if metadata.st_mode & stat.S_IXUSR else "100644"
    sha = hashlib.sha256()
    blob = hashlib.sha1(f"blob {size}\0".encode("ascii"))
    count = 0
    with file.open("rb") as reader:
        for block in iter(lambda: reader.read(1024 * 1024), b""):
            sha.update(block)
            blob.update(block)
            count += len(block)
    if count != size:
        raise ValueError(f"File changed while reading: {path}")
    return {"path": path, "mode": mode, "size": size, "sha256": sha.hexdigest(),
            "gitBlobSha1": blob.hexdigest()}


def raise_error(error):
    raise error


def manifest(args):
    if args.stage.is_symlink():
        raise ValueError("Staging root may not be a symlink")
    root = args.stage.resolve(strict=True)
    output = args.manifest.resolve()
    if not root.is_dir() or output == root or root in output.parents or args.manifest.is_symlink():
        raise ValueError("Use a staging directory and a separate non-symlink output outside it")
    prefix = path_check(args.prefix, public=True) + "/" if args.prefix else ""
    files = []
    seen = set()
    for folder, dirs, names in os.walk(root, followlinks=False, onerror=raise_error):
        for name in sorted(dirs + names):
            file = Path(folder) / name
            path = path_check(prefix + file.relative_to(root).as_posix(), public=True)
            key = unicodedata.normalize("NFC", path).casefold()
            if key in seen:
                raise ValueError(f"Case/normalization collision: {path!r}")
            seen.add(key)
            mode = file.lstat().st_mode
            if stat.S_ISDIR(mode):
                continue
            if not stat.S_ISREG(mode):
                raise ValueError(f"Symlink or special file: {path!r}")
            files.append(file_entry(file, path))
    if not files:
        raise ValueError("No regular files in staging directory")
    files.sort(key=lambda e: e["path"])
    data = {"format": FORMAT, "prefix": args.prefix, "files": files}
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent, delete=False) as out:
            tmp = Path(out.name)
            json.dump(data, out, ensure_ascii=False, indent=2)
            out.write("\n")
        os.replace(tmp, output)
    finally:
        if tmp is not None and tmp.exists():
            tmp.unlink()
    return {"files": len(files), "manifest": str(output)}


def load(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object: {path}")
    return data


def read_manifest(path):
    data = load(path)
    if data.get("format") != FORMAT or not isinstance(data.get("files"), list) or not data["files"]:
        raise ValueError("Expected a manifest produced by the manifest command")
    prefix = path_check(data["prefix"], public=True) + "/" if data["prefix"] else ""
    expected = {}
    for entry in data["files"]:
        name = path_check(entry["path"], public=True)
        if (name in expected or not name.startswith(prefix) or entry["mode"] not in {"100644", "100755"}
                or not hex_check(entry["sha256"], 64) or not hex_check(entry["gitBlobSha1"], 40)
                or type(entry["size"]) is not int or entry["size"] < 0):
            raise ValueError(f"Invalid manifest entry: {name!r}")
        expected[name] = entry
    return expected


def read_tree(path):
    data = load(path)
    if data.get("truncated") is not False or not isinstance(data.get("tree"), list):
        raise ValueError("Provide a full GitHub recursive tree with truncated=false")
    entries = {}
    for entry in data["tree"]:
        name = path_check(entry["path"])
        if (name in entries or entry["mode"] not in MODES or MODES[entry["mode"]] != entry["type"]
                or not hex_check(entry["sha"], 40)):
            raise ValueError(f"Invalid tree entry: {name!r}")
        entries[name] = entry
    # A recursive listing includes parent directories. A nonempty directory's
    # immediate children must appear; Git can also represent a truly empty tree.
    parents = {name.rpartition("/")[0] for name in entries}
    for name, entry in entries.items():
        parent = name.rpartition("/")[0]
        if parent and entries.get(parent, {}).get("type") != "tree":
            raise ValueError(f"Incomplete tree at {name!r}")
        if entry["type"] == "tree" and name not in parents and entry["sha"] != "4b825dc642cb6eb9a060e54bf8d69288fbee4904":
            raise ValueError(f"Unexpanded directory {name!r}; request recursive=1")
    return entries


def signature(entry):
    if entry is None:
        return None
    return entry["type"], entry["mode"], entry["sha"]


def compare(args):
    expected = read_manifest(args.manifest)
    tree = read_tree(args.tree)
    mismatches = []
    for name, entry in expected.items():
        remote = tree.get(name)
        if (signature(remote) != ("blob", entry["mode"], entry["gitBlobSha1"])
                or remote.get("size", entry["size"]) != entry["size"]):
            mismatches.append(name)
    result = {"intendedFiles": len(expected), "missingOrDifferent": sorted(mismatches),
              "scope": "Manifest entries only; unrelated additions, deletions and edits unverified"}
    if args.exact:
        extra = sorted(name for name, entry in tree.items() if entry["type"] != "tree" and name not in expected)
        result.update(scope="Exact match of all repository leaf entries", unexpectedChanges=extra)
    if args.base is not None:
        base = read_tree(args.base)
        # The SHA of an ancestor directory changes for every legitimate child edit.
        # All other entries (including empty directories) must retain their identity.
        ancestors = {"/".join(name.split("/")[:i]) for name in expected
                     for i in range(1, len(name.split("/")))}
        unexpected = []
        for name in sorted((base.keys() | tree.keys()) - expected.keys()):
            prev, current = base.get(name), tree.get(name)
            if name in ancestors and current and current["type"] == "tree" and (not prev or prev["type"] == "tree"):
                continue
            if signature(prev) != signature(current):
                unexpected.append(name)
        result.update(scope="Manifest plus all changes relative to base", unexpectedChanges=unexpected)
    result["ok"] = not mismatches and not result.get("unexpectedChanges")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("manifest", help="stage contains ONLY approved regular static files")
    build.add_argument("stage", type=Path)
    build.add_argument("manifest", type=Path)
    build.add_argument("--prefix", default="", help="remote directory with no leading/trailing slash")
    check = commands.add_parser("compare", help="compare against GitHub recursive Git tree JSON")
    check.add_argument("manifest", type=Path)
    check.add_argument("tree", type=Path)
    scope = check.add_mutually_exclusive_group()
    scope.add_argument("--exact", action="store_true", help="require every repository leaf to match the manifest")
    scope.add_argument("--base", type=Path, help="full tree immediately before the release")
    args = parser.parse_args()
    try:
        result = manifest(args) if args.command == "manifest" else compare(args)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f"verify_release: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok", True) else 1


if __name__ == "__main__":
    sys.exit(main())
