"""Standalone schema-correctness checks for mex-model.

Run directly (`uv run python scripts/check_schemas.py`) or via the
`schema-checks` pre-commit hook. The same `find_*_violations` functions are
imported by the test suite for both real-data regression tests and
fixture-based self-tests.
"""

import json
import re
import sys
from collections.abc import Iterable, Iterator, Mapping
from importlib.resources import files
from typing import Any
from urllib.parse import urlparse

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError

from mex.model import (
    EXTRACTED_MODEL_JSON_BY_NAME,
    FIELD_JSON_BY_NAME,
    I18N_PO_DATA_BY_LANGUAGE,
    MERGED_MODEL_JSON_BY_NAME,
    VOCABULARY_JSON_BY_NAME,
)

EXCLUDED_PROVENANCE_FIELDS = frozenset(
    {"hadPrimarySource", "identifierInPrimarySource", "stableTargetId"}
)
ANNOTATION_URI_KEYS = ("closeMatch", "exactMatch", "sameAs", "subPropertyOf")
MSGID_PATTERN = re.compile(r'^msgid "((?:[^"\\]|\\.)*)"')
MSGCTXT_PATTERN = re.compile(r'^msgctxt "((?:[^"\\]|\\.)*)"')
MSGID_PLURAL_PATTERN = re.compile(r'^msgid_plural "((?:[^"\\]|\\.)*)"')
MSGSTR_PATTERN = re.compile(r'^msgstr(?:\[\d+\])? "((?:[^"\\]|\\.)*)"')
CONTINUATION_PATTERN = re.compile(r'^"((?:[^"\\]|\\.)*)"')


def _iter_use_scheme_nodes(node: object) -> Iterator[dict[str, Any]]:
    """Yield every dict with a `useScheme` key found anywhere in a json structure."""
    if isinstance(node, dict):
        if "useScheme" in node:
            yield node
        for value in node.values():
            yield from _iter_use_scheme_nodes(value)
    elif isinstance(node, list):
        for item in node:
            yield from _iter_use_scheme_nodes(item)


def _iter_refs(node: object) -> Iterator[str]:
    """Yield all `$ref` values found anywhere in a json structure."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "$ref":
                yield str(value)
            else:
                yield from _iter_refs(value)
    elif isinstance(node, list):
        for item in node:
            yield from _iter_refs(item)


def _find_array_shape_violations(
    entity_name: str, name: str, definition: dict[str, Any], required: set[str]
) -> list[str]:
    """Check a single array property's minItems/required/default shape."""
    violations = []
    has_min_items = "minItems" in definition
    has_default = "default" in definition
    if has_min_items and name not in required:
        violations.append(f"{entity_name}.{name}: has minItems but is not in required")
    if has_min_items and has_default:
        violations.append(f"{entity_name}.{name}: has minItems but also has a default")
    if not has_min_items and name in required:
        violations.append(f"{entity_name}.{name}: is required but has no minItems")
    if not has_min_items and not has_default:
        violations.append(f"{entity_name}.{name}: optional array is missing a default")
    return violations


def _find_optional_scalar_violations(
    entity_name: str, name: str, definition: dict[str, Any]
) -> list[str]:
    """Check a single optional scalar property's anyOf-null/default shape."""
    violations = []
    any_of = definition.get("anyOf", [])
    has_null_option = any(
        isinstance(option, dict) and option.get("type") == "null" for option in any_of
    )
    if not has_null_option:
        violations.append(
            f"{entity_name}.{name}: optional scalar is missing anyOf null"
        )
    if definition.get("default", "__MISSING__") is not None:
        violations.append(f"{entity_name}.{name}: optional scalar default is not null")
    return violations


