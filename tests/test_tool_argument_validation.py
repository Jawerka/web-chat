"""Прямые вызовы tools используют тот же object/schema контракт."""


import pytest

from app.integrations.tool_schemas import validate_tool_arguments


@pytest.mark.parametrize("args", [None, [], "bad", 3, True])
def test_schema_rejects_non_object_even_for_default_only_tool(args):
    with pytest.raises(ValueError):
        validate_tool_arguments("get_gallery", args)


def test_empty_json_object_is_valid_for_default_only_tool():
    assert isinstance(validate_tool_arguments("get_gallery", {}), dict)
