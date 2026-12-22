"""Check that no Steam ID or API key from the private data leaks into the repo or the built site.
(The datasets store IDs only, no player names; names are still checked if a dataset ever has them.)

Usage: python tools/privacy_scan.py   (run `npm run build` in web/ first so web/dist is scanned too)
Prints counts and file names only, never the values. Exits 1 if anything is found or web/dist is missing.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from hearsay.model import load  # noqa: E402

DATASETS = ["data/byu_sample.json", "data/own_network.json"]
SHORT = 4  # names shorter than this are reported for a human to judge, not failed on


def private_values() -> tuple[set[str], set[str]]:
    ids, names = set(), set()
    for f in DATASETS:
        data = load(ROOT / f)
        for p in data.players.values():
            ids.add(p.id)
            ids |= p.friends
            if p.name and p.name.strip():
                names.add(p.name.strip())
    return ids, names


def env_value(name: str) -> str:
    env = ROOT / ".env"
    for line in env.read_text(encoding="utf-8").splitlines() if env.exists() else []:
        k, sep, v = line.partition("=")
        if sep and k.strip() == name:
            return v.strip().strip("\"'")
    return ""


def files_to_scan() -> list[Path]:
    tracked = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout
    out = [ROOT / f for f in tracked.decode().split("\0") if f]
    dist = ROOT / "web" / "dist"
    out += [f for f in dist.rglob("*") if f.is_file()] if dist.exists() else []
    return [f for f in out if f.is_file()]


def scan(files: list[Path], ids: set[str], names: set[str], secrets: dict[str, str]) -> list[str]:
    """Returns problem lines (file and kind only). 17-digit runs are pulled out once and checked
    against the id set, so the scan stays fast with tens of thousands of ids."""
    problems = []
    for f in files:
        text = f.read_bytes().decode("utf-8", errors="ignore")
        rel = f.relative_to(ROOT) if f.is_relative_to(ROOT) else f
        hits = {m for m in re.findall(r"(?<!\d)\d{17}(?!\d)", text) if m in ids}
        if hits:
            problems.append(f"{rel}: {len(hits)} Steam ID(s)")
        low = text.lower()
        # shortcut: one substring test per name per file; fine for the few hundred names a crawl yields
        for n in names:
            if n.lower() in low:
                kind = "short name (judge by hand)" if len(n) < SHORT else "player name"
                problems.append(f"{rel}: {kind}")
        for label, value in secrets.items():
            if value and value in text:
                problems.append(f"{rel}: {label}")
    return problems


def main() -> int:
    if not (ROOT / "web" / "dist").is_dir():
        print("web/dist missing — built site not scanned")
        return 1
    ids, names = private_values()
    key = env_value("STEAM_API_KEY")
    files = files_to_scan()
    print(f"{len(ids)} ids, {len(files)} files; Steam key in .env: {'yes' if key else 'no'}")
    problems = scan(files, ids, names, {"Steam API key": key, "owner id": env_value("OWNER_STEAMID")})
    print("Steam key in scanned files:", "found" if any("API key" in p for p in problems) else "not found")
    for p in problems:
        print("FOUND", p)
    print("clean" if not problems else f"{len(problems)} problem(s)")
    return 1 if any("judge" not in p for p in problems) else 0


if __name__ == "__main__":
    sys.exit(main())
