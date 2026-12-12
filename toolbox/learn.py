"""learn.py - "learn this game" (OPT-007): the toolbox an AI gets to DRAFT a new game's pack by itself, from the game's
notes and its folders (and its live connector, when one is named), with every guessed line marked for a person to check.

It is read-only on purpose. The AI may read the game's notes (a folder the person names, and Lanes' board, dossier and
KNOWN.md files when Lanes is on this PC), find the game's folders (Steam libraries, and folders named like the game in
AppData and Documents\\My Games), list them and read small text files in them; it writes ONE thing: a draft pack in
<OPTIMIZER_DIR>/drafts/<name>/pack.json. Nothing is launched; no setting is changed.

The draft must say, for every top-level field, where it came from (`sources`: {"launch": "note: <id>", "exe":
"folder: <path>", "quit": "guess", ...}). A field whose source is "guess" (or that has no source) goes on the draft's
`unchecked` list by itself, so a person sees exactly what to check. A draft is listed in the window as a draft, with
how many lines wait for a check; a tour of a draft says so in its preflight.
"""
import glob
import json
import os
import re

from engine import pack as P
from engine import settings as C

READ_MAX = 64 * 1024              # learn_peek reads at most 64 KB of a text file
LINES_MAX = 400                   # learn_read gives at most 400 lines a call
NOTE_EXT = (".md", ".txt", ".json", ".ini", ".toml", ".cfg", ".conf", ".xml", ".yaml", ".yml", ".lua", ".ps1", ".bat")


class Refused(Exception):
    pass


def drafts_dir():
    return os.path.join(C.base_dir(), "drafts")


def _words(name):
    return [w for w in re.split(r"[^a-z0-9]+", name.lower()) if len(w) > 2 or w.isdigit()]


def _matches(folder_name, words):
    n = folder_name.lower()
    return bool(words) and all(w in n for w in words)