def find_field_validation_violations(
    entity_name: str, schema: dict[str, Any]
) -> list[str]:
    """Check required/array/optional field shape consistency for one schema."""
    properties = schema.get("properties", {})
    required = set(schema.get("required", []))
    violations = [
        f"{entity_name}.{name}: listed in required but missing from properties"
        for name in sorted(required)
        if name not in properties
    ]
    for name, definition in sorted(properties.items()):
        if definition.get("type") == "array":
            violations += _find_array_shape_violations(
                entity_name, name, definition, required
            )
        elif name not in required:
            violations += _find_optional_scalar_violations(
                entity_name, name, definition
            )
    return violations


SUPERSEDED_GATE_IF = {"properties": {"supersededBy": {"type": "null"}}}
SUPERSEDED_GATE_EXCLUDED_FIELDS = frozenset({"identifier", "supersededBy"})


def find_superseded_gate_violations(
    entity_name: str, schema: dict[str, Any]
) -> list[str]:
    """Check a merged schema's supersededBy if/then/else gate.

    Active items (`supersededBy` is null) must populate the gated fields
    listed in `then`, while superseded items must leave every field except
    `identifier` and `supersededBy` at its default, as pinned in `else`.
    """
    properties = schema.get("properties", {})
    if schema.get("required") != ["identifier"]:
        return [f"{entity_name}: top-level required must only list identifier"]
    gates = schema.get("allOf", [])
    if len(gates) != 1 or gates[0].get("if") != SUPERSEDED_GATE_IF:
        return [f"{entity_name}: missing supersededBy gate in allOf"]
    then = gates[0].get("then", {})
    then_properties = then.get("properties", {})
    then_required = set(then.get("required", []))
    else_properties = gates[0].get("else", {}).get("properties", {})
    violations = []
    if then_required != set(then_properties):
        violations.append(
            f"{entity_name}: gate then.required does not match then.properties"
        )
    gateable = set(properties) - SUPERSEDED_GATE_EXCLUDED_FIELDS
    if not then_required <= gateable:
        violations.append(f"{entity_name}: gate then.required lists unknown fields")
    if set(else_properties) != gateable:
        violations.append(
            f"{entity_name}: gate else.properties must cover every field "
            "except identifier and supersededBy"
        )
    for name in sorted(gateable):
        is_array = properties[name].get("type") == "array"
        expected_else = {"maxItems": 0} if is_array else {"type": "null"}
        if name in else_properties and else_properties[name] != expected_else:
            violations.append(
                f"{entity_name}.{name}: gate else must be {expected_else}"
            )
        expected_then = {"minItems": 1} if is_array else {"not": {"type": "null"}}
        if name in then_properties and then_properties[name] != expected_then:
            violations.append(
                f"{entity_name}.{name}: gate then must be {expected_then}"
            )
    return violations


def find_extracted_merged_parity_violations(
    extracted_by_name: dict[str, dict[str, Any]],
    merged_by_name: dict[str, dict[str, Any]],
) -> list[str]:
    """Check extracted and merged schemas for each entity share the same fields."""
    violations = []
    for stem in sorted(set(extracted_by_name) | set(merged_by_name)):
        if stem not in extracted_by_name:
            violations.append(f"{stem}: no extracted- schema found")
            continue
        if stem not in merged_by_name:
            violations.append(f"{stem}: no merged- schema found")
            continue
        extracted_fields = (
            set(extracted_by_name[stem]["properties"]) - EXCLUDED_PROVENANCE_FIELDS
        )
        merged_fields = set(merged_by_name[stem]["properties"]) - {"supersededBy"}
        extra_in_extracted = sorted(extracted_fields - merged_fields)
        extra_in_merged = sorted(merged_fields - extracted_fields)
        if extra_in_extracted:
            violations.append(
                f"{stem}: fields only in extracted schema: {extra_in_extracted}"
            )
        if extra_in_merged:
            violations.append(
                f"{stem}: fields only in merged schema: {extra_in_merged}"
            )
    return violations


