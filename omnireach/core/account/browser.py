"""Browser driver for the user's own Rubika account.

Design rules:

* The login is done by the user, in a visible browser window.  This module
  never reads, guesses or stores the login code or the password.
* One browser profile lives in the app data directory, so the session
  survives a restart.
* Every browser action runs on one background thread, because the
  Playwright sync API must be used from the thread that started it.
* The GUI never blocks: it sends jobs and reads :meth:`AccountBrowser.status`.
"""

from __future__ import annotations

import itertools
import json
import os
import queue
import threading
import time
from pathlib import Path
from typing import Any, Callable

from ..logs import LogService
from ..models import utc_now_iso
from ..transport import TransportError
from .selectors import WebSelectors

DEFAULT_LOGIN_TIMEOUT = 600.0
DEFAULT_SEND_TIMEOUT = 150.0


class AccountError(TransportError):
    """A browser problem, with a message that is safe to show to the user."""


def _now() -> str:
    return utc_now_iso()


# --------------------------------------------------------------------- setup
def _driver_command() -> list[str] | None:
    """Command that runs the Playwright driver CLI, or ``None`` if absent."""
    try:
        from playwright._impl._driver import compute_driver_executable

        driver = compute_driver_executable()
    except Exception:  # noqa: BLE001 - any import problem means "not available"
        return None
    if isinstance(driver, (tuple, list)):
        return [str(part) for part in driver]
    return None


def chromium_status() -> tuple[bool, str]:
    """Return ``(installed, message)`` for the Chromium download."""
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(_browsers_dir()))
    try:
        from playwright.sync_api import sync_playwright
    except Exception:  # noqa: BLE001
        return False, "کتابخانه Playwright نصب نیست."

    command = _driver_command()
    if command is None:
        return False, "فایل اجرایی Playwright پیدا نشد."

    try:
        with sync_playwright() as playwright:
            path = playwright.chromium.executable_path
        if path and Path(path).exists():
            return True, "مرورگر Chromium نصب است."
        return False, "مرورگر Chromium نصب نشده است."
    except Exception as exc:  # noqa: BLE001
        return False, f"وضعیت مرورگر خوانده نشد: {exc}"


