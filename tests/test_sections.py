from typing import Any

import pytest
from check_entities import find_section_violations


@pytest.mark.parametrize(
    ("sections_by_entity", "expected"),
    [
        pytest.param(
            {"Resource": [{"id": "general", "fields": ["title", "keyword"]}]},
            [],
            id="valid",
        ),
        pytest.param(
            {"Resourse": [{"id": "general", "fields": ["title"]}]},
            ["sections: 'Resourse' is not a known entity"],
            id="unknown-entity",
        ),
        pytest.param(
            {"Resource": {"general": ["title"]}},
            ["sections: Resource must map to a list"],
            id="not-a-list",
        ),
        pytest.param(
            {"Resource": [{"id": "general", "fields": ["title"], "icon": "x"}]},
            [
                (
                    "sections: Resource[0] must have exactly a string `id` and a "
                    "non-empty list of `fields`"
                )
            ],
            id="extra-key",
        ),
        pytest.param(
            {"Resource": [{"id": "general", "fields": []}]},
            [
                (
                    "sections: Resource[0] must have exactly a string `id` and a "
                    "non-empty list of `fields`"
                )
            ],
            id="empty-fields",
        ),
        pytest.param(
            {"Resource": [{"id": "general", "fields": ["usedIn"]}]},
            [
                (
                    "sections: Resource.general lists 'usedIn', "
                    "which is not a field of Resource"
                )
            ],
            id="unknown-field",
        ),
        pytest.param(
            {
                "Resource": [
                    {"id": "general", "fields": ["title"]},
                    {"id": "general", "fields": ["keyword"]},
                ]
            },
            ["sections: Resource.general is defined more than once"],
            id="duplicate-id",
        ),
        pytest.param(
            {
                "Resource": [
                    {"id": "general", "fields": ["title"]},
                    {"id": "keywords", "fields": ["title"]},
                ]
            },
            [
                (
                    "sections: Resource.keywords lists 'title', "
                    "which is already in another section"
                )
            ],
            id="field-in-two-sections",
        ),
    ],
)
def test_section_violations_are_detected(
    sections_by_entity: dict[str, Any], expected: list[str]
) -> None:
    violations = find_section_violations(
        sections_by_entity, {"Resource": {"title", "keyword"}}
    )
    assert violations == expected