FIELD_IDENTITY_EXCLUDED_KEYS = frozenset(
    {"$comment", "description", "examples", "default", "minItems", *ANNOTATION_URI_KEYS}
)
FIELD_IDENTITY_EXCLUDED_FIELDS = EXCLUDED_PROVENANCE_FIELDS | {"supersededBy"}


def _normalize_field_definition(node: object) -> object:
    """Strip annotation, example, and required-ness-derived keys for comparison."""
    if isinstance(node, dict):
        normalized = {
            key: _normalize_field_definition(value)
            for key, value in node.items()
            if key not in FIELD_IDENTITY_EXCLUDED_KEYS
        }
        any_of = normalized.get("anyOf")
        if isinstance(any_of, list):
            # strip null type since it will differ between required and optional fields
            non_null_options = [
                option
                for option in any_of
                if not (isinstance(option, dict) and option.get("type") == "null")
            ]
            normalized["anyOf"] = non_null_options
            # unwrap a lone remaining option, so an optional `anyOf: [X, null]`
            # compares equal to the same field declared as a required bare `X`
            if len(non_null_options) == 1 and isinstance(non_null_options[0], dict):
                del normalized["anyOf"]
                normalized.update(non_null_options[0])
        return normalized
    if isinstance(node, list):
        return [_normalize_field_definition(item) for item in node]
    return node


def find_field_identity_violations(
    all_schemas_by_name: dict[str, dict[str, Any]],
) -> list[str]:
    """Check that fields with the same name have the same shape everywhere.

    Self-referential provenance fields (`stableTargetId`, `supersededBy`,
    etc.) are excluded since they intentionally point at a different,
    entity-specific type on every schema.
    """
    shapes_by_field: dict[str, dict[str, list[str]]] = {}
    for schema_name, schema in sorted(all_schemas_by_name.items()):
        for field_name, definition in schema.get("properties", {}).items():
            if field_name in FIELD_IDENTITY_EXCLUDED_FIELDS:
                continue
            key = json.dumps(_normalize_field_definition(definition), sort_keys=True)
            shapes_by_field.setdefault(field_name, {}).setdefault(key, []).append(
                schema_name
            )

    violations: list[str] = []
    for field_name, shapes in sorted(shapes_by_field.items()):
        if len(shapes) <= 1:
            continue
        groups = sorted(shapes.values(), key=lambda names: (-len(names), names[0]))
        majority = groups[0]
        violations.extend(
            f"{field_name}: {sorted(minority)} declared differently than "
            f"{sorted(majority)}"
            for minority in groups[1:]
        )
    return violations


def find_unregistered_vocabulary_violations(
    vocabulary_names: Iterable[str], concept_scheme_identifiers: set[str]
) -> list[str]:
    """Check every vocabulary file is registered in concept-schemes.json."""
    violations = []
    for name in sorted(vocabulary_names):
        identifier = f"https://mex.rki.de/item/{name.replace('_', '-')}"
        if identifier not in concept_scheme_identifiers:
            violations.append(
                f"{name}: identifier {identifier!r} not found in concept-schemes.json"
            )
    return violations


def find_duplicate_concept_id_violations(
    vocabularies_by_name: dict[str, list[dict[str, Any]]],
) -> list[str]:
    """Check that concept identifiers are unique within each vocabulary."""
    violations = []
    for name, concepts in sorted(vocabularies_by_name.items()):
        seen: set[str] = set()
        for concept in concepts:
            identifier = concept["identifier"]
            if identifier in seen:
                violations.append(f"{name}: duplicate identifier {identifier!r}")
            seen.add(identifier)
    return violations


