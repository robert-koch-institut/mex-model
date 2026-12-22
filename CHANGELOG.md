# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

### Changes

- new template https://github.com/robert-koch-institut/mex-template/releases/tag/2.4.0
- new template https://github.com/robert-koch-institut/mex-template/releases/tag/2.3.1

### Deprecated

### Removed

### Fixed

### Security

## [5.3.1] - 2026-12-21

### Added

- added updated specification for MEx
- new `vocabulary-checks` to validate concepts and concept-schemes
- add missing `.description` translations for 25 entity fields in `de.po` and `en.po`
- add missing `msgid_plural` forms for all array fields in `de.po` and `en.po`
- schema checks now flag msgids scoped to an unknown entity or to an entity that lacks
  the field
- add examples for `geoNamesId` in `extracted-location` and `merged-location`
  and for `useScheme` in the extension definition
- schema checks now require string fields with a regex `pattern` to have
  `examples` that match that pattern
- add `config/sections.yaml`, with the ordered field sections for every entity type
- add `<id>.section` labels for all sections to `de.po` and `en.po`
- entity checks now validate `sections.yaml` against the entity fields and require a
  label for every section

#### Specification chapters (`docs/`)

- `introduction.md`: purpose of the specification (newcomers, experienced users, standards context), chapter overview with target audience per chapter
- `how-the-model-works.md`:
  - where the model is used (mex-common, mex-assets/mex-extractors, mex-admin/mex-editor, mex-invenio) incl. BPMN 2.0 process diagram of the metadata generation
  - namespaces and prefixes (dcat, dcterms, prov, foaf, org, vcard, skos, dpv, healthdcat, dcatde, mex, item, json-schema)
  - repository layout and the five JSON file types (`entities`, `extension`, `fields`, `i18n`, `vocabularies`), incl. the custom keyword `useScheme`
  - identifier system (format, generation rules, stability guarantees)
  - lifecycle of a MEx item in five stages (extraction, storage and merging, manual curation, publication, metadata updates) and the rationale for the Extracted/Merged variants
- `entity-conventions.md`:
  - Extracted vs. Merged entities, properties unique to each variant
  - conditional modeling of Merged entities depending on `supersededBy`
  - per-entity guidance for all entity types (AccessPlatform, Activity, BibliographicResource, Concept, ConceptScheme, Consent, ContactPoint, Distribution, Location, Organization, OrganizationalUnit, Person, PrimarySource, Resource, ResourceSeries, Variable, VariableGroup) with "When to use", "Common pitfalls", schema detail and generated example JSON instances
- `deduplication-mechanism.md`: manual deduplication by metadata managers via MEx Admin, the `supersededBy` property, the three-step merging workflow, the resulting "tombstone item" and the validation contract for superseded Merged Items
- `controlled-vocabularies.md`: generated vocabulary list incl. "used by" entity types, alignment with EU vocabularies and other standards, governance (local copies of external vocabularies, change requests, adding/deprecating/retiring concepts, procedure for synchronizing local copies, which is documented only in this chapter), vocabulary details with one concept table per vocabulary, showing label, identifier, definition and `exactMatch`
- `validation-rules.md`: schema validation (JSON Schema Draft 2020-12, closed content model, required/optional properties, field type constraints, read-only properties), vocabulary validation (`useScheme` and its limits), cardinality rules, cross-entity validation (referential integrity, provenance references, behavior on failure) and obligation levels (MUST / MAY)
- `mappings.md`: MEx as a DCAT-inspired model (DCAT 2.0, PROV-O, SKOS, HealthDCAT-AP, Organization Ontology, DPV), conceptual mapping with the three interoperability levels (A/E/P), annotation properties, MEx-specific extensions beyond DCAT, HealthDCAT-AP background, entity mapping and implementation notes (EHDS)
- `maintaining-the-specification.md`: principles, sources of content, documentation toolchain and quality gates, change workflow (PR, release, docs deployment to GitHub Pages), checklists for model changes, maintenance of extensions and dependencies, roles and responsibilities
- `docs/index.md`: new entry page with table of contents for all chapters
- `docs/img/`: process diagrams and images (MEx metadata generation BPMN 2.0 workflow, MEx git relations) incl. `.drawio` sources

#### Documentation toolchain

