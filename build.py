#!/usr/bin/env python3
"""Build Vidzer's Japanese dictionary packs from the Tomoshi open data layer.

Usage (Python 3.10+, standard library only, plus the `zstd` command):

    python3 build.py plan [--force]
        Decide whether a new release is needed: compares the latest upstream
        release of tomoshi-app/tomoshi-dict-data with the upstream recorded in
        our latest release. Prints KEY=VALUE lines (for $GITHUB_OUTPUT).

    python3 build.py build UPSTREAM_DB_ZST OUT_DIR --upstream-tag TAG --version VERSION
        Decompress the upstream database, cut the tokenizer pack and the three
        gloss packs, compress them with zstd and write manifest-1.json.

    python3 build.py verify OUT_DIR
        Re-read every pack in OUT_DIR, check the hashes and sizes in the
        manifest and run a few sanity lookups.

The formats of the packs are documented in FORMAT.md.
"""

import argparse
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import urllib.request

UPSTREAM_REPO = "tomoshi-app/tomoshi-dict-data"
UPSTREAM_ASSET = "tomoshi-dict-open.db.zst"
OUR_REPO = os.environ.get("GITHUB_REPOSITORY", "vidzer-app/japanese-dict")

# Generation of the manifest. Clients fetch manifest-<generation>.json from the
# latest release; a breaking change of any pack format gets a new generation.
MANIFEST_GENERATION = 1
TOKENS_FORMAT = 1
GLOSS_FORMAT = 1

# Gloss languages: pack name suffix -> how to read the glosses.
GLOSS_LANGUAGES = ("en", "zh-Hans", "zh-Hant")

# JMdict part-of-speech descriptions (as written in the upstream JSON) -> the
# JMdict entity codes stored in the tokenizer pack.
POS = {
    "noun (common) (futsuumeishi)": "n",
    "noun or participle which takes the aux. verb suru": "vs",
    "expressions (phrases, clauses, etc.)": "exp",
    "transitive verb": "vt",
    "intransitive verb": "vi",
    "nouns which may take the genitive case particle 'no'": "adj-no",
    "adjectival nouns or quasi-adjectives (keiyodoshi)": "adj-na",
    "Ichidan verb": "v1",
    "adverb (fukushi)": "adv",
    "Godan verb with 'ru' ending": "v5r",
    "Godan verb with 'su' ending": "v5s",
    "adjective (keiyoushi)": "adj-i",
    "adverb taking the 'to' particle": "adv-to",
    "Godan verb with 'ku' ending": "v5k",
    "noun or verb acting prenominally": "adj-f",
    "Godan verb with 'u' ending": "v5u",
    "Godan verb with 'mu' ending": "v5m",
    "noun, used as a suffix": "n-suf",
    "interjection (kandoushi)": "int",
    "suffix": "suf",
    "'taru' adjective": "adj-t",
    "suru verb - special class": "vs-s",
    "Godan verb with 'tsu' ending": "v5t",
    "pronoun": "pn",
    "prefix": "pref",
    "suru verb - included": "vs-i",
    "particle": "prt",
    "counter": "ctr",
    "conjunction": "conj",
    "Godan verb with 'gu' ending": "v5g",
    "pre-noun adjectival (rentaishi)": "adj-pn",
    "noun, used as a prefix": "n-pref",
    "auxiliary verb": "aux-v",
    "Godan verb with 'bu' ending": "v5b",
    "Ichidan verb - zuru verb (alternative form of -jiru verbs)": "vz",
    "adjective (keiyoushi) - yoi/ii class": "adj-ix",
    "numeric": "num",
    "Godan verb with 'ru' ending (irregular verb)": "v5r-i",
    "su verb - precursor to the modern suru": "vs-c",
    "Godan verb - Iku/Yuku special class": "v5k-s",
    "auxiliary": "aux",
    "Kuru verb - special class": "vk",
    "Yodan verb with 'ru' ending (archaic)": "v4r",
    "Nidan verb (lower class) with 'mu' ending (archaic)": "v2m-s",
    "'ku' adjective (archaic)": "adj-ku",
    "archaic/formal form of na-adjective": "adj-nari",
    "unclassified": "unc",
    "Yodan verb with 'ku' ending (archaic)": "v4k",
    "Nidan verb (lower class) with 'ru' ending (archaic)": "v2r-s",
    "copula": "cop",
    "Nidan verb (lower class) with 'dzu' ending (archaic)": "v2d-s",
    "Godan verb with 'u' ending (special class)": "v5u-s",
    "Yodan verb with 'hu/fu' ending (archaic)": "v4h",
    "Yodan verb with 'su' ending (archaic)": "v4s",
    "irregular ru verb, plain form ends with -ri": "vr",
    "Godan verb with 'nu' ending": "v5n",
    "auxiliary adjective": "aux-adj",
    "'shiku' adjective (archaic)": "adj-shiku",
    "Nidan verb (lower class) with 'hu/fu' ending (archaic)": "v2h-s",
    "Godan verb - -aru special class": "v5aru",
    "Nidan verb (lower class) with 'yu' ending (archaic)": "v2y-s",
    "Yodan verb with 'tsu' ending (archaic)": "v4t",
    "Nidan verb (lower class) with 'ku' ending (archaic)": "v2k-s",
    "Ichidan verb - kureru special class": "v1-s",
    "Nidan verb (lower class) with 'tsu' ending (archaic)": "v2t-s",
    "Nidan verb with 'u' ending (archaic)": "v2a-s",
    "Nidan verb (lower class) with 'su' ending (archaic)": "v2s-s",
    "Nidan verb (lower class) with 'nu' ending (archaic)": "v2n-s",
    "irregular nu verb": "vn",
    "Nidan verb (upper class) with 'yu' ending (archaic)": "v2y-k",
    "Nidan verb (lower class) with 'gu' ending (archaic)": "v2g-s",
    "Nidan verb (upper class) with 'tsu' ending (archaic)": "v2t-k",
    "Nidan verb (upper class) with 'gu' ending (archaic)": "v2g-k",
    "Yodan verb with 'mu' ending (archaic)": "v4m",
    "Nidan verb (upper class) with 'bu' ending (archaic)": "v2b-k",
    "Yodan verb with 'gu' ending (archaic)": "v4g",
    "Yodan verb with 'bu' ending (archaic)": "v4b",
    "Nidan verb (upper class) with 'ru' ending (archaic)": "v2r-k",
    "Nidan verb (upper class) with 'hu/fu' ending (archaic)": "v2h-k",
    "verb unspecified": "v-unspec",
    "Nidan verb (upper class) with 'ku' ending (archaic)": "v2k-k",
    "Nidan verb (lower class) with 'zu' ending (archaic)": "v2z-s",
    "Nidan verb (lower class) with 'u' ending and 'we' conjugation (archaic)": "v2w-s",
}


