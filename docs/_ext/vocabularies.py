"""Sphinx extension rendering the MEx vocabularies as tables.

The vocabularies are not JSON schemas but plain arrays of concepts, so they cannot be
rendered with the `jsonschema` directive that is used for entities and fields. This
module provides a `mexvocabularies` directive instead, which renders one section with
one concept table per vocabulary and registers the concept scheme identifiers and the
concept identifiers as labels, so that the `useScheme` properties and the examples of
the entities can link to them.

The vocabulary sections are also listed in the navigation sidebar: the toctree goes one
level deeper than the chapters' second-level headings, and `prune_toc` drops every
entry at that level except the vocabulary sections.
"""

import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar, cast

from docutils import nodes, statemachine
from docutils.nodes import fully_normalize_name as normalize_name
from sphinx.application import Sphinx
from sphinx.util import logging
from sphinx.util.docutils import SphinxDirective

if TYPE_CHECKING:
    from docutils.parsers.rst.states import Body

logger = logging.getLogger(__name__)

CONCEPT_SCHEMES_FILE = "concept-schemes.json"
ESCAPE_PATTERN = re.compile(r"([\\*`_|])")
ITEM_URL = "https://mex.rki.de/item/"
TITLE_SUFFIX = " vocabulary"
VOCABULARY_CLASS = "mex-vocabulary"
TOC_PRUNE_DEPTH = 3  # the page title is depth 1, its `##` headings are depth 2

Cell = tuple[int, int, int, statemachine.StringList]


@dataclass(frozen=True)
class Vocabulary:
    """A concept scheme together with the concepts that belong to it."""

    identifier: str
    scheme_identifier: str
    title: str
    description: str
    concepts: list[dict[str, Any]]
    path: Path

    @property
    def identifiers(self) -> set[str]:
        """Return all identifiers this vocabulary should be linkable by."""
        return {self.identifier, self.scheme_identifier}


def _localized(value: Any, language: str = "en") -> str:  # noqa: ANN401
    """Return the text of the given language from a possibly localized value.

    A list of localized values, like a concept's `definition`, is joined by spaces.
    """
    if isinstance(value, list):
        return " ".join(filter(None, (_localized(item, language) for item in value)))
    if isinstance(value, dict):
        return str(value.get(language) or next(iter(value.values()), ""))
    return str(value or "")


def _exact_matches(concept: dict[str, Any]) -> str:
    """Return the exactMatch values of a concept as a comma-separated string."""
    matches = concept.get("exactMatch") or []
    if isinstance(matches, str):
        matches = [matches]
    return ", ".join(str(match) for match in matches)


def _collect_use_schemes(node: Any) -> set[str]:  # noqa: ANN401
    """Collect all useScheme values recursively from a schema node."""
    schemes: set[str] = set()

    if isinstance(node, dict):
        scheme = node.get("useScheme")
        if isinstance(scheme, str):
            schemes.add(scheme)

        for value in node.values():
            schemes.update(_collect_use_schemes(value))

    elif isinstance(node, list):
        for value in node:
            schemes.update(_collect_use_schemes(value))

    return schemes


def load_scheme_usage(entities_dir: Path) -> dict[str, list[str]]:
    """Map each concept scheme identifier to the entities that use it."""
    usage: dict[str, set[str]] = {}

    for path in sorted(entities_dir.glob("merged-*.json")):
        schema = json.loads(path.read_text("utf-8"))
        title = str(schema.get("title") or path.stem)
        entity_name = title.removeprefix("Merged ")

        for scheme in _collect_use_schemes(schema):
            usage.setdefault(scheme, set()).add(entity_name)

    return {scheme: sorted(entity_names) for scheme, entity_names in usage.items()}


def _title_from_path(path: Path) -> str:
    """Derive a human-readable scheme title from a vocabulary filename."""
    return f"{path.stem.replace('-', ' ').capitalize()}{TITLE_SUFFIX}"


def _concept_sort_key(concept: dict[str, Any]) -> tuple[int, str]:
    """Sort concepts by the numeric suffix of their identifier."""
    identifier = str(concept.get("identifier", ""))
    suffix = identifier.rpartition("-")[2]
    return (int(suffix) if suffix.isdigit() else sys.maxsize, identifier)