- new Sphinx extension `docs/_ext/mex_schema.py` with the directives `{mex-entity}`, `{mex-field}` and `{mex-entity-list}`, which embed schemas of single entities/fields into markdown pages
- new Sphinx extension `docs/_ext/mex_example.py` with the directive `{mex-example}`, which renders example JSON instances of entities generated with `mex-artificial`
- new Sphinx extension `docs/_ext/jsonschema_patches.py`, which adapts the rendering of `sphinx-jsonschema` to the MEx schemas:
  - `useScheme` properties get a row linking to their vocabulary, and their examples link to the concepts
  - `default` and `pattern` values are rendered verbatim as inline code
  - `:ref:` / `:jsonschema-ref:` roles are converted to MyST syntax
- new dependency group `docs` (`mex-artificial>=3,<4`), installed by default together with `dev` (`tool.uv.default-groups`)
- `docs/_static/custom.css`: styling for the new docs pages
- new tests for the docs toolchain: `tests/test_docs_build.py` (docs build without warnings), `tests/test_docs_jsonschema_patches.py`, `tests/test_docs_mex_example.py`, `tests/test_docs_mex_schema.py`, `tests/test_docs_vocabularies.py`

### Changes

- new template https://github.com/robert-koch-institut/mex-template/releases/tag/2.2.0
- BREAKING: `concept.json` and `concept-scheme.json` now describe the vocabulary
  files as they are actually written:
  - `prefLabel`: an object with `de` and `en` (both required)
  - `note` and every `altLabel` and `definition` item: an object with `de` and/or `en`
  - concept scheme `label`: a string, now required
  - concept scheme `description`: an object with `de` and/or `en`
- split `scripts/check_schemas.py` into entity and vocabulary checks
- schema checks now require both a label and a description for every field and language
- merge translations that are identical for every entity into one context-free
  entry in `de.po` and `en.po`, and drop scoped entries that repeat the fallback
- align `de.po` and `en.po` to the same entries and the same alphabetical order
- scope `keyword.description` per entity in `de.po`, matching `en.po`
- silence dennis `W302` warnings for entity labels that are correctly identical to
  their msgid, e.g. `Person`
- all documentation pages are now written in Markdown (MyST) instead of reStructuredText (`source_suffix = {".md": "markdown"}`)
- `docs/conf.py` rewritten: extensions are loaded from `docs/_ext`, `myst_parser` is enabled (with `colon_fence`, `fieldlist`, `deflist` and heading anchors up to level 3)
- `docs/vocabularies.py` moved to `docs/_ext/vocabularies.py`; new directive `mexvocabularylist` that lists vocabularies incl. the entity types using them; the concept tables of `mexvocabularies` get a new column "Exact match" with the `exactMatch` values of each concept
- `pyproject.toml`:
  - `sphinx-jsonschema>=1.19` raised to `>=1.20`; new dev dependencies `docutils>=0.21`, `myst-parser>=3`, `sphinx<9`, `types-docutils`
  - coverage omit narrowed from `docs/*` to `docs/conf.py`, so that the docs extensions are covered by tests
  - removed the mypy override that ignored the former modules `navigation` and `schemas`
- `.pre-commit-config.yaml`: the `mypy` hook now also checks the `docs` directory
- `tests/conftest.py`: adapted to the new docs tests
- `uv.lock`: updated for the new dependencies

### Removed

- remove the stray `entityType` key from `activity-type-1` and `activity-type-3`
- `docs/index.rst`, replaced by `docs/index.md`
- `docs/navigation.py` (derived the sidebar from the sections and directives of the docs index; navigation is now handled by the MyST `toctree`) and `tests/test_navigation.py`
- `docs/schemas.py` (the `mexschemas` directive and the rendering of the `supersededBy` gate) and `tests/test_schemas.py`, replaced by `docs/_ext/mex_schema.py` and `docs/_ext/jsonschema_patches.py`

### Fixed

- fix the health-activity code of `resource-creation-method-7`: `MODELS_SIMULATION`
  does not exist in the EU vocabulary, the published code is `MODELS_SIMULATIONS`
- turn the health-category description in `concept-schemes.json` into a `de`/`en`
  object like every other scheme
- fix `isbnIssn` label being scoped to `Activity` instead of `BibliographicResource`
- fix missing english label for `Activity.publication`
- fix wrong `msgid_plural` for `instrumentToolOrApparatus` and `Location.name`
- fix `de.po` syntax error caused by a malformed plural `msgstr` for
  `Organization.officialName`
