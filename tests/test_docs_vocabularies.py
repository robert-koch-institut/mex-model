import json
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, call

import pytest
import vocabularies
from docutils import nodes
from docutils.utils import new_document
from sphinx import addnodes
from vocabularies import (
    MExVocabulariesDirective,
    MExVocabularyListDirective,
    Vocabulary,
    _localized,
    load_scheme_usage,
    load_vocabularies,
    prune_toc,
    setup,
)

ITEM = "https://mex.rki.de/item"


def write_json(path: Path, data: Any) -> None:  # noqa: ANN401
    path.write_text(json.dumps(data), "utf-8")


@pytest.fixture
def vocabulary_dir(tmp_path: Path) -> Path:
    write_json(
        tmp_path / "concept-schemes.json",
        [
            {
                "identifier": f"{ITEM}/frequency",
                "label": "Frequency vocabulary",
                "description": {"de": "Häufigkeit", "en": "How often"},
            },
            {"identifier": f"{ITEM}/api-type", "label": "Endpoint vocabulary"},
        ],
    )
    write_json(
        tmp_path / "frequency.json",
        [
            {"identifier": f"{ITEM}/frequency-10", "inScheme": f"{ITEM}/frequency"},
            {"identifier": f"{ITEM}/frequency-2", "inScheme": f"{ITEM}/frequency"},
        ],
    )
    write_json(tmp_path / "api-type.json", [{"identifier": f"{ITEM}/api-type-1"}])
    write_json(
        tmp_path / "other-thing.json",
        [{"identifier": f"{ITEM}/other-1", "inScheme": f"{ITEM}/other"}],
    )
    write_json(tmp_path / "empty.json", [])
    return tmp_path


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ({"de": "Text", "en": "text"}, "text"),
        ({"de": "Text"}, "Text"),
        ({}, ""),
        ("plain", "plain"),
        (None, ""),
    ],
)
def test_localized(value: Any, expected: str) -> None:  # noqa: ANN401
    assert _localized(value) == expected


def test_load_vocabularies(vocabulary_dir: Path) -> None:
    loaded = load_vocabularies(vocabulary_dir)

    # vocabularies are sorted by title, empty vocabularies are skipped
    assert [vocabulary.title for vocabulary in loaded] == [
        "Endpoint vocabulary",
        "Frequency vocabulary",
        "Other thing vocabulary",
    ]
    endpoint, frequency, other = loaded
    # concepts are sorted by the numeric suffix of their identifier
    assert [concept["identifier"] for concept in frequency.concepts] == [
        f"{ITEM}/frequency-2",
        f"{ITEM}/frequency-10",
    ]
    assert frequency.description == "How often"
    # without inScheme, the scheme identifier is derived from the filename
    assert endpoint.scheme_identifier == endpoint.identifier == f"{ITEM}/api-type"
    assert endpoint.description == ""
    # a mismatching inScheme is kept, so both spellings can be linked
    assert other.identifiers == {f"{ITEM}/other-thing", f"{ITEM}/other"}


def test_load_scheme_usage_recursively(tmp_path: Path) -> None:
    entities_dir = tmp_path / "entities"
    entities_dir.mkdir()

    scheme = f"{ITEM}/license"

    write_json(
        entities_dir / "merged-distribution.json",
        {
            "title": "Merged Distribution",
            "properties": {
                "license": {
                    "anyOf": [
                        {
                            "$ref": "/mex/model/entities/concept",
                            "useScheme": scheme,
                        },
                        {"type": "null"},
                    ]
                },
                "anotherLicense": {"allOf": [{"useScheme": scheme}]},
            },
        },
    )

    write_json(
        entities_dir / "extracted-distribution.json",
        {
            "title": "Extracted Distribution",
            "properties": {
                "other": {"useScheme": f"{ITEM}/ignored"},
            },
        },
    )

    assert load_scheme_usage(entities_dir) == {
        scheme: ["Distribution"],
    }