def find_unresolved_example_violations(
    all_schemas_by_name: dict[str, dict[str, Any]],
    vocabularies_by_name: dict[str, list[dict[str, Any]]],
) -> list[str]:
    """Check that entity field examples resolve to real vocabulary concepts."""
    violations = []
    for schema_name, schema in sorted(all_schemas_by_name.items()):
        for use_scheme_node in _iter_use_scheme_nodes(schema):
            if "examples" not in use_scheme_node:
                continue
            use_scheme = str(use_scheme_node["useScheme"])
            examples = list(use_scheme_node["examples"])
            vocabulary_name = use_scheme.rsplit("/", 1)[-1].replace("-", "_")
            concepts = vocabularies_by_name.get(vocabulary_name)
            if concepts is None:
                violations.append(
                    f"{schema_name}: useScheme {use_scheme!r} has no matching "
                    "vocabulary file"
                )
                continue
            known_ids = {concept["identifier"] for concept in concepts}
            violations.extend(
                f"{schema_name}: example {example!r} not found in "
                f"vocabulary {vocabulary_name!r}"
                for example in examples
                if example not in known_ids
            )
    return violations


def _iter_patterned_string_nodes(
    node: object, path: str
) -> Iterator[tuple[str, dict[str, Any]]]:
    """Yield (path, node) for every string definition carrying a regex pattern."""
    if isinstance(node, dict):
        if node.get("type") == "string" and "pattern" in node:
            yield path, node
        for key, value in node.items():
            yield from _iter_patterned_string_nodes(value, f"{path}.{key}")
    elif isinstance(node, list):
        for index, item in enumerate(node):
            yield from _iter_patterned_string_nodes(item, f"{path}[{index}]")


def find_missing_pattern_example_violations(
    schema_name: str, schema: dict[str, Any]
) -> list[str]:
    """Check that string fields with a regex pattern have matching examples."""
    violations = []
    for path, node in _iter_patterned_string_nodes(schema, schema_name):
        examples = node.get("examples")
        if not examples:
            violations.append(f"{path}: has a pattern but no examples")
            continue
        pattern = re.compile(str(node["pattern"]))
        violations.extend(
            f"{path}: example {example!r} does not match pattern"
            for example in examples
            if not isinstance(example, str) or not pattern.search(example)
        )
    return violations


def find_unresolved_use_scheme_violations(
    all_schemas_by_name: dict[str, dict[str, Any]],
    vocabularies_by_name: dict[str, list[dict[str, Any]]],
) -> list[str]:
    """Check that every useScheme reference resolves to a known vocabulary.

    A vocabulary matches either by its filename-derived identifier or by the
    `inScheme` value of any of its concepts, since the two do not always
    agree.
    """
    known_schemes = {
        f"https://mex.rki.de/item/{name.replace('_', '-')}"
        for name in vocabularies_by_name
    } | {
        str(concept["inScheme"])
        for concepts in vocabularies_by_name.values()
        for concept in concepts
        if "inScheme" in concept
    }
    violations: list[str] = []
    for schema_name, schema in sorted(all_schemas_by_name.items()):
        use_schemes = {
            str(node["useScheme"]) for node in _iter_use_scheme_nodes(schema)
        }
        violations.extend(
            f"{schema_name}: useScheme {use_scheme!r} has no matching vocabulary"
            for use_scheme in sorted(use_schemes)
            if use_scheme not in known_schemes
        )
    return violations


def _iter_translated_entries(
    po_text: str,
) -> Iterator[tuple[str | None, str, str | None]]:
    """Yield `(msgctxt, msgid, msgid_plural)` for each translated .po entry.

    Entries without an `msgctxt` yield a `None` context; those act as the
    fallback that applies to every entity. Entries with an empty `msgstr` (or
    an empty `msgstr[n]` plural form) are skipped, because gettext falls back
    to the raw msgid for them. A multi-line `msgstr ""` followed by
    continuation lines counts as translated.
    """
    context: str | None = None
    msgid: str | None = None
    plural: str | None = None
    msgstrs: list[bool] = []
    for line in [*po_text.splitlines(), ""]:
        if match := MSGCTXT_PATTERN.match(line):
            context = match.group(1)
        elif match := MSGID_PATTERN.match(line):
            msgid = match.group(1)
        elif match := MSGID_PLURAL_PATTERN.match(line):
            plural = match.group(1)
        elif match := MSGSTR_PATTERN.match(line):
            msgstrs.append(bool(match.group(1)))
        elif (match := CONTINUATION_PATTERN.match(line)) and msgstrs:
            msgstrs[-1] = msgstrs[-1] or bool(match.group(1))
        elif not line.strip():
            if msgid is not None and msgstrs and all(msgstrs):
                yield context, msgid, plural
            context, msgid, plural, msgstrs = None, None, None, []