- fix missing plural forms for `BibliographicResource.abstract` and
  `Resource.geopoliticalResolution`
- fix missing english label for `BibliographicResource.abstract`
- fix duplicate `ResourceSeries` entries for `description.description` and
  `documentation.description`
- fix german grammar in `ResourceSeries.accrualPeriodicity` description
- fix capitalization of the english `Resource` and `ResourceSeries` labels

## [5.3.0] - 2026-11-25

#### mex/model/entities/

- in `extracted-resource.json` and `merged-resource.json`:
  - new property `geopoliticalResolution`, using the new vocabulary
    `geopolitical-resolution.json` (RKIMEX-133)
  - new property `relatedActivity`, referencing a merged Activity (RKIMEX-137)

#### mex/model/vocabularies/

- new vocabulary `datatype-standardized.json`: data types as defined by CSVW and
  XML Schema (RKIMEX-84); not yet used by any entity
- new vocabulary `geopolitical-resolution.json` (RKIMEX-127)
- new vocabulary `health-standard.json`, aligned with the HealthDCAT-AP standards
  vocabulary (RKIMEX-123)
- register the three new vocabularies in `concept-schemes.json`

### Changes

- new template https://github.com/robert-koch-institut/mex-template/releases/tag/2.1.0

#### mex/model/entities/

- all entities (where applicable):
  - BREAKING: `contact`: remove Person as range, in AccessPlatform, Activity,
    PrimarySource, Resource and ResourceSeries (RKIMEX-38)
  - `documentation`: change `closeMatch` from `dct:isReferencedBy` to `foaf:page`
  - replace the HealthDCAT-AP namespace `http://healthdataportal.eu/ns/health#`
    in annotation properties with the official one announced for Release 9,
    `https://data.health.europa.eu/healthdcat-ap/ns/health/`

- in `extracted-resource.json` and `merged-resource.json`:
  - BREAKING: make `description` and `keyword` required (RKIMEX-81, RKIMEX-52)
  - BREAKING: `conformsTo`: change range from free text to the new vocabulary
    `health-standard.json` (RKIMEX-37)
  - BREAKING: `spatial`: change range from text to a merged-location#identifier
    (RKIMEX-125)
  - `keyword`: change range to include `fields/link.json` (RKIMEX-52)

- in `extracted-resource-series.json` and `merged-resource-series.json`:
  - BREAKING: `spatial`: change range from text to a merged-location#identifier
  - `keyword`: change range to include `fields/link.json`

- in `extracted-bibliographic-resource.json` and `merged-bibliographic-resource.json`:
  - `keyword`: change range to include `fields/link.json`

- in `extracted-primary-source.json` and `merged-primary-source.json`:
  - remove `dcat:Catalog` from the class `closeMatch`

#### mex/model/i18n

- de.po & en.po:
  - add translation entries for the new and changed properties, and for the
    ResourceSeries fields
  - remove duplicate entries, and file `isbnIssn` under BibliographicResource
    instead of Activity

#### mex/model/vocabularies

- all vocabularies: BREAKING: `definition` is now a list of `de`/`en` objects and
  `broader` a list of concept identifiers
- `concept-schemes.json`: add `de`/`en` descriptions to the schemes that had none
- `access-restriction.json`: add exactMatches to the EU access-right vocabulary
- `coding-system.json`: add concepts EMDN, DICOM-CT, EMA-SPOR, NCIT, HPO, ORDO,
  OHDSI-VOCAB, NPU, WHODRUG and ICD-10-NAT, and update matches to HealthDCAT-AP
  Release 8 URIs.
- `frequency.json`: add concepts "every 5 years", "every 10 years", "as needed",
  "never" and "other", and exactMatches to the EU frequency vocabulary (RKIMEX-43).
  BREAKING: remove `frequency-5` (three times a year), `frequency-9` (semimonthly),
  `frequency-11` (three times a month) and `frequency-14` (three times a week)
- `health-category.json`: update matches to HealthDCAT-AP Release 8 URIs
- `license.json`: extend from one license to the 729 licenses of the SPDX license
  list, with the SPDX identifier as `prefLabel` and the full name as `altLabel`
  (RKIMEX-136)
- `resource-creation-method.json`: update matches to HealthDCAT-AP Release 8 URIs;
  change the English `prefLabel` of `resource-creation-method-4` to "Laboratory"

## [5.2.2] - 2026-10-27

### Changes

