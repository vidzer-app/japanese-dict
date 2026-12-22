# Pack formats

All packs are SQLite databases, compressed with zstd (level 19, with a
content checksum). Clients open them read-only. Every pack has a `meta`
table:

```sql
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID;
```

| Key | Value |
|---|---|
| `format` | Format version of this pack (`1`). A client refuses a format it does not know |
| `version` | Release version, e.g. `2026-11-16.1`. All packs of a release share it |
| `source` | Upstream repository and version, e.g. `tomoshi-app/tomoshi-dict-data v2026-11-16` |
| `license` | `CC BY-SA 4.0` |
| `language` | Gloss packs only: `en`, `zh-Hans` or `zh-Hant` |

## Manifest, generation 1

`manifest-1.json`, attached to every release:

```json
{
  "generation": 1,
  "version": "2026-11-16.1",
  "tag": "v2026-11-16.1",
  "upstream": "v2026-11-16",
  "upstreamExportedAt": "2026-11-15T16:14:59+0900",
  "packs": {
    "tokens": {
      "format": 1,
      "file": "tokens-1.sqlite.zst",
      "size": 11015487,
      "sha256": "…",
      "rawSize": 34340864,
      "rawSha256": "…"
    },
    "gloss-en": { "…": "…" },
    "gloss-zh-Hans": { "…": "…" },
    "gloss-zh-Hant": { "…": "…" }
  }
}
```

`size` and `sha256` are those of the compressed file, `rawSize` and
`rawSha256` those of the SQLite file after decompression. Files are
downloaded from `https://github.com/vidzer-app/japanese-dict/releases/download/<tag>/<file>`.

## Tokens pack, format 1

```sql
CREATE TABLE entries (id INTEGER PRIMARY KEY, pos TEXT NOT NULL, rank INTEGER);
CREATE TABLE forms (
  text TEXT NOT NULL,
  entry_id INTEGER NOT NULL,
  kana INTEGER NOT NULL,
  common INTEGER NOT NULL,
  reading TEXT
);
CREATE INDEX forms_text ON forms (text);
```

- `entries.id` is the JMdict entry sequence number.
- `entries.pos`: JMdict part-of-speech entity codes of each sense, senses
  separated by `;`, codes within a sense by `,` (`v1,vt;n`). A sense without
  part of speech is an empty string between the separators.
- `entries.rank`: the upstream `freq_rank`, or NULL. It is derived from
  JMdict priority markers: tiers by priority, sorted by reading within a
  tier. It is not a frequency ranking; use it only to break ties.
- `forms`: one row per written form (`kana = 0`) and per kana reading
  (`kana = 1`). `common = 1` when the form has a JMdict priority marker;
  for a kana form, only when the entry has no regular kanji form or one of
  its senses is marked "word usually written using kana alone". Search-only,
  rarely used, outdated and irregular kanji forms are not regular (the
  particle の is listed with the search-only forms 乃 and 之).
- `forms.reading`: for a kanji form, the kana readings that apply to it,
  joined with `|`, the usual one first (search-only readings are left out
  unless there is no other). NULL for kana forms.

## Gloss pack, format 1

```sql
CREATE TABLE senses (
  entry_id INTEGER NOT NULL,
  sense INTEGER NOT NULL,
  gloss TEXT NOT NULL,
  note TEXT,
  PRIMARY KEY (entry_id, sense)
) WITHOUT ROWID;
```

- `sense` is the 0-based index of the sense within the JMdict entry, the same
  order as `entries.pos` in the tokens pack.
- `gloss`: the glosses of the sense. English glosses are joined with `; `;
  the Chinese packs keep the upstream text, which separates glosses with `；`.
- `note`: the JMdict sense note (`s_inf`), in the pack's language, or NULL.
