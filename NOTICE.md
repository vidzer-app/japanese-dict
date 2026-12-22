# Attribution and modifications

## Sources

**JMdict.** This data uses the JMdict dictionary files. These files are the
property of the [Electronic Dictionary Research and Development Group](https://www.edrdg.org/)
(EDRDG), and are used in conformance with the Group's
[licence](https://www.edrdg.org/edrdg/licence.html) (CC BY-SA 4.0).
Project page: <https://www.edrdg.org/wiki/index.php/JMdict-EDICT_Dictionary_Project>.

**Tomoshi open data layer.** The packs are built from
[tomoshi-app/tomoshi-dict-data](https://github.com/tomoshi-app/tomoshi-dict-data),
the open data layer of the Tomoshi Japanese dictionary by Y1Z, licensed under
CC BY-SA 4.0. The Chinese gloss translations (Simplified and Traditional)
and the Chinese translations of JMdict sense notes are © Y1Z, derived from
JMdict with AI assistance and reviewed by a separate model; they have not
been verified by people one by one. The priority ranking is derived by Y1Z
from JMdict priority markers.

The upstream file each release was built from is attached to that release
unchanged, with its SHA-256, and the upstream version is recorded in the
`meta` table of every pack (`source`).

## Modifications

Relative to the upstream data (CC BY-SA 4.0 §3(a)(1)(B)), the packs in this
repository:

- keep only the `entries`, `forms`, `freq_rank`, `zh_defs` and
  `zh_defs_zhtw` tables, and drop every other table;
- convert the part-of-speech descriptions of each sense to JMdict entity
  codes (`v1`, `v5k`, `n`, …);
- store with each kanji form the kana readings that apply to it, and mark a
  kana form as common only when the word is usually written in kana;
- keep the English glosses and sense notes of each sense in one pack, and the
  Chinese glosses and sense notes in one pack per script; English glosses of
  a sense are joined with `; `, Chinese ones with `；`;
- drop the example sentence translations, JLPT levels, variant notes and all
  other fields of the entries;
- restructure the result into the SQLite layouts described in FORMAT.md and
  compress it with zstd.

The build script, [build.py](build.py), is the exact record of these steps.
