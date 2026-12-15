"""User-editable workflow of the contact registration.

The workflow is a list of steps.  Each step has an action and a value:

* ``click_fab``: click a round button.  ``value`` is an optional CSS selector;
  when it is empty the script finds the floating blue button itself.

Every click step also has a ``selector`` field.  It is a CSS selector that the
user picks from the page with the «انتخاب المان» (Select/Inspect) button.  In
that mode the user right-clicks an element and chooses its action from the
menu.  When ``selector`` is set, the step clicks that element and the
automatic finder is skipped.
* ``click_text``: click an element with a text, for example «پیام جدید» in the
  menu that opens from the pencil button.
* ``fill_form``: write the contact name and phone in the «افزودن مخاطب جدید»
  window.
* ``click_form_button``: click a button inside that window, for example
  «افزودن».

The user can edit the value of every step and can disable a step.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .storage import JsonStore

# Action of a workflow step that clicks or fills something.  The keys match the
# items of the right-click menu of Select/Inspect.
ACTION_LABELS: dict[str, str] = {
    "click_fab": "کلیک روی دکمه یا آیکون",
    "click_text": "کلیک روی متن یا گزینه منو",
    "click_form_button": "کلیک روی دکمه فرم",
    "fill_form": "پر کردن فرم (خودکار)",
}
CLICK_ACTIONS: tuple[str, ...] = ("click_fab", "click_text", "click_form_button")


@dataclass
class WorkflowStep:
    """One step of the contact registration workflow."""

    id: str
    title: str
    action: str
    value: str = ""
    enabled: bool = True
    hint: str = ""
    selector: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "action": self.action,
            "value": self.value,
            "enabled": self.enabled,
            "hint": self.hint,
            "selector": self.selector,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any], default: "WorkflowStep | None" = None) -> "WorkflowStep":
        base = default
        return cls(
            id=str(data.get("id") or (base.id if base else "")),
            title=str(data.get("title") or (base.title if base else "")),
            action=str(data.get("action") or (base.action if base else "")),
            value=str(data.get("value", base.value if base else "") or ""),
            enabled=bool(data.get("enabled", base.enabled if base else True)),
            hint=str(data.get("hint") or (base.hint if base else "")),
            selector=str(data.get("selector", base.selector if base else "") or ""),
        )


DEFAULT_STEPS: list[dict[str, str | bool]] = [
    {
        "id": "pencil",
        "title": "۱. زدن دکمه مداد (گفتگوی جدید)",
        "action": "click_fab",
        "value": "",
        "enabled": True,
        "hint": "اختیاری: انتخابگر CSS این دکمه. اگر خالی باشد خودش دکمه گرد آبی را پیدا می‌کند. برای پر کردن دقیق، دکمه «انتخاب المان از صفحه» را بزنید، در صفحه روبیکا روی مداد کلیک راست کنید و اکشن را از منو انتخاب کنید.",
    },
    {
        "id": "new_message",
        "title": "۲. انتخاب «پیام جدید» از منو",
        "action": "click_text",
        "value": "پیام جدید",
        "enabled": True,
        "hint": "متنی که روی گزینه منو نوشته شده است. اگر متن در روبیکا عوض شد، اینجا اصلاح کنید. یا با دکمه «انتخاب المان از صفحه» روی همان گزینه کلیک راست کنید و اکشن را از منو انتخاب کنید.",
    },
    {
        "id": "plus",
        "title": "۳. زدن دکمه + (افزودن مخاطب)",
        "action": "click_fab",
        "value": "",
        "enabled": True,
        "hint": "اختیاری: انتخابگر CSS این دکمه. اگر خالی باشد خودش دکمه گرد آبی را پیدا می‌کند. برای پر کردن دقیق، دکمه «انتخاب المان از صفحه» را بزنید، در صفحه روبیکا روی + کلیک راست کنید و اکشن را از منو انتخاب کنید.",
    },
    {
        "id": "fill",
        "title": "۴. پر کردن نام و شماره در فرم",
        "action": "fill_form",
        "value": "",
        "enabled": True,
        "hint": "این مرحله خودکار است. نام و شماره از لیست خوانده می‌شود و چیزی برای تغییر ندارد.",
    },
    {
        "id": "submit",
        "title": "۵. زدن دکمه «افزودن»",
        "action": "click_form_button",
        "value": "افزودن",
        "enabled": True,
        "hint": "متن دکمه داخل پنجره «افزودن مخاطب جدید». یا با دکمه «انتخاب المان از صفحه» روی همان دکمه کلیک راست کنید و اکشن را از منو انتخاب کنید.",
    },
]


def default_steps() -> list[WorkflowStep]:
    return [WorkflowStep.from_dict(dict(item)) for item in DEFAULT_STEPS]


class WorkflowStore:
    """Reads and writes the workflow steps in ``workflow.json``."""

    def __init__(self, path: Path):
        self._store = JsonStore(path, lambda: {"version": 1, "steps": []})

    def steps(self) -> list[WorkflowStep]:
        saved = self._store.data.get("steps") or []
        defaults = {str(item["id"]): WorkflowStep.from_dict(dict(item)) for item in DEFAULT_STEPS}
        found: dict[str, WorkflowStep] = {}
        for item in saved:
            if not isinstance(item, dict):
                continue
            step_id = str(item.get("id") or "")
            base = defaults.get(step_id)
            if base is None or step_id in found:
                continue
            found[step_id] = WorkflowStep.from_dict(item, base)
        result: list[WorkflowStep] = []
        for item in DEFAULT_STEPS:
            step_id = str(item["id"])
            result.append(found.get(step_id, defaults[step_id]))
        return result

    def save(self, steps: list[WorkflowStep]) -> None:
        self._store.data["steps"] = [step.to_dict() for step in steps]
        self._store.save()

    def reset(self) -> list[WorkflowStep]:
        steps = default_steps()
        self.save(steps)
        return steps

    def as_dicts(self) -> list[dict[str, Any]]:
        return [step.to_dict() for step in self.steps()]