- BREAKING: required fields (except `identifier`) on all `merged-*.json` schemas are now
  only enforced when `supersededBy` is unset
- BREAKING: superseded merged items (`supersededBy` is set) must leave every field at
  the default, except `identifier` and `supersededBy`
- add python 3.15 support

### Fixed

- fix pattern of geoNamesId in extracted- and merged-location.json

## [5.2.1] - 2026-10-16

### Changes

- CHANGELOG.md: add the missing documentation of model changes for version 5.2.0

## [5.2.0] - 2026-10-15

### Added

- extend `schema-checks` array validation: flag an array property that has
  both `minItems` and a `default` set
- extend `schema-checks` annotation validation: flag `closeMatch` and `exactMatch`
  values that are not arrays, on entity properties and vocabulary concepts

#### mex/model/entities/

- new entity type: `extracted-location.json` and `merged-location.json`
  Including the following required descriptive properties (RKIMEX-126):
  - name

- in `extracted-resource.json` and `merged-resource.json`
  New property:
  - `hasVersion`, relating translation entries in de.po, en.po

- all entities (where applicable):
  - Switching annotation properties sameAs, subpropertyOf to closeMatch in
  - Replacing $comment entries by indicating source in HealthDCAT-AP with closeMatch

- in `extracted-access-platform.json` and `merged-access-platform.json`:
  - make `title` required

- in `extracted-activity.json` and `merged-activity.json`
  - `externalAssociate`: remove person as range

- in `extracted-organization.json` and `merged-organization.json`:
  - `country`: change range to accept a merged-location#identifier

- in `extracted-primary-source.json` and `merged-primary-source.json`:
  - make `title` required

- in `extracted-resource-series.json` and `merged-resource-series.json`:
  - `hasLegalBasis`: change range to include `fields/text.json`and `fields/link.json`

- in `extracted-resource.json` and `merged-resource.json`:
  - `hasLegalBasis`: change range to include `fields/text.json`and `fields/link.json`
  - `hasPurpose`: change range of property to vocabulary `purpose.json` and amending
    translation entries in de.po, en.po accordingly
  - `qualityInformation`: new definition/ usage note, amended translation entries in
    de.po, en.po
  - add `hasVersion`
  - make `resourceCreationMethod` required

- in `extracted-person.json` and `merged-person.json`:
  - make `fullName` required

#### mex/model/extension

- definition.json:
  - delete  `sameAs`and `subPropertyOf`

#### mex/model/i18n

- de.po & en.po:
  - amending translation entries for added/changed entities and properties

#### mex/model/vocabularies

- `concept-schemes.json`: remove `https://mex.rki.de/item/country`
- `language.json`: add concepts (all EU official languages + Chinese, Turkish, Japanese
  and Arabic) and exactMatches to terms from EU vocabularies
- `health-category.json`: change `prefLabel` of concepts
- `resource-creation-method.json`: add concepts and their respective matches to EU terms
- `country.json`: deleted, because we decided to have locations as entities and not in a
  vocabulary

### Fixed

- wrap single-string `closeMatch` values in arrays, as declared in
  `extension/definition.json`: `Activity.funderOrCommissioner`,
  `Activity.responsibleUnit`, `BibliographicResource.publicationYear`,
  `BibliographicResource.publisher`, `OrganizationalUnit.name` and
  `Resource.wasGeneratedBy`
- wrap single-string `exactMatch` values of concepts in the `language`,
  `health-category` and `resource-creation-method` vocabularies in arrays
- move `closeMatch` URIs of concepts, which the concept schema does not allow,
  into their `exactMatch` arrays to keep the external references:
  `bibliographic-resource-type-4`, `bibliographic-resource-type-5`,
  `resource-creation-method-5` and `resource-creation-method-21`
- fix the `useScheme` pattern in `extension/definition.json` to match the
  `https://mex.rki.de/item/...` URIs actually used, instead of `.../concept-scheme/...`

## [5.1.4] - 2026-09-14

### Added

