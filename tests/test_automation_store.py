"""Automation store: number list, categories and delivery targets."""

from __future__ import annotations

import pytest

from omnireach.core.automation import AutomationStore, detect_kind


@pytest.fixture()
def store(tmp_path):
    return AutomationStore(tmp_path / "automation.json")


def test_add_phone_normalizes_and_rejects_duplicates(store):
    entry = store.add_phone("سارا", "+98 912 345 6789")
    assert entry.phone == "09123456789"
    assert entry.registered is False
    assert len(store.phones()) == 1
    with pytest.raises(ValueError):
        store.add_phone("سارا دوباره", "09123456789")
    with pytest.raises(ValueError):
        store.add_phone("بد", "12345")


def test_phones_survive_reload(tmp_path):
    path = tmp_path / "automation.json"
    AutomationStore(path).add_phone("رضا", "09127654321")
    entries = AutomationStore(path).phones()
    assert [(e.name, e.phone) for e in entries] == [("رضا", "09127654321")]


def test_mark_registered_and_pending(store):
    first = store.add_phone("علی", "09121112233")
    store.add_phone("مریم", "09124445566")
    store.mark_registered(first.id)
    assert [e.phone for e in store.phones() if e.registered] == ["09121112233"]
    assert len(store.pending_phones()) == 1


def test_delete_phone(store):
    entry = store.add_phone("نگار", "09351112233")
    assert store.delete_phone(entry.id) is True
    assert store.phones() == []
    assert store.delete_phone(entry.id) is False


def test_category_names_are_unique(store):
    store.add_category("مشتریان")
    with pytest.raises(ValueError):
        store.add_category("مشتریان")
    with pytest.raises(ValueError):
        store.add_category("ا")


def test_members_by_phone_id_and_name(store):
    category = store.add_category("همکاران")
    store.add_member(category.id, "09121234567", "سارا")
    store.add_member(category.id, "c0A1B2C3D4", "گروه فروش")
    store.add_member(category.id, "دفتر تهران")
    members = store.category(category.id).members
    assert [m.kind for m in members] == ["phone", "id", "name"]
    with pytest.raises(ValueError):
        store.add_member(category.id, "09121234567")


def test_targets_are_unique_and_keep_order(store):
    category = store.add_category("مشتریان")
    store.add_member(category.id, "09121234567")
    store.add_member(category.id, "09127654321")
    assert store.targets(category.id) == ["09121234567", "09127654321"]
    assert store.targets("missing") == []


def test_member_delete_and_category_delete(store):
    category = store.add_category("تست")
    member = store.add_member(category.id, "09121234567")
    assert store.delete_member(category.id, member.id) is True
    assert store.category(category.id).members == []
    assert store.delete_category(category.id) is True
    assert store.categories() == []


def test_detect_kind():
    assert detect_kind("+98 935 111 2233") == "phone"
    assert detect_kind("c0A1B2C3D4") == "id"
    assert detect_kind("سارا محمدی") == "name"