def _extract_msgids(po_text: str) -> set[tuple[str | None, str]]:
    """Extract the `(msgctxt, msgid)` pairs of all translated .po entries."""
    return {(context, msgid) for context, msgid, _ in _iter_translated_entries(po_text)}


def _extract_plural_msgids(po_text: str) -> set[tuple[str | None, str, str]]:
    """Extract the `(msgctxt, msgid, msgid_plural)` triples of translated entries."""
    return {
        (context, msgid, plural)
        for context, msgid, plural in _iter_translated_entries(po_text)
        if plural is not None
    }


def _has_msgid(
    msgids: set[tuple[str | None, str]], entity_name: str, msgid: str
) -> bool:
    """Check whether a msgid is visible to an entity, scoped to it or context-free."""
    return (None, msgid) in msgids or (entity_name, msgid) in msgids


def find_missing_translation_violations(
    field_names_by_entity: Mapping[str, Iterable[str]],
    po_data_by_language: dict[str, str],
) -> list[str]:
    """Check that every field has a label and a description in each .po file.

    The label is the `<field>.singular` msgid, or the bare `<field>` msgid
    (e.g. `supersededBy`). The description is the `<field>.description`
    msgid. Each matching msgid must either carry the entity's own `msgctxt`
    or no `msgctxt` at all, because a msgid scoped to a different entity is
    not found when the label is looked up for this one and the UI falls back
    to the raw msgid.
    """
    violations: list[str] = []
    for language, po_text in sorted(po_data_by_language.items()):
        msgids = _extract_msgids(po_text)
        for entity_name, field_names in sorted(field_names_by_entity.items()):
            for field in sorted(set(field_names)):
                prefix = f"{language}: no translation found for {entity_name}.{field}"
                if not (
                    _has_msgid(msgids, entity_name, f"{field}.singular")
                    or _has_msgid(msgids, entity_name, field)
                ):
                    violations.append(f"{prefix}.singular")
                if not _has_msgid(msgids, entity_name, f"{field}.description"):
                    violations.append(f"{prefix}.description")
    return violations


def find_missing_plural_translation_violations(
    array_field_names_by_entity: Mapping[str, Iterable[str]],
    po_data_by_language: dict[str, str],
) -> list[str]:
    """Check that every array field has a plural label in each .po file.

    The plural label is an entry with `msgid "<field>.singular"` and
    `msgid_plural "<field>.plural"`. Like the singular label, it must either
    carry the entity's own `msgctxt` or no `msgctxt` at all.
    """
    violations: list[str] = []
    for language, po_text in sorted(po_data_by_language.items()):
        plurals = _extract_plural_msgids(po_text)
        for entity_name, field_names in sorted(array_field_names_by_entity.items()):
            for field in sorted(set(field_names)):
                pair = (f"{field}.singular", f"{field}.plural")
                if (None, *pair) not in plurals and (entity_name, *pair) not in plurals:
                    violations.append(
                        f"{language}: no plural translation found for "
                        f"{entity_name}.{field}.plural"
                    )
    return violations