- add automated schema-correctness checks (`scripts/check_schemas.py`), run via a
  `schema-checks` pre-commit hook: field validation shape, extracted/merged field
  parity, cross-entity field identity (same field name must have the same shape
  everywhere, ignoring annotation properties, `$comment`/`description`,
  `examples`, and required-ness-derived differences), vocabulary registration,
  duplicate concept identifiers, unresolved `examples`/`useScheme` references,
  orphaned shared fields, annotation URI well-formedness, JSON Schema
  meta-validation, `$id`/`$$target` path consistency, and i18n translation
  coverage (every entity name and every entity field must have a `de.po`/`en.po`
  label that is either context-free or scoped to that entity's own `msgctxt`)

### Changes

- new template <https://github.com/robert-koch-institut/mex-template/releases/tag/2.0.1>
- new template <https://github.com/robert-koch-institut/mex-template/releases/tag/2.0.0>

### Fixed

- fixed malformed `closeMatch` URI (`http.//` instead of `http://`) on
  `responsibleUnit` in extracted- and merged-activity.json
- added missing `year_month_day_time` variant to `Activity.start`/`end` in
  extracted- and merged-activity.json, matching `Resource`/`ResourceSeries`
- fixed `ResourceSeries` entity label, which was keyed as `Resource Series`
  (with a space) and therefore never matched
- added missing labels for fields whose only translation was scoped to another
  entity's `msgctxt`: seven `ResourceSeries` fields (`accessPlatform`,
  `accrualPeriodicity`, `end`, `hasLegalBasis`, `publisher`, `spatial`,
  `start`), `BibliographicResource.distribution`, and
  `Organization.alternativeName`
- fixed English `Resource.distribution` plural forms (`Files`/`FIles`)

## [5.1.3] - 2026-08-28

### Fixed

- added missing BibliographicResource.volumeOfSeries to po files

## [5.1.2] - 2026-08-17

### Changes

- added `default` to property `country` in extracted- and merged-organization.json

## [5.1.1] - 2026-08-13

### Added

- added custom rendering for vocabularies on the schema docs page
- introduce I18N_PO_DATA_BY_LANGUAGE to get raw gettext data

### Changes

- render whole directories of schemas on the docs page with a new `mexschemas` directive
- derive the docs navigation sidebar from the sections and directives of the docs index

### Fixed

- BREAKING: remove `concept-schemes.json` from VOCABULARY_JSON_BY_NAME
- BREAKING: fixed typo in the technical accessibility concept scheme identifier
- BREAKING: fixed copy-pasta in merged-resource-series identifier
- fixed typos and grammar in descriptions: comma before "that", punctuation, whitespaces
- fixed issues in entity jsons
- fixed namespaces

## [5.1.0] - 2026-08-11

### Added

- linter for po files

#### Added Vocabulary file

- mex/model/vocabularies/coding-system.json (RKIMEX-25)
- mex/model/vocabularies/purpose.json (RKIMEX-100)

- add vocabularies to concept-schemes.json

#### Added extracted- and merged-resource-series.json

A new entity type, including the following properties (RKIMEX-14):

- accessPlatform
- accrualPeriodicity
- alternativeTitle
- contact
- description (required)
- documentation
- end
- hasLegalBasis
- keyword
- publisher
- spatial
- start
- theme
- title (required)

#### Added properties to mex/model/extension/definition.json

- closeMatch (RKIMEX-116)
- exactMatch (RKIMEX-116)

#### Added properties to extracted- and merged-organization.json

- country (RKIMEX-73)

#### Added properties to extracted- and merged-resource.json

- hasPurposeDescription (RKIMEX-106)
- inSeries (RKIMEX-13)
- inSeriesFirstResource
- inSeriesLastResource
- landingPage (RKIMEX-27)
- version (RKIMEX-111)
- hasCodingSystem (RKIMEX-25)

### Changes

- Changed files by adding translation entries for entities named in added: en.po, de.po
- change annotation properties sameAs and subPropertyOf to closeMatch. delete sameAs and
  subPropertyOf from extension/definition.json

### Fixed

- resource series model
- property identifier in merged-resource-series.json

## [5.0.3] - 2026-07-15

### Changes

- new template <https://github.com/robert-koch-institut/mex-template/commit/192830>
- change properties `start` and `end` in extracted- and merged-resource.json to be of
  type `array` and align them to `Activity.start`and `Activity.end`.

## [5.0.2] - 2026-06-24

### Added

- linter for po files

### Changes

- new template <https://github.com/robert-koch-institut/mex-template/commit/11612b>
- new template <https://github.com/robert-koch-institut/mex-template/commit/52887e>
- dependencies update (2026-06-16)
- new template <https://github.com/robert-koch-institut/mex-template/commit/1d816d>

### Fixed

- replaced " with “ in po files

## [5.0.1] - 2026-06-05