def load_vocabularies(directory: Path) -> list[Vocabulary]:
    """Load all vocabularies of the given directory, sorted by title."""
    schemes = {
        str(scheme["identifier"]): scheme
        for scheme in json.loads((directory / CONCEPT_SCHEMES_FILE).read_text("utf-8"))
    }
    vocabularies = []
    for path in sorted(directory.glob("*.json")):
        if path.name == CONCEPT_SCHEMES_FILE:
            continue
        concepts = sorted(json.loads(path.read_text("utf-8")), key=_concept_sort_key)
        if not concepts:
            continue
        identifier = f"{ITEM_URL}{path.stem}"
        scheme_identifier = str(concepts[0].get("inScheme") or identifier)
        scheme = schemes.get(scheme_identifier) or schemes.get(identifier) or {}
        vocabularies.append(
            Vocabulary(
                identifier=identifier,
                scheme_identifier=scheme_identifier,
                title=str(scheme.get("label") or _title_from_path(path)),
                description=_localized(scheme.get("description")),
                concepts=concepts,
                path=path,
            )
        )
    return sorted(vocabularies, key=lambda vocabulary: vocabulary.title)


class MExVocabulariesDirective(SphinxDirective):
    """Render all vocabularies of a directory as a section with a table each."""

    required_arguments = 1
    has_content = False

    columns: ClassVar[list[str]] = ["Label", "Identifier", "Definition", "Exact match"]
    column_widths: ClassVar[list[int]] = [15, 25, 35, 25]

    def run(self) -> list[nodes.Node]:
        """Build one section with a concept table for each vocabulary."""
        directory = Path(self.env.relfn2path(self.arguments[0])[1])
        self.env.note_dependency(str(directory / CONCEPT_SCHEMES_FILE))
        sections: list[nodes.Node] = []
        for vocabulary in load_vocabularies(directory):
            self.env.note_dependency(str(vocabulary.path))
            if vocabulary.scheme_identifier != vocabulary.identifier:
                logger.warning(
                    "inScheme %s of %s does not match its filename, "
                    "registering both spellings",
                    vocabulary.scheme_identifier,
                    vocabulary.path.name,
                    location=(self.env.docname, self.lineno),
                )
            sections.append(self._section(vocabulary))
        return sections

    def _section(self, vocabulary: Vocabulary) -> nodes.section:
        """Build a section holding the description and table of one vocabulary."""
        section = nodes.section(classes=[VOCABULARY_CLASS])
        section["names"].append(normalize_name(vocabulary.title))
        section += nodes.title(vocabulary.title, "", nodes.Text(vocabulary.title))
        self.state.document.note_implicit_target(section, section)
        self._register_label(vocabulary, section)
        if vocabulary.description:
            section += nodes.paragraph(text=vocabulary.description)
        section += self._table(vocabulary)
        return section

    def _register_label(self, vocabulary: Vocabulary, section: nodes.section) -> None:
        """Register the scheme identifiers as labels, so `useScheme` can link here."""
        anchor = section["ids"][0]
        labels = self.env.domaindata["std"]["labels"]
        anonlabels = self.env.domaindata["std"]["anonlabels"]
        for identifier in vocabulary.identifiers:
            name = normalize_name(identifier)
            labels[name] = (self.env.docname, anchor, vocabulary.title)
            anonlabels[name] = (self.env.docname, anchor)

    def _table(self, vocabulary: Vocabulary) -> nodes.table:
        """Build a table listing all concepts of one vocabulary."""
        head = [[self._cell(column) for column in self.columns]]
        body = [
            [
                self._cell(_localized(concept.get("prefLabel"))),
                self._cell(f"``{concept['identifier']}``", escape=False),
                self._cell(_localized(concept.get("definition"))),
                self._cell(_exact_matches(concept)),
            ]
            for concept in vocabulary.concepts
        ]
        state = cast("Body", self.state)  # the table builder lives on the body state
        table = state.build_table((self.column_widths, head, body), self.lineno)
        rows = list(table.findall(nodes.row))[len(head) :]
        for concept, row in zip(vocabulary.concepts, rows, strict=True):
            self._register_concept(str(concept["identifier"]), row)
        return table

    def _register_concept(self, identifier: str, row: nodes.row) -> None:
        """Anchor a concept's table row and register its identifier as a label."""
        anchor = nodes.make_id(identifier.removeprefix(ITEM_URL))
        row["ids"].append(anchor)
        name = normalize_name(identifier)
        self.env.domaindata["std"]["labels"][name] = (
            self.env.docname,
            anchor,
            identifier,
        )
        self.env.domaindata["std"]["anonlabels"][name] = (self.env.docname, anchor)

    def _cell(self, text: str, *, escape: bool = True) -> Cell:
        """Convert a string into a cell as expected by the docutils table builder."""
        if escape:
            text = ESCAPE_PATTERN.sub(r"\\\1", text)
        lines = statemachine.string2lines(text)
        source = self.state.document.current_source or ""
        items = [(source, self.lineno)] * len(lines)
        return (0, 0, self.lineno, statemachine.StringList(lines, items=items))