class Learner:
    def __init__(self, name, notes=None, project=None):
        self.name = C.slug(name)
        self.words = _words(name)
        self.notes_dir = os.path.abspath(notes) if notes else None
        self.project = project
        self.roots = []              # folders the AI may list and read in
        self._sources = None
        if self.notes_dir:
            self.roots.append(self.notes_dir)

    # ---- the notes -----------------------------------------------------------------------------------------------
    def _lanes_notes(self):
        """Lanes' notes for the project (only when Lanes is on this PC and a project is named)."""
        out = []
        root = C.conf("root")
        if not (self.project and root):
            return out
        root = os.path.expanduser(root)
        mem = os.path.join(root, "claude-memory")
        out += [p for p in [os.path.join(mem, "status", self.project + ".md"),
                            os.path.join(mem, "next", self.project + ".md")] if os.path.isfile(p)]
        repo = os.path.join(root, self.project)
        for sub in ("engine-research", "modding-notes"):
            out += sorted(glob.glob(os.path.join(repo, sub, "*.md")))[-40:]
        for d in glob.glob(os.path.join(root, "ai-game-control-profiles", "routes", "*")):
            if _matches(os.path.basename(d), self.words) and os.path.isfile(os.path.join(d, "KNOWN.md")):
                out.append(os.path.join(d, "KNOWN.md"))
        if os.path.isdir(repo) and repo not in self.roots:      # the game's own repo may be listed; the shared notes
            self.roots.append(repo)                              # are read only file by file (learn_read)
        return out

    def sources(self):
        if self._sources is None:
            found = []
            if self.notes_dir:
                for base, _, files in os.walk(self.notes_dir):
                    found += [os.path.join(base, f) for f in files if f.lower().endswith(NOTE_EXT)]
            found += self._lanes_notes()
            self._sources = [{"id": f"n{i + 1}", "path": p, "kb": round(os.path.getsize(p) / 1024, 1)}
                             for i, p in enumerate(sorted(set(found)))]
        return self._sources

    def learn_sources(self):
        s = self.sources()
        return {"sources": s, "say": f"{len(s)} note file(s) about {self.name}" + (
            "" if s else ": none found (name a notes folder with --notes, or a Lanes project with --project)")}

    def learn_read(self, id, start=1, lines=200):
        hit = next((s for s in self.sources() if s["id"] == id), None)
        if not hit:
            raise Refused(f"there is no note '{id}' (learn_sources lists them)")
        start, lines = max(1, int(start)), max(1, min(int(lines), LINES_MAX))
        with open(hit["path"], encoding="utf-8", errors="replace") as f:
            all_lines = f.read().splitlines()
        part = all_lines[start - 1:start - 1 + lines]
        return {"text": "\n".join(part), "lines": len(all_lines), "next": start + len(part)
                if start - 1 + lines < len(all_lines) else None,
                "say": f"{hit['path']}: lines {start} to {start + len(part) - 1} of {len(all_lines)}"}

    # ---- the game's folders --------------------------------------------------------------------------------------
    def learn_games(self):
        """Folders named like the game: in every Steam library, in AppData (Local and Roaming) and Documents\\My
        Games. Each becomes a place learn_list and learn_peek may look in."""
        found = []
        for lib in P._steam_libraries():
            common = os.path.join(lib, "steamapps", "common")
            if os.path.isdir(common):
                found += [os.path.join(common, d) for d in os.listdir(common) if _matches(d, self.words)]
        home = os.path.expanduser("~")
        for base in [os.environ.get("LOCALAPPDATA"), os.environ.get("APPDATA"),
                     os.path.join(home, "Documents", "My Games"), os.path.join(home, "Saved Games")]:
            if base and os.path.isdir(base):
                found += [os.path.join(base, d) for d in os.listdir(base)
                          if _matches(d, self.words) and os.path.isdir(os.path.join(base, d))]
        for f in found:
            if f not in self.roots:
                self.roots.append(f)
        return {"folders": found, "say": f"{len(found)} folder(s) named like '{' '.join(self.words)}'"}

    def _allowed(self, path):
        p = os.path.normcase(os.path.abspath(path))
        if not any(p == os.path.normcase(r) or p.startswith(os.path.normcase(r) + os.sep) for r in self.roots):
            raise Refused("that place is not one of the game's folders or notes (learn_games and learn_sources "
                          "list them)")
        return os.path.abspath(path)

    def learn_list(self, path):
        p = self._allowed(path)
        if not os.path.isdir(p):
            raise Refused("not a folder")
        rows = []
        for n in sorted(os.listdir(p))[:300]:
            f = os.path.join(p, n)
            rows.append(n + ("/" if os.path.isdir(f) else f"  ({os.path.getsize(f)} bytes)"))
        return {"entries": rows, "say": f"{len(rows)} entries in {p}"}

    def learn_peek(self, path):
        p = self._allowed(path)
        if not os.path.isfile(p):
            raise Refused("not a file")
        with open(p, "rb") as f:
            data = f.read(READ_MAX)
        if b"\x00" in data[:4096]:
            raise Refused("that is not a text file (only settings files, logs and notes are read)")
        text = data.decode("utf-8", "replace")
        return {"text": text, "say": f"{p}: {len(data)} bytes" + (" (the first 64 KB)" if len(data) == READ_MAX else "")}

    # ---- the format and the draft ---------------------------------------------------------------------------------
    def learn_template(self):
        """The pack format (every field in plain words), the kinds of setting, and a finished pack as an example."""
        example = os.path.join(P.PACKS_DIR, "silent-hill-2", "pack.json")
        with open(example, encoding="utf-8") as f:
            ex = f.read()
        from engine import knobs
        return {"format": P.__doc__, "kinds": knobs.__doc__, "example_pack": ex,
                "say": "the pack format, the setting kinds, and the Silent Hill 2 pack as a finished example"}

    def learn_draft(self, pack, sources):
        """Write the draft: every guessed field goes on its `unchecked` list; the pack check's problems are said."""
        if not isinstance(pack, dict):
            raise Refused("pack must be the pack as JSON (an object)")
        if not isinstance(sources, dict):
            raise Refused("sources must say, for each field, where it came from (note: <id>, folder: <path>, "
                          "connector: <tool>, or guess)")
        pack = dict(pack)
        pack["name"] = self.name
        pack["draft"] = True
        unchecked = list(pack.get("unchecked") or [])
        for field in sorted(set(pack) - {"name", "label", "notes", "draft", "unchecked", "sources"}):
            src = str(sources.get(field) or "guess")
            if src.lower().startswith("guess") and not any(u.startswith(field + ":") for u in unchecked):
                unchecked.append(f"{field}: a guess, not found in the game's notes or folders (check it)")
        if not unchecked:
            unchecked.append("the whole pack: drafted by an AI and not yet run (check it with one tour)")
        pack["unchecked"], pack["sources"] = unchecked, sources
        d = os.path.join(drafts_dir(), self.name)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "pack.json"), "w", encoding="utf-8") as f:
            json.dump(pack, f, indent=1)
        old = os.environ.get("OPTIMIZER_PACKS_DIR")
        os.environ["OPTIMIZER_PACKS_DIR"] = drafts_dir()
        try:
            problems = P.check(pack)
        finally:
            if old is None:
                os.environ.pop("OPTIMIZER_PACKS_DIR", None)
            else:
                os.environ["OPTIMIZER_PACKS_DIR"] = old
        return {"file": os.path.join(d, "pack.json"), "problems": problems, "unchecked": unchecked,
                "say": (f"draft written with {len(unchecked)} line(s) for a person to check"
                        + (f"; still missing: {'; '.join(problems)}" if problems else "; the pack is complete"))}

    def progress(self, doing=""):
        os.makedirs(os.path.join(C.base_dir(), "drafts"), exist_ok=True)
        with open(os.path.join(drafts_dir(), self.name + ".progress.json"), "w", encoding="utf-8") as f:
            json.dump({"game": self.name, "doing": doing}, f)
        return {"say": "noted"}