### Added

- add examples to new properties of Resources for model update v5.0

### Changes

- new template <https://github.com/robert-koch-institut/mex-template/commit/26afa8>

## [5.0.0] - 2026-06-02

#### Added Vocabulary file

- mex/model/vocabularies/health-category.json (RKIMEX-62)

#### Added properties to extracted- and merged-resource.json

- analytics (RKIMEX-12)
- end (RKIMEX-87)
- hasCodeValues (RKIMEX-30)
- healthCategory (RKIMEX-46)
- numberOfRecords (RKIMEX-55)
- numberOfUniqueIndividuals (RKIMEX-55)
- relatedResource (RKIMEX-70)
- sample (RKIMEX-28)
- source (RKIMEX-18)
- start (RKIMEX-87)

#### Added properties to extracted- and merged-activity.json

- relatedActivity (RKIMEX-69)

#### Added properties to extracted- and merged-primary-source.json

- contributor (RKIMEX-77)

### Changes

- Changed files by adding translation entries for entities named in added: en.po, de.po
- Changed file by adding vocabulary reference: concept-schemes.json
- new template <https://github.com/robert-koch-institut/mex-template/commit/57105a>
- new template <https://github.com/robert-koch-institut/mex-template/commit/dd987e>
- dependency update(2026-06-01)

### Fixed

- fix missing pypi environment vars

## [4.10.2] - 2026-04-01

## [4.10.1] - 2026-04-01

### Changes

- new template <https://github.com/robert-koch-institut/mex-template/commit/43f715>
- new template <https://github.com/robert-koch-institut/mex-template/commit/efc70e>
- new template <https://github.com/robert-koch-institut/mex-template/commit/48ce42>
- new template <https://github.com/robert-koch-institut/mex-template/commit/172aac>
- new template <https://github.com/robert-koch-institut/mex-template/commit/491e2d>
- new template <https://github.com/robert-koch-institut/mex-template/commit/0c16a6>

### Fixed

- compare dict lookup lengths against file counts, not static values
- fix pypi-publish permissions

## [4.10.0] - 2026-02-12

### Added

- add python 3.14 support

### Changes

- add translations for contact point and organizational unit (alternativeName, name) in
  po files
- new template <https://github.com/robert-koch-institut/mex-template/commit/81bc5b>

## [4.9.1] - 2026-01-23

### Changes

- new template <https://github.com/robert-koch-institut/mex-template/commit/33ca3a>
- new template <https://github.com/robert-koch-institut/mex-template/commit/ad26e4>

## [4.9.0] - 2026-01-22

### Added

- add python 3.11 - 3.13 support

### Changes

- new template <https://github.com/robert-koch-institut/mex-template/commit/8c253f>
- lock file maintenance (2026-01-12)
- switch package manager from pdm to uv

## [4.8.0] - 2026-01-06

### Added

- Translations for stem/entity types

### Changes

- new template <https://github.com/robert-koch-institut/mex-template/commit/203934>
- new template <https://github.com/robert-koch-institut/mex-template/commit/c5ff3e>
- lock file maintenance (2026-01-05)
- Update actions/cache action to v5

## [4.7.0] - 2025-12-09

### Added

- "supersededBy" property added to merged models, translation added to po files

## [4.6.1] - 2025-12-04

### Added

- description for stableTargetId fields

### Fixed

- fixed a few description whitespaces, typos and placements
- fixed misuse of anyOf, where there was only one option

## [4.6.0] - 2025-12-03

### Added

- EXTRACTED_MODEL_JSON_BY_NAME and MERGED_MODEL_JSON_BY_NAME schema lookups
- added testing setup and github actions workflow

### Changes

- new template <https://github.com/robert-koch-institut/mex-template/commit/7c3e75>
- split extracted item and merged item schemas
- new template <https://github.com/robert-koch-institut/mex-template/commit/a67c71>
- lock file maintenance (2025-11-24)
- narrow python version to 3.11 to prevent dependency issues

### Deprecated

- mark ENTITY_JSON_BY_NAME for deprecation, use extracted or merged specific lookup

### Removed

- removed `schema.zip` from release pipeline

### Fixed

- changed outdated `/schema/` paths and references to `/mex/model/`
- fixed some translation issues, e.g. for publisher and isPartOf

## [4.5.0] - 2025-11-12

### Changes