def install_chromium(progress: Callable[[str], None] | None = None, timeout: float = 900.0) -> str:
    """Download Chromium with the bundled driver.  Returns the last output."""
    import subprocess

    command = _driver_command()
    if command is None:
        raise AccountError("Playwright نصب نیست. «نصب پیش‌نیاز مرورگر» را دوباره اجرا کنید.")
    env = dict(os.environ)
    env.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(_browsers_dir()))
    if progress:
        progress("در حال دانلود مرورگر Chromium… این کار چند دقیقه طول می‌کشد.")
    try:
        process = subprocess.run(
            [*command, "install", "chromium"],
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise AccountError("دانلود مرورگر بیش از حد طول کشید. اتصال اینترنت را بررسی کنید.") from exc
    output = ((process.stdout or "") + (process.stderr or "")).strip()
    if process.returncode != 0:
        tail = output.splitlines()[-3:] if output else []
        raise AccountError("نصب مرورگر ناموفق بود.\n" + "\n".join(tail))
    if progress:
        progress("مرورگر Chromium نصب شد.")
    return output


def _browsers_dir() -> Path:
    """Where Chromium is downloaded, kept inside the app data directory."""
    override = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
    if override:
        return Path(override)
    base = os.environ.get("OMNIREACH_DATA_DIR")
    if base:
        return Path(base) / "browsers"
    appdata = os.environ.get("APPDATA")
    root = Path(appdata) / "OmniReach" if appdata else Path.home() / ".omnireach"
    return root / "browsers"


# ------------------------------------------------------------------- browser
class AccountBrowser:
    """Owns one browser profile and runs jobs for the user's own account."""

    def __init__(
        self,
        data_dir: Path,
        logger: LogService | None = None,
        selectors: WebSelectors | None = None,
        headless: bool = False,
        login_timeout: float = DEFAULT_LOGIN_TIMEOUT,
    ):
        self.dir = Path(data_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.profile_dir = self.dir / "profile"
        self.selectors_path = self.dir / "selectors.json"
        self._selectors = selectors or WebSelectors.load(self.selectors_path)
        self._headless = headless
        self._log = logger
        self._login_timeout = login_timeout

        self._queue: "queue.Queue[dict[str, Any]]" = queue.Queue()
        self._results: dict[int, dict[str, Any]] = {}
        self._cond = threading.Condition()
        self._ids = itertools.count(1)
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._manual_login = False
        self._logged_in = False
        self._context = None
        self._playwright = None
        self._status: dict[str, Any] = {
            "state": "idle",
            "message": "حساب شخصی متصل نیست.",
            "account": {},
            "chats": [],
            "last_error": "",
            "updated": _now(),
        }

    # --------------------------------------------------------------- state
    @property
    def selectors(self) -> WebSelectors:
        return self._selectors

    @property
    def is_logged_in(self) -> bool:
        return self._logged_in

    @property
    def is_busy(self) -> bool:
        return self._status.get("state") in ("starting", "waiting_login", "working")

    def status(self) -> dict[str, Any]:
        with self._cond:
            data = dict(self._status)
            data["account"] = dict(self._status.get("account") or {})
            data["chats"] = list(self._status.get("chats") or [])
        return data

    def _set_status(self, state: str, message: str, **extra: Any) -> None:
        with self._cond:
            self._status.update({"state": state, "message": message, "updated": _now()})
            for key, value in extra.items():
                self._status[key] = value
            self._cond.notify_all()

    def _warn(self, message: str, level: str = "INFO") -> None:
        if self._log:
            try:
                self._log.log(level, message)
            except Exception:  # noqa: BLE001 - logging must never break the browser
                pass

    # ---------------------------------------------------------------- jobs
    def submit(self, kind: str, **payload: Any) -> int:
        """Queue one job and return its id."""
        self._ensure_thread()
        job_id = next(self._ids)
        self._queue.put({"id": job_id, "kind": kind, **payload})
        return job_id

    def wait(self, job_id: int, timeout: float = DEFAULT_SEND_TIMEOUT) -> Any:
        """Block until the job ends; return its data or raise :class:`AccountError`."""
        with self._cond:
            ready = self._cond.wait_for(lambda: job_id in self._results, timeout=timeout)
            result = self._results.pop(job_id, None)
        if not ready or result is None:
            raise AccountError("پاسخ مرورگر در زمان مقرر نرسید.")
        if not result.get("ok"):
            raise AccountError(str(result.get("error") or "خطای نامشخص مرورگر"))
        return result.get("data")

    def _ensure_thread(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="omnireach-browser", daemon=True)
        self._thread.start()

    def _finish(self, job: dict[str, Any], payload: dict[str, Any]) -> None:
        with self._cond:
            self._results[job["id"]] = payload
            self._cond.notify_all()

    def _loop(self) -> None:
        try:
            from playwright.sync_api import sync_playwright
        except Exception:  # noqa: BLE001 - missing dependency
            self._fail_all("کتابخانه Playwright نصب نیست. «نصب پیش‌نیاز مرورگر» را اجرا کنید.")
            return

        os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(_browsers_dir()))
        try:
            self._playwright = sync_playwright().start()
        except Exception as exc:  # noqa: BLE001
            self._fail_all(f"مرورگر آماده نشد: {exc}")
            return

        try:
            while not self._stop.is_set():
                try:
                    job = self._queue.get(timeout=0.4)
                except queue.Empty:
                    continue
                if job["kind"] == "close":
                    self._finish(job, {"ok": True, "data": True})
                    break
                try:
                    data = self._handle(job)
                    self._finish(job, {"ok": True, "data": data})
                except AccountError as exc:
                    self._report_failure(str(exc))
                    self._finish(job, {"ok": False, "error": str(exc)})
                except Exception as exc:  # noqa: BLE001 - browser errors are user facing
                    message = f"خطای مرورگر: {exc}"
                    self._report_failure(message)
                    self._finish(job, {"ok": False, "error": message})
        finally:
            self._close_context()
            try:
                if self._playwright is not None:
                    self._playwright.stop()
            except Exception:  # noqa: BLE001
                pass

    def _report_failure(self, message: str) -> None:
        """Show a failed job in the status line without losing the login state."""
        if self._status.get("state") in ("starting", "waiting_login"):
            self._set_status("error", message, last_error=message)
        else:
            self._set_status(
                "logged_in" if self._logged_in else "idle", message, last_error=message
            )
        self._warn(message, "ERROR")

    def _fail_all(self, message: str) -> None:
        self._set_status("error", message)
        self._warn(message, "ERROR")
        with self._cond:
            self._cond.notify_all()

    # ------------------------------------------------------------- dispatch
    def _handle(self, job: dict[str, Any]) -> Any:
        kind = job["kind"]
        if kind == "login":
            return self._job_login(str(job.get("phone") or ""))
        if kind == "confirm":
            return self._job_confirm()
        if kind == "chats":
            return self._job_chats()
        if kind == "send":
            return self._job_send(str(job.get("target") or ""), str(job.get("text") or ""))
        if kind == "snapshot":
            return self._job_snapshot()
        if kind == "logout":
            return self._job_logout()
        raise AccountError(f"کار ناشناخته: {kind}")

    # --------------------------------------------------------------- browser
    def _page(self):
        if self._context is None:
            self._set_status("starting", "در حال باز کردن مرورگر…")
            try:
                self._context = self._playwright.chromium.launch_persistent_context(
                    user_data_dir=str(self.profile_dir),
                    headless=self._headless,
                    viewport={"width": 1280, "height": 860},
                    args=["--disable-blink-features=AutomationControlled"],
                )
            except Exception as exc:  # noqa: BLE001
                raise AccountError(
                    "مرورگر باز نشد. اگر Chromium نصب نیست، دکمه «نصب پیش‌نیاز مرورگر» را بزنید.\n"
                    f"جزئیات: {exc}"
                ) from exc

        pages = [page for page in self._context.pages if not page.is_closed()]
        page = pages[0] if pages else self._context.new_page()
        if not page.url or page.url == "about:blank":
            try:
                page.goto(self._selectors.url, wait_until="domcontentloaded", timeout=60_000)
            except Exception as exc:  # noqa: BLE001
                raise AccountError(f"صفحه روبیکا باز نشد. اتصال اینترنت را بررسی کنید.\nجزئیات: {exc}")
        return page

    def _close_context(self) -> None:
        if self._context is not None:
            try:
                self._context.close()
            except Exception:  # noqa: BLE001
                pass
            self._context = None

    # ------------------------------------------------------------ DOM helpers
    def _first_visible(self, page, group: str):
        for selector in self._selectors.get(group):
            try:
                locator = page.locator(selector)
                if locator.count() == 0:
                    continue
                first = locator.first
                if first.is_visible(timeout=1200):
                    return first
            except Exception:  # noqa: BLE001 - a bad selector must not stop the search
                continue
        return None

    def _fill_first(self, page, group: str, value: str) -> bool:
        element = self._first_visible(page, group)
        if element is None:
            return False
        try:
            element.click(timeout=3000)
            element.fill(value, timeout=3000)
            return True
        except Exception:  # noqa: BLE001 - contenteditable elements reject fill()
            try:
                element.type(value, delay=40, timeout=5000)
                return True
            except Exception:  # noqa: BLE001
                return False

    def _detect_logged_in(self, page) -> bool:
        if self._manual_login or self._logged_in:
            return True
        for selector in self._selectors.get("logged_in"):
            try:
                locator = page.locator(selector)
                if locator.count() and locator.first.is_visible(timeout=800):
                    return True
            except Exception:  # noqa: BLE001
                continue
        for group in ("composer", "search_input"):
            if self._first_visible(page, group) is not None:
                return True
        return False

    def _mark_logged_in(self, page) -> dict[str, Any]:
        account = {"title": "", "url": "", "since": _now()}
        try:
            account["title"] = page.title() or ""
            account["url"] = page.url or ""
        except Exception:  # noqa: BLE001
            pass
        self._logged_in = True
        self._set_status("logged_in", "ورود به حساب انجام شد.", account=account)
        self._warn("ورود به حساب شخصی روبیکا انجام شد", "SUCCESS")
        return account

    def _require_login(self, page) -> None:
        if not self._detect_logged_in(page):
            self._logged_in = False
            self._set_status("idle", "حساب شخصی وارد نشده است.")
            raise AccountError("ابتدا در همین صفحه، ورود به حساب را کامل کنید.")

    # ------------------------------------------------------------------ jobs
    def _job_login(self, phone: str) -> dict[str, Any]:
        page = self._page()
        try:
            page.bring_to_front()
        except Exception:  # noqa: BLE001
            pass

        if self._detect_logged_in(page):
            return self._mark_logged_in(page)

        filled = self._fill_first(page, "phone_input", phone) if phone else False
        if filled:
            self._set_status(
                "waiting_login",
                "شماره در صفحه روبیکا وارد شد. «ادامه» را بزنید و کد پیامک‌شده را در مرورگر وارد کنید.",
            )
            submit = self._first_visible(page, "login_submit")
            if submit is not None:
                try:
                    submit.click(timeout=3000)
                except Exception:  # noqa: BLE001
                    pass
        else:
            self._set_status(
                "waiting_login",
                "مرورگر باز شد. شماره و کد ورود را در پنجره مرورگر وارد کنید.",
            )

        deadline = time.time() + self._login_timeout
        while time.time() < deadline and not self._stop.is_set():
            if self._detect_logged_in(page):
                return self._mark_logged_in(page)
            try:
                page.wait_for_timeout(1500)
            except Exception:  # noqa: BLE001 - window closed
                break
        self._set_status("idle", "ورود کامل نشد. دوباره تلاش کنید.")
        raise AccountError("ورود در زمان مقرر کامل نشد. مرورگر باز است؛ کد را وارد کنید و دوباره تلاش کنید.")

    def _job_confirm(self) -> dict[str, Any]:
        self._manual_login = True
        page = self._page()
        return self._mark_logged_in(page)

    def _job_chats(self) -> list[dict[str, str]]:
        page = self._page()
        self._require_login(page)
        self._set_status("working", "در حال خواندن فهرست گفتگوها…")
        rows: list[dict[str, str]] = []
        seen: set[str] = set()
        for selector in self._selectors.get("chat_row"):
            try:
                locator = page.locator(selector)
                count = min(locator.count(), 40)
            except Exception:  # noqa: BLE001
                continue
            if not count:
                continue
            for index in range(count):
                try:
                    text = locator.nth(index).inner_text(timeout=2000)
                except Exception:  # noqa: BLE001
                    continue
                lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
                if not lines:
                    continue
                name = lines[0]
                if name in seen:
                    continue
                seen.add(name)
                rows.append({"name": name, "preview": " · ".join(lines[1:3])})
            if rows:
                break
        self._set_status("logged_in", f"{len(rows)} گفتگو خوانده شد.", chats=rows)
        return rows

    def _open_search_result(self, page, target: str) -> bool:
        wanted = "".join(ch for ch in target if ch.isdigit()) or target.strip()
        for selector in self._selectors.get("search_result"):
            try:
                locator = page.locator(selector)
                count = min(locator.count(), 8)
            except Exception:  # noqa: BLE001
                continue
            for index in range(count):
                item = locator.nth(index)
                try:
                    text = item.inner_text(timeout=1500)
                except Exception:  # noqa: BLE001
                    continue
                digits = "".join(ch for ch in (text or "") if ch.isdigit())
                if (wanted and wanted in digits) or (target and target in (text or "")):
                    try:
                        item.click(timeout=3000)
                        return True
                    except Exception:  # noqa: BLE001
                        continue
        return False

    def _job_send(self, target: str, text: str) -> str:
        if not target.strip():
            raise AccountError("مقصد پیام خالی است.")
        if not text.strip():
            raise AccountError("متن پیام خالی است.")

        page = self._page()
        self._require_login(page)
        try:
            page.bring_to_front()
        except Exception:  # noqa: BLE001
            pass
        self._set_status("working", f"در حال ارسال پیام به {target}…")

        if not self._fill_first(page, "search_input", target):
            self._set_status("logged_in", "کادر جست‌وجو پیدا نشد.")
            raise AccountError(
                "کادر جست‌وجوی روبیکا پیدا نشد. ساختار صفحه تغییر کرده است؛ "
                "«ذخیره ساختار صفحه» را بزنید و selectors.json را به‌روز کنید."
            )

        try:
            page.wait_for_timeout(2200)
        except Exception:  # noqa: BLE001
            pass

        if not self._open_search_result(page, target):
            try:
                page.keyboard.press("Enter")
                page.wait_for_timeout(2200)
            except Exception:  # noqa: BLE001
                pass

        if not self._fill_first(page, "composer", ""):
            self._set_status("logged_in", "کادر نوشتن پیام پیدا نشد.")
            raise AccountError(
                "کادر نوشتن پیام در صفحه روبیکا پیدا نشد. "
                "ساختار صفحه تغییر کرده است؛ selectors.json را به‌روز کنید."
            )

        try:
            page.keyboard.type(text, delay=55)
            page.wait_for_timeout(400)
            page.keyboard.press("Enter")
            page.wait_for_timeout(1800)
            composer = self._first_visible(page, "composer")
            if composer is not None:
                try:
                    if composer.inner_text(timeout=1500).strip():
                        raise AccountError("پیام ارسال نشد؛ کادر نوشتن خالی نشد.")
                except AccountError:
                    raise
                except Exception:  # noqa: BLE001
                    pass
        except AccountError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise AccountError(f"ارسال پیام در مرورگر ناموفق بود: {exc}") from exc

        message_id = f"web-{int(time.time() * 1000)}"
        self._set_status("logged_in", f"پیام به {target} ارسال شد.")
        self._warn(f"ارسال از حساب شخصی به {target} انجام شد", "SUCCESS")
        return message_id

    def _job_snapshot(self) -> dict[str, Any]:
        """Write the page structure to a file, to repair selectors."""
        page = self._page()
        script = """
        () => {
          const items = [];
          const collect = (node) => {
            const box = node.getBoundingClientRect();
            if (!box.width || !box.height) return;
            items.push({
              tag: node.tagName.toLowerCase(),
              type: node.getAttribute('type') || '',
              role: node.getAttribute('role') || '',
              placeholder: node.getAttribute('placeholder') || '',
              aria: node.getAttribute('aria-label') || '',
              name: node.getAttribute('name') || '',
              cls: (node.className && String(node.className).slice(0, 160)) || '',
              text: (node.innerText || '').trim().slice(0, 80),
            });
          };
          document.querySelectorAll('input, textarea, button, [contenteditable="true"], [role="button"]')
            .forEach(collect);
          return {url: location.href, title: document.title, items: items.slice(0, 400)};
        }
        """
        try:
            data = page.evaluate(script)
        except Exception as exc:  # noqa: BLE001
            raise AccountError(f"ساختار صفحه خوانده نشد: {exc}") from exc
        data["saved_at"] = _now()
        path = self.dir / "page-structure.json"
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"path": str(path), "items": len(data.get("items", []))}

    def _job_logout(self) -> bool:
        self._logged_in = False
        self._manual_login = False
        self._stop_flag_reset()
        self._close_context()
        self._set_status("idle", "از حساب خارج شد.", account={}, chats=[])
        return True

    def _stop_flag_reset(self) -> None:
        # The worker thread stays alive; only the page session is dropped.
        pass

    # --------------------------------------------------------------- public
    def begin_login(self, phone: str) -> int:
        """Open the browser and wait for the user to finish the login."""
        self._logged_in = False
        self._manual_login = False
        self._set_status("starting", "در حال باز کردن مرورگر…")
        return self.submit("login", phone=phone)

    def confirm_login(self) -> int:
        """Trust the user's word that the login is complete."""
        return self.submit("confirm")

    def request_chats(self) -> int:
        return self.submit("chats")

    def send(self, target: str, text: str, timeout: float = DEFAULT_SEND_TIMEOUT) -> str:
        """Send one message and block until the browser confirms it."""
        job_id = self.submit("send", target=target, text=text)
        return str(self.wait(job_id, timeout=timeout))

    def snapshot(self, timeout: float = 90.0) -> dict[str, Any]:
        return self.wait(self.submit("snapshot"), timeout=timeout)

    def logout(self, timeout: float = 30.0) -> None:
        try:
            self.wait(self.submit("logout"), timeout=timeout)
        except AccountError:
            self._close_context()
            self._logged_in = False
            self._set_status("idle", "از حساب خارج شد.", account={}, chats=[])

    def close(self, timeout: float = 10.0) -> None:
        """Stop the worker thread and the browser."""
        if self._thread is None or not self._thread.is_alive():
            return
        self._stop.set()
        self._queue.put({"id": next(self._ids), "kind": "close"})
        self._thread.join(timeout=timeout)
        self._logged_in = False