OBJ = {"type": "object", "properties": {}}
TOOLS = {
    "learn_sources": ("List the note files about this game (a notes folder the person named; Lanes' board, dossier and "
                      "KNOWN.md when Lanes is here), each with an id for learn_read.", OBJ),
    "learn_read": ("Read part of one note file by its id (at most 400 lines a call; 'next' says where to go on).",
                   {"type": "object", "properties": {"id": {"type": "string"}, "start": {"type": "integer"},
                                                     "lines": {"type": "integer"}}, "required": ["id"]}),
    "learn_games": ("Find the game's folders: in every Steam library, AppData and Documents\\My Games, named like the "
                    "game. Only these (and the notes) may be listed and read.", OBJ),
    "learn_list": ("List one of the game's folders (names and sizes).",
                   {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}),
    "learn_peek": ("Read a small text file in one of the game's folders (a settings file, a log): at most 64 KB, text "
                   "only.", {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}),
    "learn_template": ("The pack format in plain words, the kinds of setting, and a finished pack as an example.", OBJ),
    "learn_draft": ("Write the draft pack. `pack`: the pack as JSON; `sources`: for each field, where it came from "
                    "('note: n3', 'folder: <path>', 'connector: <tool>', or 'guess'). Every guess goes on the draft's "
                    "list of lines for a person to check. Call it again to improve the draft.",
                    {"type": "object", "properties": {"pack": {"type": "object"}, "sources": {"type": "object"}},
                     "required": ["pack", "sources"]}),
    "progress": ("Tell the window what you are doing, in a few plain words.",
                 {"type": "object", "properties": {"doing": {"type": "string"}}}),
}


def call(learner, name, args):
    if name not in TOOLS:
        return {"say": f"there is no tool '{name}'"}, True
    try:
        return getattr(learner, name)(**(args or {})), False
    except Refused as e:
        return {"say": str(e), "refused": True}, True
    except (OSError, ValueError, TypeError, SystemExit) as e:
        return {"say": f"{name}: {e}"}, True