- Removed .mo conversion from release action due to runtime conversion in mex-editor
- new template <https://github.com/robert-koch-institut/mex-template/commit/6009e2>
- new template <https://github.com/robert-koch-institut/mex-template/commit/3c389d>

## [4.4.0] - 2025-10-22

### Changes

- Rename of the localize files to only include the language code

## [4.3.0] - 2025-10-20

### Added

- add `additionalProperties: false` to all entity schemas
- add `readOnly: true` to all identifier and stableTargetId field schemas

### Fixed

- fixed BibliographicResource title
- fixed sorting of required fields for Consent
- fixed sameAs declaration level for PrimarySource.alternativeTitle

## [4.2.1] - 2025-10-07

### Changes

- compile mo files during release

## [4.2.0] - 2025-09-03

### Added

- added more languages(fr, ru, es) to language.json, text.json and link.json

## [4.1.2] - 2025-08-21

### Changes

- update mex-template to b18156

### Fixed

- fix Python3.9 import issue

## [4.1.1] - 2025-07-15

### Changes

- update mex-template to 82d72c

### Fixed

- fix translations and po file syntax errors

## [4.1.0] - 2025-06-17

### Added

- running github release action publishes to pypi

## [4.0.1] - 2025-06-10

### Fixed

- fix repositoryURL and resourceTypeGeneral examples

## [4.0.0] - 2025-06-05

### Added

- Two new properties to mex:Resource: provenance and hasPurpose

### Changes

- BREAKING: changed URI of wikidataId
- BREAKING: repositoryURL (mex:BibliographicResource) is now an array

### Removed

- BREAKING: Deleted consent type "Implied Consent" because of the regulations from
  Data Protection Officer.

## [3.6.1] - 2025-05-12

### Added

- add py.typed file

### Fixed

- fix VOCABULARY_JSON_BY_NAME contents

## [3.6.0] - 2025-05-06

### Changes

- expose fields, vocabularies and entities to python
- allow python 3.9 as baseline version

## [3.5.7] - 2025-04-29

### Changes

- version maintenance

## [3.5.6] - 2025-02-28

### Changes

- make doi pattern more lenient, allowing any digits in id section

## [3.5.5] - 2025-02-27

### Fixed

- removed character and digit tokens from string patterns

## [3.5.4] - 2025-02-25

### Fixed

- fixed repetition quantifier for doi string pattern

## [3.5.3] - 2025-02-25

### Changes

- BREAKING: update patterns for all URI-like field definitions and add more examples

### Fixed

- BREAKING: fixed patterns for `year_month`, concept/scheme `identifier` and link `url`

## [3.5.2] - 2025-02-12

### Fixed

- expand the pattern for DOI Urls as these can also contain lowercase letters.

## [3.5.1] - 2025-01-29

### Fixed

- make altLabel property for vocabularies always a list

## [3.5.0] - 2025-01-29

### Changes

- add new vocab items and altLabels to existing mimeTypes

### Fixed

- fix gnd-id pattern for organization models

## [3.4.0] - 2024-12-18

### Changes

- type of Distribution.title is now a Text array field, instead of single string

## [3.3.2] - 2024-11-19

### Fixed

- fixed sidebar links in sphinx docs

## [3.3.1] - 2024-11-19

### Fixed

- fixed index.rst file name

## [3.3.0] - 2024-11-19

### Added

- add "$$target" property to model, to help with de-referencing

### Changes

- setup json-schema rendering for sphinx docs
- fix cruft diffs in README, pyproject and requirements

## [3.2.0] - 2024-11-18

### Changes

- version maintenance

## [3.1.0] - 2024-10-28

### Fixed

- fix typo in `BibliographicResource.repositoryURL`

## [3.0.0] - 2024-10-28

### Added

- release script, creating merged-models. Merged models are written to a zip file,
  together with the content of the following directories: i18n, fields, vocabularies.

## [2.5.0] - 2024-06-14

### Changes

- update versions and dependencies

## [2.4.0] - 2024-05-29

### Changes

- switch from poetry to pdm

## [2.3.0] - 2024-03-18

### Added

- pull request template
- cve scan workflow
- CHANGELOG file
- cruft template link
- sphinx configuration and documentation workflow
- open-code workflow
- new partial date type (for YYYY or YYYY-MM formats)
- translation files in PO format
- move vocabularies from mex-common to mex-model

### Changes

- harmonized boilerplate

## [2.2.0] - 2023-12-18

### Added

- first version with changelog