def test_vocabulary_list_directive_run(
    vocabulary_dir: Path,
) -> None:
    entities_dir = vocabulary_dir.parent / "entities"
    entities_dir.mkdir()

    scheme = f"{ITEM}/frequency"

    write_json(
        entities_dir / "merged-resource.json",
        {
            "title": "Merged Resource",
            "properties": {
                "frequency": {
                    "anyOf": [
                        {"useScheme": scheme},
                        {"type": "null"},
                    ]
                }
            },
        },
    )

    directive = MagicMock()
    directive.arguments = ["../vocabularies"]
    directive.lineno = 7
    directive.columns = MExVocabularyListDirective.columns
    directive.column_widths = MExVocabularyListDirective.column_widths
    directive.env.relfn2path.return_value = (
        "vocabularies",
        str(vocabulary_dir),
    )
    directive._cell.side_effect = lambda text, **_: text

    MExVocabularyListDirective.run(directive)

    table_data = directive.state.build_table.call_args.args[0]
    header = table_data[1]
    rows = table_data[2]

    assert header == [["Vocabulary", "File", "Used by", "Concepts"]]
    assert [
        "Frequency vocabulary",
        "frequency",
        "Resource",
        "How often",
    ] in rows


def test_directive_run(monkeypatch: pytest.MonkeyPatch, vocabulary_dir: Path) -> None:
    logger = MagicMock()
    monkeypatch.setattr(vocabularies, "logger", logger)
    directive = MagicMock()
    directive.arguments = ["../vocabularies"]
    directive.env.relfn2path.return_value = ("vocabularies", str(vocabulary_dir))

    sections = MExVocabulariesDirective.run(directive)

    assert sections == [directive._section.return_value] * 3
    directive.env.note_dependency.assert_any_call(
        str(vocabulary_dir / "concept-schemes.json")
    )
    directive.env.note_dependency.assert_any_call(
        str(vocabulary_dir / "frequency.json")
    )
    # only the vocabulary with a mismatching inScheme is reported
    logger.warning.assert_called_once()
    assert logger.warning.call_args.args[1:] == (f"{ITEM}/other", "other-thing.json")


def make_vocabulary(**overrides: Any) -> Vocabulary:  # noqa: ANN401
    fields: dict[str, Any] = {
        "identifier": f"{ITEM}/frequency",
        "scheme_identifier": f"{ITEM}/frequency",
        "title": "Frequency vocabulary",
        "description": "How often",
        "concepts": [],
        "path": Path("frequency.json"),
    }
    return Vocabulary(**{**fields, **overrides})


@pytest.mark.parametrize("description", ["How often", ""])
def test_section(description: str) -> None:
    directive = MagicMock()
    directive._table.return_value = nodes.table()
    vocabulary = make_vocabulary(description=description)

    section = MExVocabulariesDirective._section(directive, vocabulary)

    assert section["names"] == ["frequency vocabulary"]
    assert section["classes"] == ["mex-vocabulary"]
    assert section[0].astext() == "Frequency vocabulary"
    assert [type(node) for node in section[1:]] == (
        [nodes.paragraph, nodes.table] if description else [nodes.table]
    )
    directive.state.document.note_implicit_target.assert_called_once_with(
        section, section
    )
    directive._register_label.assert_called_once_with(vocabulary, section)


def test_register_label() -> None:
    directive = MagicMock()
    directive.env.docname = "controlled-vocabularies"
    directive.env.domaindata = {"std": {"labels": {}, "anonlabels": {}}}
    section = nodes.section(ids=["frequency-vocabulary"])
    vocabulary = make_vocabulary(scheme_identifier=f"{ITEM}/Frequency-Scheme")

    MExVocabulariesDirective._register_label(directive, vocabulary, section)

    std = directive.env.domaindata["std"]
    target = ("controlled-vocabularies", "frequency-vocabulary")
    assert std["labels"] == {
        f"{ITEM}/frequency": (*target, "Frequency vocabulary"),
        f"{ITEM}/frequency-scheme": (*target, "Frequency vocabulary"),
    }
    assert std["anonlabels"] == {
        f"{ITEM}/frequency": target,
        f"{ITEM}/frequency-scheme": target,
    }


def test_table() -> None:
    directive = MagicMock()
    directive.columns = MExVocabulariesDirective.columns
    directive.column_widths = MExVocabulariesDirective.column_widths
    directive._cell.side_effect = lambda text, **_: text
    head_row, concept_row = nodes.row(), nodes.row()
    directive.state.build_table.return_value.findall.return_value = [
        head_row,
        concept_row,
    ]
    vocabulary = make_vocabulary(
        concepts=[
            {
                "identifier": f"{ITEM}/frequency-1",
                "prefLabel": {"en": "triennial"},
                "definition": {"en": "Every three years."},
                "exactMatch": ["http://example.org/a", "http://example.org/b"],
            }
        ]
    )

    table = MExVocabulariesDirective._table(directive, vocabulary)

    assert table == directive.state.build_table.return_value
    directive.state.build_table.assert_called_once_with(
        (
            [15, 25, 35, 25],
            [["Label", "Identifier", "Definition", "Exact match"]],
            [
                [
                    "triennial",
                    f"``{ITEM}/frequency-1``",
                    "Every three years.",
                    "http://example.org/a, http://example.org/b",
                ]
            ],
        ),
        directive.lineno,
    )
    directive._register_concept.assert_called_once_with(
        f"{ITEM}/frequency-1", concept_row
    )