# ---------------------------------------------------------------- GitHub API


def _api(path):
    request = urllib.request.Request(
        f"https://api.github.com/{path}",
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "japanese-dict-build",
            **(
                {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"}
                if os.environ.get("GITHUB_TOKEN")
                else {}
            ),
        },
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def latest_upstream():
    release = _api(f"repos/{UPSTREAM_REPO}/releases/latest")
    for asset in release["assets"]:
        if asset["name"] == UPSTREAM_ASSET:
            digest = asset.get("digest") or ""
            if not digest.startswith("sha256:"):
                sys.exit(f"upstream asset has no sha256 digest: {digest!r}")
            return release["tag_name"], digest[len("sha256:"):]
    sys.exit(f"upstream release {release['tag_name']} has no {UPSTREAM_ASSET}")


def our_releases():
    return _api(f"repos/{OUR_REPO}/releases?per_page=100")


def plan(force):
    tag, sha256 = latest_upstream()
    # Both end up in shell commands and release names: accept only the shapes
    # we expect from upstream.
    if not re.fullmatch(r"v?[0-9][0-9A-Za-z.-]{0,40}", tag):
        sys.exit(f"unexpected upstream tag: {tag!r}")
    if not re.fullmatch(r"[0-9a-f]{64}", sha256):
        sys.exit(f"unexpected upstream digest: {sha256!r}")
    base = tag[1:] if tag.startswith("v") else tag
    same_upstream = []
    for release in our_releases():
        match = re.fullmatch(r"v(.+)\.(\d+)", release["tag_name"])
        if match and match.group(1) == base:
            same_upstream.append(int(match.group(2)))
    build = force or not same_upstream
    revision = max(same_upstream, default=0) + 1
    version = f"{base}.{revision}"
    print(f"build={'true' if build else 'false'}")
    print(f"upstream_tag={tag}")
    print(f"upstream_sha256={sha256}")
    print(f"version={version}")
    print(f"tag=v{version}")


# ---------------------------------------------------------------- building


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        for chunk in iter(lambda: file.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _new_db(path, schema):
    if os.path.exists(path):
        os.remove(path)
    db = sqlite3.connect(path)
    db.executescript("PRAGMA journal_mode = OFF; PRAGMA page_size = 4096;" + schema)
    return db


def _finish(db, meta):
    db.executemany("INSERT INTO meta VALUES (?, ?)", sorted(meta.items()))
    db.commit()
    db.execute("VACUUM")
    db.close()


TOKENS_SCHEMA = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE entries (id INTEGER PRIMARY KEY, pos TEXT NOT NULL, rank INTEGER);
CREATE TABLE forms (
  text TEXT NOT NULL,
  entry_id INTEGER NOT NULL,
  kana INTEGER NOT NULL,
  common INTEGER NOT NULL,
  reading TEXT
);
"""

GLOSS_SCHEMA = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE senses (
  entry_id INTEGER NOT NULL,
  sense INTEGER NOT NULL,
  gloss TEXT NOT NULL,
  note TEXT,
  PRIMARY KEY (entry_id, sense)
) WITHOUT ROWID;
"""


# Kanji forms that don't make a word "written in kanji" (JMdict ke_inf).
IRREGULAR_KANJI = {
    "search-only kanji form",
    "rarely used kanji form",
    "word containing out-dated kanji or kanji usage",
    "word containing irregular kanji usage",
    "irregular okurigana usage",
}


def build_tokens(upstream, path, meta):
    db = _new_db(path, TOKENS_SCHEMA)
    ranks = {int(k): v for k, v in upstream.execute("SELECT entry_id, rank FROM freq_rank")}
    missing = set()
    entries = []
    forms = []
    for entry_id, data in upstream.execute(
        "SELECT id, data FROM entries ORDER BY CAST(id AS INTEGER)"
    ):
        entry = json.loads(data)
        eid = int(entry_id)
        senses = []
        for sense in entry["senses"]:
            codes = []
            for description in sense["pos"]:
                code = POS.get(description)
                if code is None:
                    missing.add(description)
                    continue
                codes.append(code)
            senses.append(",".join(codes))
        entries.append((eid, ";".join(senses), ranks.get(eid)))
        for kanji in entry["kanji"]:
            applicable = [
                kana
                for kana in entry["kana"]
                if not kana.get("restricted_to") or kanji["text"] in kana["restricted_to"]
            ]
            normal = [k for k in applicable if "search-only kana form" not in k["info"]]
            reading = "|".join(k["text"] for k in (normal or applicable)) or None
            forms.append((kanji["text"], eid, 0, 1 if kanji["priority"] else 0, reading))
        # A kana form counts as common only when it has a priority marker and
        # the word is really written in kana: the entry has no regular kanji
        # form, or one of its senses is marked "usually written using kana
        # alone". Otherwise the reading of a kanji word (しそう for 思想) would
        # outrank the right split of 美味しそう. Search-only, rare, outdated and
        # irregular kanji forms don't count: the particle の is listed with the
        # search-only forms 乃 and 之 and must not lose to 野 (の, "field").
        usually_kana = not any(
            not IRREGULAR_KANJI.intersection(kanji["info"]) for kanji in entry["kanji"]
        ) or any(
            "word usually written using kana alone" in sense["misc"]
            for sense in entry["senses"]
        )
        for kana in entry["kana"]:
            common = 1 if kana["priority"] and usually_kana else 0
            forms.append((kana["text"], eid, 1, common, None))
    if missing:
        sys.exit(f"unknown part-of-speech descriptions: {sorted(missing)}")
    db.executemany("INSERT INTO entries VALUES (?, ?, ?)", entries)
    db.executemany("INSERT INTO forms VALUES (?, ?, ?, ?, ?)", forms)
    db.execute("CREATE INDEX forms_text ON forms (text)")
    _finish(db, {**meta, "format": str(TOKENS_FORMAT)})
    return {"entries": len(entries), "forms": len(forms)}


def _english_senses(upstream):
    for entry_id, data in upstream.execute(
        "SELECT id, data FROM entries ORDER BY CAST(id AS INTEGER)"
    ):
        for index, sense in enumerate(json.loads(data)["senses"]):
            glosses = [g["text"] for g in sense["glosses"] if g["lang"] == "eng"]
            yield int(entry_id), index, "; ".join(glosses), sense.get("notes") or None


def _chinese_senses(upstream, table):
    for entry_id, data in upstream.execute(
        f"SELECT entry_id, data FROM {table} ORDER BY CAST(entry_id AS INTEGER)"
    ):
        senses = json.loads(data)["senses"]
        for key in sorted(senses, key=int):
            sense = senses[key]
            glosses = [g["text"] for g in sense.get("glosses") or []]
            # Examples are dropped: the Japanese sentences they translate are
            # not in the open data, so they are of no use on their own.
            yield int(entry_id), int(key), "；".join(glosses), sense.get("notes") or None


def build_gloss(upstream, language, path, meta):
    db = _new_db(path, GLOSS_SCHEMA)
    rows = {
        "en": lambda: _english_senses(upstream),
        "zh-Hans": lambda: _chinese_senses(upstream, "zh_defs"),
        "zh-Hant": lambda: _chinese_senses(upstream, "zh_defs_zhtw"),
    }[language]()
    rows = [row for row in rows if row[2]]
    db.executemany("INSERT INTO senses VALUES (?, ?, ?, ?)", rows)
    _finish(db, {**meta, "format": str(GLOSS_FORMAT), "language": language})
    return {"senses": len(rows)}


def _compress(path):
    target = path + ".zst"
    subprocess.run(
        ["zstd", "-19", "-q", "-f", "--no-progress", path, "-o", target], check=True
    )
    return target


def build(upstream_zst, out_dir, upstream_tag, version):
    os.makedirs(out_dir, exist_ok=True)
    with tempfile.TemporaryDirectory() as work:
        upstream_path = os.path.join(work, "upstream.db")
        subprocess.run(
            ["zstd", "-d", "-q", "-f", upstream_zst, "-o", upstream_path], check=True
        )
        upstream = sqlite3.connect(f"file:{upstream_path}?mode=ro", uri=True)
        upstream_meta = dict(upstream.execute("SELECT key, value FROM meta"))
        meta = {
            "version": version,
            "source": f"{UPSTREAM_REPO} {upstream_tag}",
            "license": "CC BY-SA 4.0",
        }
        packs = {}
        stats = {}

        def add(name, raw, counts):
            stats[name] = counts
            compressed = _compress(raw)
            packs[name] = {
                "format": TOKENS_FORMAT if name == "tokens" else GLOSS_FORMAT,
                "file": os.path.basename(compressed),
                "size": os.path.getsize(compressed),
                "sha256": _sha256(compressed),
                "rawSize": os.path.getsize(raw),
                "rawSha256": _sha256(raw),
            }
            os.remove(raw)

        raw = os.path.join(out_dir, f"tokens-{TOKENS_FORMAT}.sqlite")
        add("tokens", raw, build_tokens(upstream, raw, meta))
        for language in GLOSS_LANGUAGES:
            raw = os.path.join(out_dir, f"gloss-{language}-{GLOSS_FORMAT}.sqlite")
            add(f"gloss-{language}", raw, build_gloss(upstream, language, raw, meta))
        upstream.close()

    manifest = {
        "generation": MANIFEST_GENERATION,
        "version": version,
        "tag": f"v{version}",
        "upstream": upstream_tag,
        "upstreamExportedAt": upstream_meta.get("exported_at"),
        "packs": packs,
    }
    with open(os.path.join(out_dir, f"manifest-{MANIFEST_GENERATION}.json"), "w") as file:
        json.dump(manifest, file, ensure_ascii=False, indent=2)
        file.write("\n")
    with open(os.path.join(out_dir, "release-notes.md"), "w") as file:
        file.write(_release_notes(manifest, stats))
    print(json.dumps({"packs": packs, "stats": stats}, indent=2))


def _release_notes(manifest, stats):
    lines = [
        f"Dictionary packs built from [{UPSTREAM_REPO}](https://github.com/{UPSTREAM_REPO}) "
        f"`{manifest['upstream']}` (archived unchanged in this release as `{UPSTREAM_ASSET}`).",
        "",
        "| Pack | File | Compressed | Raw | Rows |",
        "|---|---|---|---|---|",
    ]
    for name, pack in manifest["packs"].items():
        rows = ", ".join(f"{v:,} {k}" for k, v in stats[name].items())
        lines.append(
            f"| {name} | `{pack['file']}` | {pack['size'] / 1e6:.1f} MB "
            f"| {pack['rawSize'] / 1e6:.1f} MB | {rows} |"
        )
    lines += [
        "",
        "SHA-256 of every pack is in `manifest-1.json`.",
        "",
        "Licensed under CC BY-SA 4.0. JMdict © Electronic Dictionary Research and "
        "Development Group (https://www.edrdg.org/), used in conformance with the "
        "Group's licence. Chinese glosses © Y1Z (Tomoshi), partly AI-generated. "
        "See NOTICE.md in the repository for attribution and the list of modifications.",
        "",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------- verifying


def verify(out_dir):
    with open(os.path.join(out_dir, f"manifest-{MANIFEST_GENERATION}.json")) as file:
        manifest = json.load(file)
    expected = {"tokens", *(f"gloss-{language}" for language in GLOSS_LANGUAGES)}
    if set(manifest["packs"]) != expected:
        sys.exit(f"unexpected packs: {sorted(manifest['packs'])}")
    with tempfile.TemporaryDirectory() as work:
        dbs = {}
        for name, pack in manifest["packs"].items():
            compressed = os.path.join(out_dir, pack["file"])
            if os.path.getsize(compressed) != pack["size"] or _sha256(compressed) != pack["sha256"]:
                sys.exit(f"{name}: compressed file does not match the manifest")
            raw = os.path.join(work, name + ".sqlite")
            subprocess.run(["zstd", "-d", "-q", "-f", compressed, "-o", raw], check=True)
            if os.path.getsize(raw) != pack["rawSize"] or _sha256(raw) != pack["rawSha256"]:
                sys.exit(f"{name}: decompressed file does not match the manifest")
            db = sqlite3.connect(f"file:{raw}?mode=ro", uri=True)
            meta = dict(db.execute("SELECT key, value FROM meta"))
            if meta.get("format") != str(pack["format"]) or meta.get("version") != manifest["version"]:
                sys.exit(f"{name}: meta does not match the manifest: {meta}")
            dbs[name] = db

        tokens = dbs["tokens"]
        rows = tokens.execute(
            "SELECT f.entry_id, f.reading, e.pos FROM forms f JOIN entries e ON e.id = f.entry_id "
            "WHERE f.text = '食べる' AND f.common = 1"
        ).fetchall()
        if not rows or not rows[0][1].startswith("たべる") or "v1" not in rows[0][2]:
            sys.exit(f"tokens: unexpected 食べる rows: {rows}")
        taberu = rows[0][0]
        # The particle の must be a common kana form (its kanji forms are
        # search-only), or it loses to 野 in the client's ranking.
        particle = tokens.execute(
            "SELECT count(*) FROM forms f JOIN entries e ON e.id = f.entry_id "
            "WHERE f.text = 'の' AND f.common = 1 AND e.pos LIKE 'prt%'"
        ).fetchone()[0]
        if particle != 1:
            sys.exit("tokens: the particle の is not a common kana form")
        if tokens.execute("SELECT count(*) FROM entries").fetchone()[0] < 200000:
            sys.exit("tokens: too few entries")
        for name, needle in (("gloss-en", "to eat"), ("gloss-zh-Hans", "吃"), ("gloss-zh-Hant", "吃")):
            db = dbs[name]
            if db.execute("SELECT value FROM meta WHERE key = 'language'").fetchone()[0] != name[6:]:
                sys.exit(f"{name}: wrong language in meta")
            gloss = db.execute(
                "SELECT gloss FROM senses WHERE entry_id = ? AND sense = 0", (taberu,)
            ).fetchone()
            if not gloss or needle not in gloss[0]:
                sys.exit(f"{name}: unexpected gloss for 食べる: {gloss}")
            count = db.execute("SELECT count(*) FROM senses").fetchone()[0]
            if count < 200000:
                sys.exit(f"{name}: too few senses")
        for db in dbs.values():
            db.close()
    print(f"verified {manifest['version']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    plan_parser = commands.add_parser("plan")
    plan_parser.add_argument("--force", action="store_true")
    build_parser = commands.add_parser("build")
    build_parser.add_argument("upstream")
    build_parser.add_argument("out")
    build_parser.add_argument("--upstream-tag", required=True)
    build_parser.add_argument("--version", required=True)
    verify_parser = commands.add_parser("verify")
    verify_parser.add_argument("out")
    args = parser.parse_args()
    if args.command == "plan":
        plan(args.force)
    elif args.command == "build":
        build(args.upstream, args.out, args.upstream_tag, args.version)
    else:
        verify(args.out)


if __name__ == "__main__":
    main()
