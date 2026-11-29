"""Контракт web-chat → локальный каталог расширения Forge Neo (036)."""
from __future__ import annotations

import importlib.util
import json
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock

import pytest


@pytest.fixture
def alias_extension(monkeypatch, tmp_path):
    modules = types.ModuleType("modules")
    modules.script_callbacks = types.SimpleNamespace(
        on_ui_settings=lambda fn: None, on_ui_tabs=lambda fn: None,
    )
    modules.scripts = types.SimpleNamespace(Script=object, AlwaysVisible=object())
    modules.shared = types.SimpleNamespace(opts=types.SimpleNamespace(),
                                          cmd_opts=types.SimpleNamespace())
    monkeypatch.setitem(sys.modules, "modules", modules)
    monkeypatch.setitem(sys.modules, "gradio", types.SimpleNamespace(update=lambda **kw: kw))
    path = (Path(__file__).resolve().parents[1]
            / "extensions/sd-webui-character-aliases/scripts/character_aliases.py")
    spec = importlib.util.spec_from_file_location("audit_character_aliases", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "_data_file", lambda: tmp_path / "aliases.json")
    monkeypatch.setattr(module, "_publish_alias_files", lambda: None)
    return module


def mock_export(module, monkeypatch, payload):
    response = MagicMock()
    response.__enter__.return_value.read.return_value = json.dumps(payload).encode()
    monkeypatch.setattr(module.urllib.request, "urlopen", lambda *a, **kw: response)


def test_import_preserves_local_only_and_refreshes_shared_alias(alias_extension, monkeypatch):
    ext = alias_extension
    ext.save_aliases([{"id": "local-id", "alias": "local", "body": "local tags"},
                      {"id": "old-id", "alias": "tea", "body": "old tags"}])
    mock_export(ext, monkeypatch, [
        {"id": "master-id", "alias": "tea", "body": "red teapot,\nwhite table",
         "category": "other"},
        {"id": "new-id", "alias": "sky", "body": "blue sky", "category": "environment"},
    ])
    items, status = ext.import_from_webchat()
    by_alias = {row["alias"]: row for row in items}
    assert set(by_alias) == {"local", "tea", "sky"}
    assert by_alias["local"]["id"] == "local-id"
    assert by_alias["tea"]["body"] == "red teapot,\nwhite table"
    assert "1" in status and "local" in status.lower()
    backup = json.loads(ext._data_file().with_name("aliases.before-import.json").read_text())
    assert backup[1]["body"] == "old tags"
    again, _ = ext.import_from_webchat()
    assert len(again) == 3


@pytest.mark.parametrize("payload", [[], [{"alias": "bad.name", "body": "tags"}],
                                    [{"alias": "tea", "body": ""}],
                                    [{"alias": "tea", "body": "a"},
                                     {"alias": "TEA", "body": "b"}]])
def test_invalid_export_does_not_replace_catalog(alias_extension, monkeypatch, payload):
    ext = alias_extension
    ext.save_aliases([{"alias": "local", "body": "keep me"}])
    before = ext._data_file().read_bytes()
    mock_export(ext, monkeypatch, payload)
    with pytest.raises(RuntimeError):
        ext.import_from_webchat()
    assert ext._data_file().read_bytes() == before


def test_expansion_runs_as_always_on_script_and_preserves_multiline(alias_extension):
    ext = alias_extension
    ext.save_aliases([{"alias": "tea", "body": "red teapot,\nwhite table,"}])
    script = ext.CharacterAliasExpandScript()
    assert script.show(False) is ext.scripts.AlwaysVisible
    assert script.show(True) is ext.scripts.AlwaysVisible
    assert script.ui(False) == []
    processing = types.SimpleNamespace(all_prompts=["@tea, daylight, @unknown"],
                                       all_hr_prompts=["@TEA"])
    script.process(processing)
    assert processing.all_prompts == ["red teapot,\nwhite table, daylight, @unknown"]
    assert processing.all_hr_prompts == ["red teapot,\nwhite table"]