class MExVocabularyListDirective(MExVocabulariesDirective):
    """Render an overview table of all concept schemes."""

    columns: ClassVar[list[str]] = [
        "Vocabulary",
        "File",
        "Used by",
        "Concepts",
    ]
    column_widths: ClassVar[list[int]] = [20, 20, 25, 35]

    def run(self) -> list[nodes.Node]:
        """Build a table of concept schemes and the entities that use them."""
        directory = Path(self.env.relfn2path(self.arguments[0])[1])
        schemes_path = directory / CONCEPT_SCHEMES_FILE
        self.env.note_dependency(str(schemes_path))

        entities_dir = directory.parent / "entities"
        entity_paths = sorted(entities_dir.glob("merged-*.json"))

        for path in entity_paths:
            self.env.note_dependency(str(path))

        schemes = json.loads(schemes_path.read_text("utf-8"))
        usage = load_scheme_usage(entities_dir)

        head = [[self._cell(column) for column in self.columns]]
        body = []

        for scheme in schemes:
            identifier = str(scheme.get("identifier", ""))
            file_name = identifier.removeprefix(ITEM_URL)
            label = _localized(scheme.get("label"))
            used_by = ", ".join(usage.get(identifier, [])) or "None"
            description = _localized(scheme.get("description"))

            body.append(
                [
                    self._cell(label),
                    self._cell(file_name),
                    self._cell(used_by),
                    self._cell(description),
                ]
            )

        state = cast("Body", self.state)
        table = state.build_table(
            (self.column_widths, head, body),
            self.lineno,
        )
        return [table]


def _toc_depth(node: nodes.Node) -> int:
    """Return how many bullet lists of a table of contents enclose a node."""
    depth = 0
    while node.parent is not None:
        node = node.parent
        depth += isinstance(node, nodes.bullet_list)
    return depth


def prune_toc(app: Sphinx, doctree: nodes.document) -> None:
    """Keep only vocabulary sections at the third level of a document's toc.

    Runs after Sphinx collected the toc, so the toctree's maxdepth can be raised to
    list the vocabularies in the sidebar without listing all other `###` headings.
    """
    toc = app.env.tocs.get(app.env.docname)
    if toc is None:
        return
    keep = {
        f"#{section['ids'][0]}"
        for section in doctree.findall(nodes.section)
        if VOCABULARY_CLASS in section["classes"] and section["ids"]
    }
    for item in list(toc.findall(nodes.list_item)):
        if _toc_depth(item) != TOC_PRUNE_DEPTH:
            continue
        reference = next(item.findall(nodes.reference), None)
        if reference is None or reference.get("anchorname") not in keep:
            item.parent.remove(item)
    for bullet_list in list(toc.findall(nodes.bullet_list)):
        if bullet_list.parent is not None and not bullet_list.children:
            bullet_list.parent.remove(bullet_list)


def setup(app: Sphinx) -> dict[str, Any]:
    """Register the vocabularies directives and the toc pruning."""
    app.add_directive("mexvocabularies", MExVocabulariesDirective)
    app.add_directive("mexvocabularylist", MExVocabularyListDirective)
    app.connect("doctree-read", prune_toc, priority=600)  # after the toc collector
    return {"parallel_read_safe": True, "parallel_write_safe": True, "version": "1.0"}
