import curses
import time

from .login_dialog import DOWN, ENTER, TAB, UP, box
from .session_locks import calling_processes, request_release, session_labels, session_locks


def manage_locks(screen, manager, styles, draw_text, draw_panel):
    locks, holders, names = [], [], {}
    index = 0
    confirmed = None
    button = 0
    waiting = set()
    deadline = 0
    notice = ""

    def reload():
        nonlocal locks, holders, names, index, notice
        selected = locks[index].thread if locks else None
        try:
            holders = session_locks(manager.shared)
            homes = [manager.shared, *(manager.account_codex_home(entry.home) for entry in manager.accounts())]
            database = manager.shared / "sqlite" if manager.docker else manager.shared
            names = session_labels(manager.shared, database, homes, {entry.thread for entry in holders})
            locks = [entry for entry in holders if entry.thread in names]
        except (OSError, ValueError) as exc:
            locks, holders = [], []
            notice = f"Could not read session locks: {exc}"
        locks.sort(key=lambda entry: (names[entry.thread].casefold(), entry.thread))
        index = next((pos for pos, entry in enumerate(locks) if entry.thread == selected),
                     min(index, max(0, len(locks) - 1)))

    reload()
    try:
        while True:
            screen.erase()
            rows, cols = screen.getmaxyx()
            fits = rows >= 14 and cols >= 48
            if fits:
                width = min(cols - 4, 104)
                left = (cols - width) // 2
                capacity = min(rows - 9, max(3, len(locks)))
                top = max(0, (rows - capacity - 8) // 2)
                draw_panel(screen, top, left, width, capacity + 3, "Session locks", styles["accent"])
                name_x = left + 3
                pid_x = left + width - 15
                draw_text(screen, top + 1, name_x, "Session", styles["muted"])
                draw_text(screen, top + 1, pid_x, "Owner PID", styles["muted"])
                if not locks:
                    draw_text(screen, top + 2, name_x, "No locks on saved sessions.", styles["muted"], width - 6)
                start = max(0, min(index - capacity // 2, len(locks) - capacity))
                for pos, entry in enumerate(locks[start:start + capacity], start):
                    row = top + 2 + pos - start
                    style = styles["selected"] if pos == index else 0
                    label = names[entry.thread]
                    draw_text(screen, row, name_x, f"{'›' if pos == index else ' '} {label}", style, pid_x - name_x - 2)
                    draw_text(screen, row, pid_x, str(entry.pid or "Unknown"), style, 12)
                footer = top + capacity + 3
                if locks:
                    draw_text(screen, footer, name_x, locks[index].thread, styles["muted"], width - 6)
                draw_text(screen, footer + 1, name_x, "↑↓ Select   Enter Review   r Refresh   Esc Back",
                          styles["muted"], width - 6)
                draw_text(screen, footer + 2, name_x, notice, styles["accent"], width - 6)
                if confirmed:
                    entry = locks[index]
                    named = [names[item.thread] for item in locks if item in confirmed]
                    extra = len(confirmed) - len(named)
                    body = [(f"Stop Codex PID {entry.pid} to release {len(confirmed)} session lock(s)?", styles["error"]),
                            ("Running work in that process will be interrupted.", styles["muted"])]
                    if extra:
                        body.append((f"Includes {extra} lock(s) without saved session details.", styles["muted"]))
                    body += [(name, 0) for name in named]
                    box(screen, draw_text, styles, "Release session lock", body, "Tab Select   Enter Confirm",
                        ("Keep lock", "Stop and release"), button)
            else:
                draw_text(screen, 0, 0, "Session locks", styles["accent"])
                draw_text(screen, 1, 0, "Enlarge terminal · Esc Back", styles["muted"])
            screen.refresh()
            screen.timeout(250 if waiting else -1)
            try:
                key = screen.get_wch()
            except curses.error:
                key = None
            except KeyboardInterrupt:
                key = "\x1b"

            if waiting:
                try:
                    active = waiting & {entry.thread for entry in session_locks(manager.shared)}
                except OSError:
                    active = waiting
                if not active or time.monotonic() >= deadline:
                    waiting.clear()
                    notice = "Session locks released." if not active else "Locks still active. Press r to check again."
                    reload()
                if key == "\x1b":
                    return
                continue
            if key == "\x1b":
                if confirmed:
                    confirmed = None
                    continue
                return
            if not fits:
                continue
            if confirmed:
                if key in (*TAB, *UP, *DOWN, curses.KEY_LEFT, curses.KEY_RIGHT):
                    button = 1 - button
                if key in ENTER:
                    if button == 1:
                        try:
                            request_release(manager.shared, locks[index].writer, confirmed)
                        except (OSError, ValueError) as exc:
                            notice = str(exc)
                            reload()
                        else:
                            waiting = {entry.thread for entry in confirmed}
                            deadline = time.monotonic() + 3
                            notice = "Waiting for Codex to exit and release the locks…"
                    confirmed = None
                continue
            if key == "r":
                notice = ""
                reload()
            elif locks and key in (*UP, *DOWN, *TAB):
                index = (index + (-1 if key in (*UP, curses.KEY_BTAB) else 1)) % len(locks)
            elif locks and key in ENTER:
                entry = locks[index]
                if not entry.writer:
                    notice = "Owner could not be verified. Close Codex in its original terminal."
                else:
                    try:
                        protected = entry.pid in calling_processes()
                    except OSError:
                        protected = True
                    if protected:
                        notice = "This process launched mcdx. Exit Codex in its original terminal."
                    else:
                        confirmed = {item for item in holders if item.writer == entry.writer}
                        button = 0
    finally:
        screen.timeout(-1)
