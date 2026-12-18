"""Build a private frontend from a compatible desktop archive or web dist."""
import argparse
import json
from pathlib import Path
import shutil
import struct
import tempfile

HERE = Path(__file__).resolve().parent


def extract(archive, out):
    # Read only the bundled web directory. Never unpack or run desktop code.
    with archive.open("rb") as stream:
        _, header_size, _, length = struct.unpack("<IIII", stream.read(16))
        node = json.loads(stream.read(length))
        for part in "apps/server/dist/client".split("/"):
            node = node["files"][part]

        def walk(entry, path):
            for name, child in entry["files"].items():
                if name in ("", ".", "..") or Path(name).name != name or "\\" in name:
                    raise ValueError("Unexpected archive path")
                target = path / name
                if "files" in child:
                    target.mkdir()
                    walk(child, target)
                else:
                    stream.seek(8 + header_size + int(child["offset"]))
                    data = stream.read(child["size"])
                    if len(data) != child["size"]:
                        raise ValueError("Incomplete archive")
                    target.write_bytes(data)
        walk(node, out)


def edit(path, before, after):
    source = path.read_text()
    if source.count(before) != 1:
        raise ValueError(f"Unsupported T3 bundle in {path.name}. No frontend installed.")
    path.write_text(source.replace(before, after))


def build(source, dest):
    if dest.exists() or dest.is_symlink():
        raise ValueError("Choose a new output directory")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        out = Path(tmp) / "web"
        out.mkdir(mode=0o700)
        if source.is_dir():
            if source.resolve() in out.resolve().parents:
                raise ValueError("Output must be outside the web dist")
            shutil.copytree(source, out, dirs_exist_ok=True)
        else:
            extract(source, out)
        # Pinned to the release's compiled React bindings. Refuse unknown chunks.
        assets = out / "assets"
        chat = assets / "ChatView-C6x--GEW.js"
        # ThreadDetailsCard's measured content is shared by the right rail and
        # the narrow-window popover. Attach to its own scoped thread reference.
        edit(chat, "const __vite__mapDeps=", """
import "./tinderbox.js";
function TbPanel({target}) {
  const shell = jd(target);
  const projection = cu(shell ? target : null)?.projection;
  const load = dc(cm.threadTranscript, {reportFailure:false});
  const ref = Z.useRef(null);
  Z.useLayoutEffect(() => {
    ref.current?.bindThread(target, projection?.turnItems, load);
  }, [target.environmentId, target.threadId, projection?.turnItems]);
  return (0,$.jsx)("tinderbox-panel", {ref});
}
const __vite__mapDeps=""")
        edit(chat, "(0,$.jsx)(`div`,{ref:F,children:H})",
             "(0,$.jsxs)(`div`,{ref:F,children:[H,(0,$.jsx)(TbPanel,{target:n},x)]})")
        edit(chat, "let V=e0,H=s(k),ee;t[23]!==F||t[24]!==H?",
             "let V=e0,H=s(k),ee;t[23]!==F||t[24]!==H||t[25]?.props?.children?.[1]?.key!==x?")
        skills = {p.parent.name for pattern in ("skills/*/SKILL.md", "plugins/tinderbox/skills/*/SKILL.md")
                  for p in HERE.parents[1].glob(pattern)}
        for group in json.loads((HERE.parents[1] / "upstream/sources.json").read_text())["skills"]:
            skills.update(s["name"] for s in group["skills"] if isinstance(s, dict))
        shutil.copyfile(HERE / "sidebar.mjs", assets / "tinderbox.js")
        shutil.copyfile(HERE / "activity.mjs", assets / "activity.js")
        edit(assets / "tinderbox.js", "./activity.mjs", "./activity.js")
        edit(assets / "tinderbox.js", "/*SKILLS*/", json.dumps(sorted(skills))[1:-1])
        if not (out / "index.html").is_file():
            raise ValueError("Missing web entry point")
        out.rename(dest)
    print(dest.resolve())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("dest", type=Path)
    args = parser.parse_args()
    build(args.source, args.dest)
