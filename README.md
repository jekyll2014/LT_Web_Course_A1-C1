# Lithuanian course A1–C1 (our own textbook)

| Folder | What is in it |
|---|---|
| `plan/` | `units.txt` (72 units), `units_notes.md` (word growth, pass marks), `exceptions.csv` (special words E1–E9), `grammar_titles.txt` (grammar of each unit in one line: Lithuanian, Russian, English; second line in the contents and in the web course titles) |
| `A1/` `A2/` `B1/` `B2/` `C1/` | One folder per level, three subfolders each |
| `<level>/source/` | One bilingual source per unit: `u02.txt`, `cp1.txt` … Edit only these |
| `<level>/ru/`, `<level>/en/` | Built LT–RU and LT–EN editions, same file names. Do not edit by hand |
| `tools/` | `build.py`, `build_site.py` + `site_layout.py` + `site_tables.py` (the page with all tables) + `site_assets/` (book site; Noto fonts, SIL Open Font License), `check_plan.py`, `check_words.py` (u05 and later: vocabulary, recycling, stress; forms taught without a word line are in `plan/check_extra.tsv`, names in `plan/check_names.txt`), `check_keys.py` (answer keys against exercises), `stress.py`, `stats.py` (the numbers below) |
| `deploy/` | Server settings and `deploy.ps1` |

<!-- numbers -->
| Numbers | |
|---|---|
| Units with a bilingual source | 71 (and unit 1) |
| Checkpoints | 18 |
| New words, units 2 to 72 | 5,720 (and 40 in unit 1) |
| Exercises, units 2 to 72 | 1,141 |
| Numbered lines in them | 3,220 |
| Test questions | 1,420 |
| Audio texts on the site (one edition) | 331 |
| Input fields on the site (one edition) | 1,326 |
<!-- /numbers -->

Names: `u01`–`u72` are units, `cp1`–`cp18` are checkpoints, numbered through the whole course. Levels: A1 = u01–u16, cp1–cp4; A2 = u17–u32, cp5–cp8; B1 = u33–u48, cp9–cp12; B2 = u49–u64, cp13–cp16; C1 = u65–u72, cp17–cp18. All written. `build.py` picks the folder from the number.
Exception: unit 1 has no bilingual source. Edit `A1/ru/u01.md` and `A1/en/u01.md` directly and keep the Lithuanian identical.

Build: `python tools/build.py u05 cp2` (no names = all). The source format is checked first by `tools/course_format.py` (also the parser for the online course): a unit with an error is named with its line and not written. Tests: `python -m pytest tests`.
Book site: `python -X utf8 tools/build_site.py` writes `site/`: one static page per unit in `site/ru` and `site/en`, contents, `tables.html` (collected from the units, list in `tools/site_tables.py`), search, sitemap. `site/` is replaced only when all pages are written. The public address is `BASE` in that script. Styles, script and fonts: `tools/site_assets/`. Never edit `site/` by hand.

Tables: persons (aš, tu, jis…) and cases go in rows, word forms or types (tense, verb, gender, number) in columns; a table that turns one form into another (Один → Много) has one word type per row. Endings table first, then examples. Topic titles: Lithuanian term first, then the official native term and everyday wording in brackets, then the question. Terms: every grammar name has one wording, kept in `tools/terms.py` (it also makes the list of terms on the tables page): Lithuanian first, the translation in brackets, then all questions, for example *Kilmininkas* (Родительный) **ko? kieno?** (кого? чего? чей?); persons and genders as **jis** (он, мужской род); no separate columns for the two languages, no abbreviations. `python -X utf8 tools/terms.py` lists table cells that differ.
Hosting: server settings in `deploy/nginx.conf`. Commit the sources, run `build_site.py`, commit `site/`. `powershell -File deploy\deploy.ps1` then checks that the book passes all checks and that `site/` is up to date; with `-Server user@host` it also copies the site over ssh, keeps the version before it, and compares `version.txt`. Or copy the contents of `site/` to the web root by hand.
Mistake reports and usage: every exercise and every section has "Report a mistake"; the pages also send anonymous events (page opened, exercise checked, answers opened, unit finished). Both go to `/api/log` on the same site, which nginx passes to Elasticsearch (stream `logs-ltcourse-default`, settings in `deploy/elastic.json`). The address of Elasticsearch stays out of this public repository: on the server in the nginx settings, for the tools in `ELASTICSEARCH_URI`. `python -X utf8 tools/elastic.py setup` once, then `reports 30` lists the reports of 30 days with the source file to correct, `usage 30` the numbers; `reports 30 --json reports.json` writes the reports as JSON. In Kibana: `event : "report"`. A page opened from disk sends nothing and has no report buttons.
Version: `site/version.txt` and the foot of the contents page name the last commit that changed the book or its tools ("+" = built with changes that were not committed).
Checks: `python -X utf8 tools/check_all.py` (3 to 6 minutes) runs all of them on all units and returns 1 when it finds something that is not in `plan/accepted_reports.txt`. A new line is corrected in `source/`, or added with `--update`; in that list "open" means known but not judged yet, "fine" means looked at and no mistake. Each check also runs alone, with its full report: `check_keys.py`, `check_words.py u21 cp6`, `terms.py`, `course_format.py`. All read the dictionary named in `tools/paths.py`; another file: the environment variable `LT_LOOKUP_DB`. `python -X utf8 tools/check_stress.py` compares the stress marks of the word lists with the dictionary (`tutor_model/lookup.sqlite`): what differs is decided by a person, either corrected in `source/` or written with the reason to `plan/stress_accepted.tsv`; `plan/stress_report.tsv` has every form that the dictionary does not confirm. `python -X utf8 tools/check_answers.py` (1.5 minutes) checks 2,600 answers with the form tables and the grammar checker of `tutor_model`: forms of the given word, choices, corrected mistakes, word order; what it reports is corrected in `source/` or written with the reason to `plan/answers_accepted.tsv`. `check_grammar.py` runs the same checker on every other Lithuanian sentence of the book. It does not see every mistake: "missed" in the report says nothing about the key.