def find_misplaced_translation_violations(
    field_names_by_entity: Mapping[str, Iterable[str]],
    po_data_by_language: dict[str, str],
) -> list[str]:
    """Check that every entity-scoped msgid belongs to a field of that entity.

    A msgid scoped to an unknown entity, or to an entity that lacks the field,
    is never looked up and usually means the `msgctxt` was set to the wrong
    entity. Context-free msgids are not checked.
    """
    violations: list[str] = []
    for language, po_text in sorted(po_data_by_language.items()):
        for context, msgid in sorted(
            (context, msgid)
            for context, msgid in _extract_msgids(po_text)
            if context is not None
        ):
            if context not in field_names_by_entity:
                violations.append(
                    f"{language}: msgctxt {context!r} is not a known entity "
                    f"(msgid {msgid!r})"
                )
                continue
            field = msgid.split(".", 1)[0]
            if field not in set(field_names_by_entity[context]):
                violations.append(
                    f"{language}: msgctxt {context!r} has msgid {msgid!r} "
                    f"but {context} has no field {field}"
                )
    return violations


MSGID_SUFFIXES = ("singular", "description")


def find_malformed_msgid_violations(po_data_by_language: dict[str, str]) -> list[str]:
    """Check that msgid suffixes and msgid_plural keys follow the naming scheme.

    A dotted msgid must end in one of `MSGID_SUFFIXES`; bare msgids (entity
    labels, `supersededBy`) are not checked. A `msgid_plural` is only allowed
    on a `<field>.singular` msgid and must be `<field>.plural`.
    """
    violations: list[str] = []
    for language, po_text in sorted(po_data_by_language.items()):
        for _, msgid in sorted(_extract_msgids(po_text), key=lambda key: key[1]):
            _, dot, suffix = msgid.partition(".")
            if dot and suffix not in MSGID_SUFFIXES:
                violations.append(
                    f"{language}: msgid {msgid!r} has invalid suffix {suffix!r}"
                )
        for _, msgid, plural in sorted(
            _extract_plural_msgids(po_text), key=lambda key: key[1:]
        ):
            field, _, suffix = msgid.partition(".")
            if suffix == "singular" and plural != f"{field}.plural":
                violations.append(
                    f"{language}: msgid {msgid!r} has msgid_plural {plural!r}, "
                    f"expected {field + '.plural'!r}"
                )
            elif suffix != "singular":
                violations.append(
                    f"{language}: msgid {msgid!r} has a msgid_plural but is not "
                    "a .singular msgid"
                )
    return violations


def find_missing_entity_label_violations(
    entity_names: Iterable[str], po_data_by_language: dict[str, str]
) -> list[str]:
    """Check that every entity name has a context-free label in each .po file."""
    violations: list[str] = []
    for language, po_text in sorted(po_data_by_language.items()):
        msgids = _extract_msgids(po_text)
        violations.extend(
            f"{language}: no translation found for entity {entity_name!r}"
            for entity_name in sorted(set(entity_names))
            if (None, entity_name) not in msgids
        )
    return violations


def find_meta_schema_violations(schema_name: str, schema: dict[str, Any]) -> list[str]:
    """Check a schema document is valid against the JSON Schema 2020-12 meta-schema."""
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as error:
        return [f"{schema_name}: invalid JSON Schema document: {error.message}"]
    return []


def find_orphaned_field_violations(
    field_names: Iterable[str], all_schemas_by_name: dict[str, dict[str, Any]]
) -> list[str]:
    """Check that every shared field definition is referenced by some entity."""
    referenced = {
        ref.rsplit("/", 1)[-1]
        for schema in all_schemas_by_name.values()
        for ref in _iter_refs(schema)
        if "/mex/model/fields/" in ref
    }
    return [
        f"{name}: not referenced by any entity schema"
        for name in sorted(field_names)
        if name.replace("_", "-") not in referenced
    ]


