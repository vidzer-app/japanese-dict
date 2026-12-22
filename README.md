# Japanese dictionary packs for Vidzer

Dictionary data for the Japanese study mode of [Vidzer](https://github.com/vidzer-app):
looking up words in Japanese subtitles (word segmentation, deinflection,
readings and glosses). The packs are cut from the open data layer of the
Tomoshi Japanese dictionary,
[tomoshi-app/tomoshi-dict-data](https://github.com/tomoshi-app/tomoshi-dict-data),
which is derived from [JMdict](https://www.edrdg.org/wiki/index.php/JMdict-EDICT_Dictionary_Project).

This repository holds the build script, the licence and the attribution. The
packs themselves are attached to each [release](../../releases).

## Packs

| Pack | Contents |
|---|---|
| `tokens-1.sqlite.zst` | Every written form and kana reading → JMdict entry, the part of speech of each sense, readings that apply to each kanji form, a priority rank. Used to split a subtitle line into words and to find the dictionary form of an inflected word |
| `gloss-en-1.sqlite.zst` | English glosses of every sense (JMdict) |
| `gloss-zh-Hans-1.sqlite.zst` | Simplified Chinese glosses of every sense |
| `gloss-zh-Hant-1.sqlite.zst` | Traditional Chinese glosses of every sense |
| `manifest-1.json` | Version, and file name, size and SHA-256 of every pack (compressed and raw) |
| `tomoshi-dict-open.db.zst` | The upstream file the release was built from, unchanged, with its SHA-256 |

Each pack is a plain SQLite database compressed with zstd. The table layouts
are in [FORMAT.md](FORMAT.md). A client needs the tokens pack and one gloss
pack. The latest manifest is always at
`https://github.com/vidzer-app/japanese-dict/releases/latest/download/manifest-1.json`;
the `1` is the format generation and changes only with an incompatible change
of a pack format.

## Updates

A [workflow](.github/workflows/build.yml) runs every month: when upstream has
a release that has not been built yet, it downloads it, checks its SHA-256,
builds and verifies the packs and publishes a release. Releases are named
after the upstream version plus a build number (`2026-11-16.1`).

To build locally (Python 3.10 or later and the `zstd` command):

```sh
python3 build.py plan                     # what would be built
python3 build.py build tomoshi-dict-open.db.zst out \
  --upstream-tag v2026-11-16 --version 2026-11-16.1
python3 build.py verify out
```

## Licence

The dictionary packs are licensed under the
[Creative Commons Attribution-ShareAlike 4.0 International](LICENSE) licence
(CC BY-SA 4.0), the licence of the data they are derived from. See
[NOTICE.md](NOTICE.md) for attribution and the list of modifications. The
build script is under the [MIT licence](LICENSE-MIT).

Part of the Chinese glosses were generated with AI assistance and reviewed by
another model; they have not been checked by people one by one and may
contain errors.

"Tomoshi" is a brand identifier of the Tomoshi project and is used here only
to credit the source. This repository and Vidzer are not affiliated with or
endorsed by Tomoshi.