def test_url_precedence_and_current_fallback(alias_extension):
    ext = alias_extension
    assert ext.get_web_chat_url() == "http://192.168.88.38:8090"
    ext.shared.opts.web_chat_bridge_url = "http://bridge:8090/"
    assert ext.get_web_chat_url() == "http://bridge:8090"
    ext.shared.opts.character_aliases_web_chat_url = "http://explicit:8090/"
    assert ext.get_web_chat_url() == "http://explicit:8090"


def test_failed_import_keeps_visible_category_and_local_rows(alias_extension, monkeypatch):
    ext = alias_extension
    ext.save_aliases([{"alias": "tea", "body": "red teapot", "category": "other"}])
    monkeypatch.setattr(ext, "import_from_webchat", MagicMock(side_effect=RuntimeError("offline")))
    result = ext._ui_import("Прочее")
    assert result[0][0][0] == "tea"
    assert result[1] == "offline"
    assert result[5] == "Прочее"


@pytest.mark.asyncio
async def test_api_export_to_sd_import_lifecycle(admin_client, alias_extension, monkeypatch):
    """Real API serialization → actual importer; only transport/SD runtime are stubbed."""
    ext = alias_extension
    ext.save_aliases([{"alias": "sd_local_036", "body": "local blue sky"}])
    created = await admin_client.post("/api/prompt-macros", json={
        "alias": "sync_tea_036", "label": "Чайник", "category": "other",
        "body": "red teapot,\n<lora:tea:0.5>, white table",
    })
    assert created.status_code == 201
    macro_id = created.json()["id"]

    async def import_export():
        exported = await admin_client.get("/api/prompt-macros")
        assert exported.status_code == 200
        mock_export(ext, monkeypatch, exported.json())
        items, _ = ext.import_from_webchat()
        return {item["alias"]: item for item in items}

    initial = await import_export()
    assert initial["sync_tea_036"]["id"] == macro_id
    assert initial["sync_tea_036"]["body"] == created.json()["body"]
    assert initial["sync_tea_036"]["label"] == "Чайник"
    assert initial["sync_tea_036"]["category"] == "other"
    assert initial["sd_local_036"]["body"] == "local blue sky"

    # SD edits stay local until the next manual pull; master wins shared keys.
    ext._ui_save("other", "sync_tea_036", "Локальный", "local edit", "sync_tea_036")
    exported = (await admin_client.get("/api/prompt-macros")).json()
    assert next(row for row in exported if row["id"] == macro_id)["label"] == "Чайник"
    patch = await admin_client.patch(f"/api/prompt-macros/{macro_id}", json={
        "label": "Обновлено", "body": "green teapot,\nwhite table",
        "category": "environment",
    })
    assert patch.status_code == 200
    updated = await import_export()
    assert updated["sync_tea_036"]["body"] == patch.json()["body"]
    assert updated["sync_tea_036"]["label"] == "Обновлено"
    assert updated["sync_tea_036"]["category"] == "environment"
    assert set(await import_export()) == set(updated)

    # Merge has no tombstones: rename/deletion do not remove old SD aliases.
    renamed = await admin_client.patch(f"/api/prompt-macros/{macro_id}",
                                 json={"alias": "renamed_tea_036"})
    assert renamed.status_code == 200
    after_rename = await import_export()
    assert {"sync_tea_036", "renamed_tea_036", "sd_local_036"} <= after_rename.keys()
    deleted = await admin_client.delete(f"/api/prompt-macros/{macro_id}")
    assert deleted.status_code == 204
    # Keep one export row so deletion behavior is independent of empty-export guard.
    assert (await admin_client.post("/api/prompt-macros", json={
        "alias": "remaining_036", "category": "other", "body": "daylight",
    })).status_code == 201
    after_delete = await import_export()
    assert "renamed_tea_036" in after_delete