def _find_uri_list_violations(location: str, value: object) -> list[str]:
    """Check that an annotation is an array of well-formed, unique URIs.

    `extension/definition.json` declares `closeMatch` and `exactMatch` as arrays,
    so a bare string is flagged, but its URI is still checked for well-formedness.
    """
    violations = []
    if isinstance(value, list):
        uris = [str(uri) for uri in value]
    else:
        violations.append(f"{location}: {value!r} is not an array")
        uris = [str(value)]
    seen: set[str] = set()
    for uri in uris:
        parsed = urlparse(uri)
        if not parsed.scheme or not (parsed.netloc or parsed.path):
            violations.append(f"{location}: {uri!r} is not a well-formed URI")
        if uri in seen:
            violations.append(f"{location}: {uri!r} is duplicated")
        seen.add(uri)
    return violations


def find_annotation_uri_violations(
    entity_name: str, schema: dict[str, Any]
) -> list[str]:
    """Check that annotation URIs on each field are well-formed, unique arrays."""
    violations = []
    for field_name, definition in sorted(schema.get("properties", {}).items()):
        for key in ANNOTATION_URI_KEYS:
            if key in definition:
                violations += _find_uri_list_violations(
                    f"{entity_name}.{field_name}.{key}", definition[key]
                )
    return violations


def find_concept_annotation_violations(
    vocabularies_by_name: dict[str, list[dict[str, Any]]],
) -> list[str]:
    """Check that annotation URIs on each concept are well-formed, unique arrays."""
    violations = []
    for name, concepts in sorted(vocabularies_by_name.items()):
        for concept in concepts:
            for key in ANNOTATION_URI_KEYS:
                if key in concept:
                    violations += _find_uri_list_violations(
                        f"{name}.{concept['identifier']}.{key}", concept[key]
                    )
    return violations


def find_id_path_violations(
    normalized_name: str, collection: str, schema: dict[str, Any]
) -> list[str]:
    """Check that a schema's $id (and $$target, for entities) matches its path."""
    violations = []
    file_name = normalized_name.replace("_", "-")
    expected_id = f"https://mex.rki.de/mex/model/{collection}/{file_name}"
    actual_id = schema.get("$id")
    if actual_id != expected_id:
        violations.append(
            f"{collection}/{file_name}: $id is {actual_id!r}, expected {expected_id!r}"
        )
    if "$$target" in schema:
        suffix = "#/identifier" if collection == "entities" else ""
        expected_target = f"/mex/model/{collection}/{file_name}{suffix}"
        actual_target = schema["$$target"]
        if actual_target != expected_target:
            violations.append(
                f"{collection}/{file_name}: $$target is {actual_target!r}, "
                f"expected {expected_target!r}"
            )
    return violations


def _load_concept_scheme_identifiers() -> set[str]:
    """Load the set of identifiers registered in concept-schemes.json."""
    raw = files("mex.model.vocabularies").joinpath("concept-schemes.json")
    schemes = json.loads(raw.read_text("utf-8"))
    return {scheme["identifier"] for scheme in schemes}


def _load_extension_definition() -> dict[str, Any]:
    """Load the extension/definition.json schema document."""
    raw = files("mex.model.extension").joinpath("definition.json")
    definition: dict[str, Any] = json.loads(raw.read_text("utf-8"))
    return definition


def _entity_name_from_file_stem(stem: str) -> str:
    """Derive the entity name used for i18n lookups from a schema file stem.

    E.g. "merged-resource_series" -> "ResourceSeries", matching both the
    `msgctxt` of the field labels and the bare entity-label `msgid`.
    """
    _, _, bare = stem.partition("-")
    return "".join(part.capitalize() for part in re.split(r"[-_]", bare))


def _all_entity_schemas_by_file_stem() -> dict[str, dict[str, Any]]:
    """Combine extracted and merged schemas keyed by their actual file stem.

    `EXTRACTED_MODEL_JSON_BY_NAME` and `MERGED_MODEL_JSON_BY_NAME` both use
    the bare entity stem (e.g. "activity") with the extracted-/merged-
    prefix stripped, so naively merging them would collide; re-attach the
    prefix to get back distinct, file-matching keys.
    """
    return {
        **{
            f"extracted-{name}": schema
            for name, schema in EXTRACTED_MODEL_JSON_BY_NAME.items()
        },
        **{
            f"merged-{name}": schema
            for name, schema in MERGED_MODEL_JSON_BY_NAME.items()
        },
    }