def test_register_concept() -> None:
    directive = MagicMock()
    directive.env.docname = "controlled-vocabularies"
    directive.env.domaindata = {"std": {"labels": {}, "anonlabels": {}}}
    row = nodes.row()

    MExVocabulariesDirective._register_concept(directive, f"{ITEM}/frequency-1", row)

    assert row["ids"] == ["frequency-1"]
    name = f"{ITEM}/frequency-1"
    assert directive.env.domaindata["std"] == {
        "labels": {name: ("controlled-vocabularies", "frequency-1", name)},
        "anonlabels": {name: ("controlled-vocabularies", "frequency-1")},
    }


@pytest.mark.parametrize(
    ("text", "escape", "expected"),
    [
        ("a_b *c* `d` e|f \\g", True, "a\\_b \\*c\\* \\`d\\` e\\|f \\\\g"),
        ("``a_b``", False, "``a_b``"),
        ("line 1\nline 2", True, "line 1\nline 2"),
    ],
    ids=["escaped", "verbatim", "multiline"],
)
def test_cell(text: str, *, escape: bool, expected: str) -> None:
    directive = MagicMock()
    directive.lineno = 7
    directive.state.document.current_source = "controlled-vocabularies.md"

    rowspan, colspan, lineno, lines = MExVocabulariesDirective._cell(
        directive, text, escape=escape
    )

    assert (rowspan, colspan, lineno) == (0, 0, 7)
    assert "\n".join(lines) == expected
    assert lines.items == [("controlled-vocabularies.md", 7)] * len(lines)


def toc_entry(anchor: str, *children: nodes.Node) -> nodes.list_item:
    reference = nodes.reference("", anchor, anchorname=anchor)
    return nodes.list_item("", addnodes.compact_paragraph("", "", reference), *children)


def toc_texts(toc: nodes.Node) -> list[str]:
    return [node["anchorname"] for node in toc.findall(nodes.reference)]


def test_prune_toc() -> None:
    doctree = new_document("test")
    doctree += nodes.section(ids=["governance"])
    doctree += nodes.section(ids=["frequency-vocabulary"], classes=["mex-vocabulary"])
    doctree += nodes.section(classes=["mex-vocabulary"])  # without ids
    toc = nodes.bullet_list(
        "",
        toc_entry(
            "",
            nodes.bullet_list(
                "",
                toc_entry("#governance", nodes.bullet_list("", toc_entry("#how"))),
                toc_entry(
                    "#vocabulary-detail",
                    nodes.bullet_list(
                        "",
                        toc_entry("#frequency-vocabulary"),
                        nodes.list_item(),  # without reference
                    ),
                ),
            ),
        ),
    )
    app = MagicMock()
    app.env.docname = "controlled-vocabularies"
    app.env.tocs = {"controlled-vocabularies": toc}

    prune_toc(app, doctree)

    assert toc_texts(toc) == [
        "",
        "#governance",
        "#vocabulary-detail",
        "#frequency-vocabulary",
    ]
    governance = next(
        reference.parent.parent
        for reference in toc.findall(nodes.reference)
        if reference["anchorname"] == "#governance"
    )
    assert not list(governance.findall(nodes.bullet_list))


def test_prune_toc_without_toc() -> None:
    app = MagicMock()
    app.env.docname = "missing"
    app.env.tocs = {}

    prune_toc(app, new_document("test"))

    assert app.env.tocs == {}


def test_setup() -> None:
    app = MagicMock()

    assert setup(app) == {
        "parallel_read_safe": True,
        "parallel_write_safe": True,
        "version": "1.0",
    }
    assert app.add_directive.call_args_list == [
        call("mexvocabularies", MExVocabulariesDirective),
        call("mexvocabularylist", MExVocabularyListDirective),
    ]
    app.connect.assert_called_once_with("doctree-read", prune_toc, priority=600)
