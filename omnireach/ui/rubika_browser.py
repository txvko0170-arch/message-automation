"""The Rubika web app, embedded in the main window.

Qt WebEngine (Chromium) draws the page inside the app, so there is no
separate browser window and nothing to download at first start.  The
session is kept in the app data directory, so the user stays logged in
after a restart.

The GUI thread sends one task at a time and gets the result through a
callback, so the window never freezes.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import QPoint, Qt, QTimer, QUrl, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ..core.workflow import default_steps
from .web_scripts import (
    DIALOG_CHECK_JS,
    DUMP_JS,
    FILL_FORM_JS,
    FIND_CLICK_JS,
    PICK_INIT_JS,
    PICK_STOP_JS,
    PROBE_JS,
    SEND_BODY,
    STEP_MS,
    TASK_WRAPPER,
    WORKFLOW_INIT_JS,
)
from .widgets import make_button

RUBIKA_URL = "https://web.rubika.ir/"
PROBE_TIMEOUT = 20.0


def _body(script: str, **values: str) -> str:
    """Fill the JSON placeholders of a task body."""
    for key, value in values.items():
        script = script.replace(f"__{key}__", json.dumps(value, ensure_ascii=False))
    return script


class RubikaBrowser(QWidget):
    """Frame with back/forward buttons, the page, and the task runner."""

    log = Signal(str)
    load_state = Signal(bool)
    progress = Signal(int)
    address = Signal(str)
    pick_finished = Signal(dict)  # Select/Inspect result: selector or cancelled
    picking_changed = Signal(bool)

    def __init__(self, data_dir: Path, parent: QWidget | None = None):
        super().__init__(parent)
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self._view = None
        self._tasks: dict[int, QTimer] = {}
        self._job: dict[str, Any] | None = None
        self._pick: dict[str, Any] | None = None
        self._build()

    # ---------------------------------------------------------------- widgets
    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        bar = QWidget()
        bar.setObjectName("browserBar")
        bar_layout = QHBoxLayout(bar)
        bar_layout.setContentsMargins(10, 6, 10, 6)
        bar_layout.setSpacing(6)

        self.home_button = make_button("خانه", tooltip="باز کردن صفحه اصلی روبیکا")
        self.reload_button = make_button("بارگذاری مجدد")
        self.pick_button = make_button(
            "انتخاب المان (Select/Inspect)",
            tooltip="روی این دکمه بزنید. در صفحه با کلیک چپ عادی جابه‌جا شوید؛ بعد روی المانی که می‌خواهید کلیک راست کنید و اکشن را از منو انتخاب کنید. برنامه انتخابگر CSS و اکشن را در مرحله ورک‌فلو ذخیره می‌کند.",
        )
        self.pick_button.setCheckable(True)
        self.dump_button = make_button("ذخیره ساختار صفحه", tooltip="برای عیب‌یابی ابزارها")
        self.address_label = QLabel("web.rubika.ir")
        self.address_label.setObjectName("muted")
        self.address_label.setTextInteractionFlags(Qt.TextSelectableByMouse)

        bar_layout.addWidget(self.home_button)
        bar_layout.addWidget(self.reload_button)
        bar_layout.addWidget(self.pick_button)
        bar_layout.addWidget(self.dump_button)
        bar_layout.addWidget(self.address_label, 1)
        layout.addWidget(bar)

        try:
            from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
            from PySide6.QtWebEngineWidgets import QWebEngineView
        except Exception as exc:  # noqa: BLE001 - missing Qt WebEngine
            message = QLabel(
                "نمایشگر داخلی روبیکا بارگذاری نشد.\n"
                "فایل‌های Qt WebEngine نصب نیستند. برنامه را دوباره نصب کنید.\n"
                f"جزئیات: {exc}"
            )
            message.setObjectName("notice")
            message.setWordWrap(True)
            message.setAlignment(Qt.AlignCenter)
            layout.addWidget(message, 1)
            self.home_button.setEnabled(False)
            self.reload_button.setEnabled(False)
            self.pick_button.setEnabled(False)
            self.dump_button.setEnabled(False)
            return

        web_dir = self.data_dir / "web"
        web_dir.mkdir(parents=True, exist_ok=True)
        profile = QWebEngineProfile("omnireach", self)
        profile.setPersistentStoragePath(str(web_dir / "storage"))
        profile.setCachePath(str(web_dir / "cache"))
        try:
            profile.setPersistentCookiesPolicy(
                QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies
            )
        except AttributeError:
            pass

        page = QWebEnginePage(profile, self)
        self._view = QWebEngineView(self)
        self._view.setPage(page)
        layout.addWidget(self._view, 1)

        self._view.loadFinished.connect(self.load_state.emit)
        self._view.loadProgress.connect(self.progress.emit)
        self._view.urlChanged.connect(lambda url: self.address.emit(url.toString()))
        self.home_button.clicked.connect(self.home)
        self.reload_button.clicked.connect(self.reload)
        self.dump_button.clicked.connect(self.save_page_structure)
        self.pick_button.clicked.connect(self._toggle_pick)
        self.picking_changed.connect(self._on_picking_changed)
        self.home()

    # ------------------------------------------------------------------ state
    @property
    def available(self) -> bool:
        """True when the embedded browser could be created."""
        return self._view is not None

    @property
    def current_url(self) -> str:
        if self._view is None:
            return ""
        return self._view.url().toString()

    # ---------------------------------------------------------------- actions
    def home(self) -> None:
        if self._view is not None:
            self._view.load(QUrl(RUBIKA_URL))

    def reload(self) -> None:
        if self._view is not None:
            self._view.reload()

    def probe(self, callback: Callable[[dict[str, Any] | None], None]) -> None:
        """Read the page state: url, title, and whether a message box exists."""
        if self._view is None:
            callback(None)
            return
        try:
            self._view.page().runJavaScript(PROBE_JS, 0, _as_dict(callback))
        except Exception:  # noqa: BLE001 - page may be gone
            callback(None)

    def send_message(
        self, target: str, text: str, callback: Callable[[bool, str], None]
    ) -> None:
        """Open the chat of ``target``, type ``text`` and press Enter."""
        self._run_task(_body(SEND_BODY, TARGET=target, TEXT=text), callback, timeout=150)

    def add_contact(
        self,
        name: str,
        phone: str,
        callback: Callable[[bool, str], None],
        step_ms: int = STEP_MS,
        steps: list[dict[str, Any]] | None = None,
    ) -> None:
        """Run the contact workflow step by step with real mouse clicks."""
        if self._view is None:
            callback(False, "مرورگر داخلی در دسترس نیست.")
            return
        if steps is None:
            steps = [step.to_dict() for step in default_steps()]
        enabled = [dict(step) for step in steps if step.get("enabled", True)]
        if not enabled:
            callback(False, "هیچ مرحله‌ای در ورک‌فلو فعال نیست. در تنظیمات ورک‌فلو مراحل را فعال کنید.")
            return
        job: dict[str, Any] = {
            "name": name,
            "phone": phone,
            "steps": enabled,
            "index": 0,
            "step": max(400, int(step_ms)),
            "callback": callback,
        }
        self._job = job
        self._run_js(WORKFLOW_INIT_JS, lambda _result: self._contact_step(job))

    # ------------------------------------------------------ contact workflow
    def _contact_step(self, job: dict[str, Any]) -> None:
        if self._job is not job:
            return
        if job["index"] >= len(job["steps"]):
            self._run_js(
                DIALOG_CHECK_JS, lambda result: self._contact_done(job, result)
            )
            return
        step = job["steps"][job["index"]]
        action = str(step.get("action") or "")
        value = str(step.get("value") or "")
        if action == "fill_form":
            script = _body(FILL_FORM_JS, NAME=job["name"], PHONE=job["phone"])
            self._run_js(script, lambda result: self._after_fill(job, step, result))
        elif action in ("click_fab", "click_text", "click_form_button"):
            script = _body(
                FIND_CLICK_JS,
                ACTION=action,
                VALUE=value,
                SELECTOR=str(step.get("selector") or ""),
            )
            self._run_js(script, lambda result: self._after_find(job, step, result))
        else:
            job["index"] += 1
            self._contact_step(job)

    def _after_fill(
        self, job: dict[str, Any], step: dict[str, Any], result: Any
    ) -> None:
        if self._job is not job:
            return
        if not isinstance(result, dict) or not result.get("ok"):
            detail = (result or {}).get("detail") if isinstance(result, dict) else None
            self._finish_job(
                job,
                False,
                f"مرحله «{step.get('title') or 'پر کردن فرم'}» انجام نشد: {detail or 'پاسخ صفحه نامشخص بود.'}",
            )
            return
        job["index"] += 1
        QTimer.singleShot(max(300, job["step"] // 2), lambda: self._contact_step(job))

    def _after_find(
        self, job: dict[str, Any], step: dict[str, Any], result: Any
    ) -> None:
        if self._job is not job:
            return
        title = str(step.get("title") or "کلیک")
        if not isinstance(result, dict) or not result.get("ok"):
            detail = (result or {}).get("detail") if isinstance(result, dict) else None
            self._finish_job(
                job,
                False,
                f"مرحله «{title}» انجام نشد: {detail or 'پاسخ صفحه نامشخص بود.'}",
            )
            return
        x = float(result.get("x") or 0)
        y = float(result.get("y") or 0)
        if self._click_real(x, y):
            QTimer.singleShot(job["step"], lambda: self._after_click(job))
            return
        # Fall back to a script click when Qt cannot send the mouse event.
        script = (
            "(function () { if (window.__omniClickLast) { window.__omniClickLast(); "
            "return {ok: true}; } return {ok: false}; })()"
        )
        self._run_js(script, lambda _result: self._after_click(job))

    def _after_click(self, job: dict[str, Any]) -> None:
        if self._job is not job:
            return
        job["index"] += 1
        self._contact_step(job)

    def _contact_done(self, job: dict[str, Any], result: Any) -> None:
        if self._job is not job:
            return
        if not isinstance(result, dict):
            self._finish_job(job, False, "وضعیت پنجره از صفحه خوانده نشد.")
            return
        if result.get("open"):
            text = str(result.get("detail") or "").strip()
            self._finish_job(
                job,
                False,
                "پنجره «افزودن مخاطب جدید» بسته نشد (احتمالاً شماره تکراری است). متن پنجره: "
                + text,
            )
            return
        self._finish_job(
            job,
            True,
            f"مخاطب {job['name']} ({job['phone']}) در روبیکا ثبت شد.",
        )

    def _finish_job(self, job: dict[str, Any], ok: bool, detail: str) -> None:
        if self._job is job:
            self._job = None
        job["callback"](ok, detail)

    def _click_real(self, x: float, y: float) -> bool:
        """Send a real left mouse click to the page at ``(x, y)``."""
        if self._view is None:
            return False
        try:
            from PySide6.QtTest import QTest

            QTest.mouseClick(
                self._view,
                Qt.LeftButton,
                Qt.NoModifier,
                QPoint(int(round(x)), int(round(y))),
                25,
            )
            return True
        except Exception:  # noqa: BLE001 - QtTest missing or widget gone
            return False

    def _run_js(
        self,
        script: str,
        callback: Callable[[Any], None],
        timeout: float = 15.0,
    ) -> None:
        """Run one synchronous script and return its JSON result."""
        if self._view is None:
            callback(None)
            return
        page = self._view.page()
        state = {"done": False}
        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.setInterval(max(1000, int(timeout * 1000)))

        def finish(result: Any) -> None:
            if state["done"]:
                return
            state["done"] = True
            timer.stop()
            timer.deleteLater()
            self._tasks.pop(id(timer), None)
            callback(_loads(result))

        timer.timeout.connect(lambda: finish(None))
        self._tasks[id(timer)] = timer
        try:
            page.runJavaScript(script, 0, finish)
        except Exception:  # noqa: BLE001 - page may be gone
            state["done"] = True
            timer.stop()
            timer.deleteLater()
            self._tasks.pop(id(timer), None)
            callback(None)
            return
        timer.start()

    # ------------------------------------------------------------ pick element
    @property
    def picking(self) -> bool:
        """True while Select/Inspect mode is waiting for a right click in the page."""
        return self._pick is not None

    def _toggle_pick(self, _checked: bool = False) -> None:
        if self._pick is not None:
            self.cancel_pick()
        else:
            self.start_pick()

    def _on_picking_changed(self, active: bool) -> None:
        self.pick_button.blockSignals(True)
        self.pick_button.setChecked(active)
        self.pick_button.blockSignals(False)
        self.pick_button.setText(
            "لغو انتخاب المان" if active else "انتخاب المان (Select/Inspect)"
        )

    def start_pick(self, timeout: float = 180.0) -> None:
        """Let the user right-click one element of the page and choose its action."""
        if self._view is None:
            self.log.emit("مرورگر داخلی در دسترس نیست.")
            self.picking_changed.emit(False)
            return
        self._end_pick()
        state = {"done": False, "started": time.monotonic(), "timeout": timeout}
        timer = QTimer(self)
        timer.setInterval(200)

        def finish(data: dict[str, Any]) -> None:
            if state["done"]:
                return
            self._end_pick()
            self.pick_finished.emit(data)

        def read(result: Any) -> None:
            data = _loads(result)
            if state["done"] or not isinstance(data, dict) or not data.get("done"):
                return
            finish(data)

        def poll() -> None:
            if state["done"] or self._view is None:
                return
            if time.monotonic() - state["started"] > timeout:
                finish(
                    {
                        "done": True,
                        "cancelled": True,
                        "selector": "",
                        "detail": "زمان انتخاب المان تمام شد.",
                    }
                )
                return
            try:
                self._view.page().runJavaScript("window.__omniPick || null", 0, read)
            except Exception:  # noqa: BLE001 - page may be gone
                finish(
                    {
                        "done": True,
                        "cancelled": True,
                        "selector": "",
                        "detail": "ارتباط با صفحه قطع شد.",
                    }
                )

        timer.timeout.connect(poll)
        self._tasks[id(timer)] = timer
        self._pick = {"timer": timer, "state": state}
        self._run_js(PICK_INIT_JS, lambda _result: poll())
        timer.start()
        self.picking_changed.emit(True)

    def cancel_pick(self) -> None:
        """Leave Select/Inspect mode without a result."""
        if self._pick is None:
            return
        self._end_pick()
        self.pick_finished.emit(
            {
                "done": True,
                "cancelled": True,
                "selector": "",
                "detail": "انتخاب المان لغو شد.",
            }
        )

    def _end_pick(self) -> None:
        pick = self._pick
        if pick is None:
            return
        self._pick = None
        pick["state"]["done"] = True
        timer = pick["timer"]
        timer.stop()
        timer.deleteLater()
        self._tasks.pop(id(timer), None)
        self._run_js(PICK_STOP_JS, lambda _result: None)
        self.picking_changed.emit(False)

    def save_page_structure(self) -> None:
        """Write the visible elements of the page to a JSON file."""
        if self._view is None:
            self.log.emit("مرورگر داخلی در دسترس نیست.")
            return

        def done(result: Any) -> None:
            if not isinstance(result, dict):
                self.log.emit("ساختار صفحه خوانده نشد.")
                return
            target = self.data_dir / "page-structure.json"
            try:
                target.write_text(
                    json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
                )
            except OSError as exc:
                self.log.emit(f"فایل ساختار صفحه نوشته نشد: {exc}")
                return
            self.log.emit(
                f"ساختار صفحه در این فایل ذخیره شد: {target} "
                f"({len(result.get('elements') or [])} المان)"
            )

        try:
            self._view.page().runJavaScript(DUMP_JS, 0, done)
        except Exception:  # noqa: BLE001
            self.log.emit("ساختار صفحه خوانده نشد.")

    # ------------------------------------------------------------- task runner
    def _run_task(
        self,
        body: str,
        callback: Callable[[bool, str], None],
        timeout: float = 120.0,
    ) -> None:
        """Run one async script body and report ``(ok, detail)``.

        Qt WebEngine does not wait for promises, so the script writes its
        result on ``window.__omni`` and we poll it from here.
        """
        if self._view is None:
            callback(False, "مرورگر داخلی در دسترس نیست.")
            return

        page = self._view.page()
        wrapper = TASK_WRAPPER.replace("__BODY__", body)
        try:
            page.runJavaScript(wrapper)
        except Exception as exc:  # noqa: BLE001
            callback(False, f"اجرای دستور در صفحه ممکن نشد: {exc}")
            return

        timer = QTimer(self)
        timer.setInterval(700)
        started = time.monotonic()
        state = {"closed": False}

        def finish(ok: bool, detail: str) -> None:
            if state["closed"]:
                return
            state["closed"] = True
            timer.stop()
            timer.deleteLater()
            self._tasks.pop(id(timer), None)
            callback(ok, detail)

        def on_result(result: Any) -> None:
            data = _loads(result)
            if not isinstance(data, dict) or not data.get("done"):
                return
            ok = bool(data.get("ok"))
            detail = str(data.get("detail") or data.get("step") or "").strip()
            finish(ok, detail or ("انجام شد." if ok else "صفحه دلیل را برنگرداند."))

        def poll() -> None:
            if state["closed"]:
                return
            if time.monotonic() - started > timeout:
                finish(False, "پاسخ صفحه در زمان مقرر نرسید.")
                return
            try:
                page.runJavaScript("JSON.stringify(window.__omni || null)", 0, on_result)
            except Exception:  # noqa: BLE001
                finish(False, "ارتباط با صفحه قطع شد.")

        timer.timeout.connect(poll)
        self._tasks[id(timer)] = timer
        timer.start()
        QTimer.singleShot(300, poll)

    # --------------------------------------------------------------- lifecycle
    def shutdown(self) -> None:
        self._job = None
        pick = self._pick
        if pick is not None:
            pick["state"]["done"] = True
            timer = pick["timer"]
            timer.stop()
            timer.deleteLater()
            self._tasks.pop(id(timer), None)
            self._pick = None
        for timer in list(self._tasks.values()):
            timer.stop()
            timer.deleteLater()
        self._tasks.clear()


def _loads(result: Any) -> Any:
    if isinstance(result, (dict, list)):
        return result
    if not isinstance(result, str) or not result.strip():
        return None
    try:
        return json.loads(result)
    except json.JSONDecodeError:
        return None


def _as_dict(
    callback: Callable[[dict[str, Any] | None], None]
) -> Callable[[Any], None]:
    def wrapper(result: Any) -> None:
        data = _loads(result)
        callback(data if isinstance(data, dict) else None)

    return wrapper