def _collect_violations() -> list[str]:
    """Run all schema-correctness checks against the real schema files."""
    all_entities = _all_entity_schemas_by_file_stem()
    concept_scheme_identifiers = _load_concept_scheme_identifiers()

    violations: list[str] = []
    for name, schema in sorted(all_entities.items()):
        violations += find_field_validation_violations(name, schema)
        violations += find_annotation_uri_violations(name, schema)
        violations += find_missing_pattern_example_violations(name, schema)
    for name, schema in sorted(MERGED_MODEL_JSON_BY_NAME.items()):
        violations += find_superseded_gate_violations(f"merged-{name}", schema)
    violations += find_extracted_merged_parity_violations(
        EXTRACTED_MODEL_JSON_BY_NAME, MERGED_MODEL_JSON_BY_NAME
    )
    violations += find_field_identity_violations(all_entities)
    violations += find_unregistered_vocabulary_violations(
        VOCABULARY_JSON_BY_NAME, concept_scheme_identifiers
    )
    violations += find_duplicate_concept_id_violations(VOCABULARY_JSON_BY_NAME)
    violations += find_concept_annotation_violations(VOCABULARY_JSON_BY_NAME)
    violations += find_unresolved_example_violations(
        all_entities, VOCABULARY_JSON_BY_NAME
    )
    violations += find_unresolved_use_scheme_violations(
        all_entities, VOCABULARY_JSON_BY_NAME
    )
    violations += find_orphaned_field_violations(FIELD_JSON_BY_NAME, all_entities)
    field_names_by_entity: dict[str, set[str]] = {}
    array_field_names_by_entity: dict[str, set[str]] = {}
    for stem, schema in all_entities.items():
        entity_name = _entity_name_from_file_stem(stem)
        properties = schema.get("properties", {})
        field_names_by_entity.setdefault(entity_name, set()).update(properties)
        array_field_names_by_entity.setdefault(entity_name, set()).update(
            name
            for name, definition in properties.items()
            if definition.get("type") == "array"
        )
    violations += find_missing_entity_label_violations(
        field_names_by_entity, I18N_PO_DATA_BY_LANGUAGE
    )
    violations += find_missing_translation_violations(
        field_names_by_entity, I18N_PO_DATA_BY_LANGUAGE
    )
    violations += find_missing_plural_translation_violations(
        array_field_names_by_entity, I18N_PO_DATA_BY_LANGUAGE
    )
    violations += find_misplaced_translation_violations(
        field_names_by_entity, I18N_PO_DATA_BY_LANGUAGE
    )
    violations += find_malformed_msgid_violations(I18N_PO_DATA_BY_LANGUAGE)
    for name, schema in sorted(all_entities.items()):
        violations += find_meta_schema_violations(name, schema)
        violations += find_id_path_violations(name, "entities", schema)
    for name, schema in sorted(FIELD_JSON_BY_NAME.items()):
        violations += find_meta_schema_violations(f"fields/{name}", schema)
        violations += find_id_path_violations(name, "fields", schema)
        violations += find_missing_pattern_example_violations(f"fields/{name}", schema)
    extension_definition = _load_extension_definition()
    violations += find_meta_schema_violations(
        "extension/definition", extension_definition
    )
    violations += find_id_path_violations(
        "definition", "extension", extension_definition
    )
    violations += find_missing_pattern_example_violations(
        "extension/definition", extension_definition
    )
    return violations


def main() -> int:  # pragma: no cover -- thin CLI wrapper, exercised via pre-commit
    """Run all schema-correctness checks and report the result."""
    violations = _collect_violations()
    for violation in violations:
        print(violation, file=sys.stderr)  # noqa: T201
    return 1 if violations else 0


if __name__ == "__main__":
    raise SystemExit(main())
