# Helper protocol

The helper is a long-running child process. It reads one JSON object per line on stdin and writes one JSON object per line on stdout (UTF-8, no BOM, flushed). It exits when stdin closes. It never prints anything else on stdout.
Every answer has `ok`. On failure: `{"ok":false,"out":"short English reason"}`. One bad request must never end the process.

| op | request | answer |
|---|---|---|
| trusted | | `trusted`: true when the process may control other apps; `sees`: true when it may capture windows |
| resolve | name | `path` (opaque id for open), `title` (all known names joined: asked name, display name, file name, id), `name` (display name). Exact match, ignoring case and `.app`/`.exe`. Fails with `this app must never be automated` for WeChat and WeCom |
| browser | | `path` of the default browser, as resolve gives it |
| open | path, url? | starts or reuses the app without taking focus where possible, waits up to 8 s for a window: `name`, `pid`, `windows` (count). Later ops act on this app |
| look | find?, limit=260, settle=0 | `elems` (text lines), `labels` (same length), `cut` (true when the limit was hit), `menus` (menu bar titles), `windows`, `front`. settle = keep re-reading up to that many ms until two reads agree. find = only elements whose label or value contains the text, case ignored |
| press | n, climb? | presses element n of the last look. If n itself cannot be pressed but an ancestor can: without climb answer `ok:false, out:"inside", via:'Role "label"'` and do nothing |
| double, context, focus | n | double-click, open the context menu, focus |
| set | n, text | replaces a value, then verifies it. Refuses password fields: `password field; the user must fill it` |
| insert | n, text | types at the cursor without focus: `done` true or false (false = nothing was changed, the caller will use type) |
| front | | brings the app to the front, only after the user has not touched mouse or keyboard for 1 s (wait up to 10 s, else fail with `the user is busy at the computer; this step needs the focus and was not done`) |
| type | text | real keystrokes to the front app; stops with an error if another app comes to the front. Refuses when a password field has the focus |
| key | text | e.g. `cmd+s`, `ctrl+shift+n`, `enter`, `esc`, `tab`, `pagedown`, `f5`, `backspace`, `delete`, arrows. On Windows `cmd` means ctrl and `delete` deletes forward; on a Mac `delete` is backspace. Both `type` and `key` bring the app to the front first |
| menu | path: [..] | runs a menu bar command, matching titles without case, `...`, `…`. If the last one has a submenu: `out:"it contains: A, B (disabled)"`. If not found: `no "X"; there is: ...` |
| scroll | dir, n? | up, down, left, right by about a page, in the background if possible |

Element lines: `Role "label" = "value" (disabled) (selected)`; static text is `Text "content"`. Roles: Window, Button, Link, CheckBox, RadioButton, TextField, TextArea, ComboBox, PopUpButton, MenuItem, MenuButton, Slider, Row, Tab, Image, Heading, Group. CheckBox value is `"0"` or `"1"`. Password values are shown as `(hidden)`. Values are cut to 300 characters, labels to 100, newlines become spaces. Containers without a name are skipped, and so is text that only repeats its button. Table and list rows that hold only text are one line: `Row "first cell" = "second | third"`. The front window and dialogs come first.
Before acting on n, check that the element still has the same role and label; otherwise fail with `stale`.

## Seeing (for windows that list too few elements)

The picture stays in the helper's memory. It is never written to disk, and leaves the process only through `picture`.

| op | request | answer |
|---|---|---|
| see | | captures the app's front window, also when it is covered, and recognizes it on this computer: `items`, `w`, `h`, `title`. A minimized, hidden or thumbnail-sized window (Stage Manager) is brought to the front first. Fails with `no screen recording permission`, `no text recognition on this computer` or `the window cannot be captured` |
| picture | hide: [i..], tags: {"i": number} | `png`: the last capture as base64, longest side at most 1400 px. Items in `hide` are painted solid black, 3 px larger on every side. Every item named in `tags` (keys are strings) gets a thin frame and a small tag with its number |
| tap | i, count=1, right=false, climb? | clicks the middle of item i of the last see with the real mouse, then puts the pointer back |

`items`: `{"kind":"text","text":"Save","x":10,"y":20,"w":40,"h":14,"conf":0.98}`, in screen units from the window's top left corner, as integers. Read top to bottom, then left to right; one item per recognized line, split where the gap between words is wider than two line heights. At most 300. `conf` is 0 to 1, or -1 when the system gives none.
`"kind":"icon"` (text is empty, conf -1): a picture-like spot without text, 12 to 72 units on each side, ratio at most 2.5, not overlapping a text item by more than a fifth. Found locally: grey picture, edges by gradient, closed by about 3 units, connected parts. A part that contains text or many parts is a container, not an icon. At most 60, the most compact first, then in reading order.

`tap`, in this order: (1) wait until the user is idle and bring the app to the front, as `front` does; (2) fail with `stale` when the window moved or changed its size; (3) capture again and fail with `stale` when the mean grey difference inside the item is over 12 of 255; (4) fail with `something else covers it` when the topmost window at that point is not the captured one; (5) if an accessibility element with a name and an action is at that point, answer `ok:false, out:"inside", via:'Role "label"'` without clicking, unless climb; refuse a password field; (6) click.

No real input goes to an app with an anti-cheat in its folder: `this game has an anti-cheat, so no input is sent to it`.

## Watching

`see` also takes `icons` (false = text only, faster) and `settle` (Windows: wait up to that many ms until the picture is quiet), and answers `change`: the mean difference, 0 to 255, from the picture before. `picture` with `jpeg: true` answers `jpg` instead of `png`; `max` is its longest side.

| op | request | answer |
|---|---|---|
| video | file | `duration` in seconds. Fails with `no such file` or `this computer cannot open this video` |
| scan | file, at: [seconds..] | `changes`: for each second, how much the picture differs from the one before (0 to 255). Small pictures, no text recognition |
| still | file, at, keep=0 | the picture at that second: `change`, `same`. When `change` is below `keep` only `same: true`; else it becomes the last capture, and `items` (text only), `w`, `h` are given |

## Game Mode & Skydive Policy (v0.4.0)

All game inputs enforce `Fair()` (anti-cheat check), `Guard()`, and **User Wins** (moving mouse, pressing `Esc`, or typing immediately aborts and returns `user_wins`, releasing all held keys/buttons inside `finally`).

| op | request | answer |
|---|---|---|
| user_active | | `active`: true when human input / `Esc` / mouse override is detected |
| frame | max=960, quality=75, grid=true, fast=true, mark? | `jpg` (base64 JPEG), `w`, `h`, `change` (0..255 vs previous frame), `title`. Optional `mark`: `{"kind":"click","x":..,"y":..}` or `{"kind":"drag","x":..,"y":..,"x2":..,"y2":..}` draws a cyan last-action marker onto the frame |
| click_xy | x, y, norm=true, count=1, button="left", hold_ms=30, restore=false | clicks normalized `(0..1000)` or window-pixel coordinates; refuses if covered by another window |
| drag | x, y, x2, y2, norm=true, button="left", ms=250, steps=16 | smooth interpolated drag within the same front window |
| move | x, y, norm=true | moves cursor to target position inside the front window |
| move_rel | dx, dy, steps=8, ms=80 | sends relative `MOUSEEVENTF_MOVE` deltas (camera/aim control) |
| hold | text, ms=300, scan=true | holds one or more `+`-joined keys (e.g. `"d"`, `"shift+w"`) using hardware ScanCodes (`KEYEVENTF_SCANCODE`), releasing cleanly in `finally` |
| key | text, scan=false | existing `key` op now accepts optional `scan: true` for games that ignore virtual keys |

## Zero-Cursor-Steal Background Mode (v0.5.0, Windows)

Passing `"bg": true` to `click_xy`, `drag`, `move`, `key`, or `hold` routes input through Win32 `PostMessage` (`WM_MOUSEMOVE`, `WM_LBUTTONDOWN`/`UP`/`DBLCLK`, `WM_KEYDOWN`/`UP`) without moving the physical cursor or calling `ToFront()`.

- `Guard()` (WeChat/admin checks), `Fair()` (anti-cheat checks), `PasswordFocused()`, and `Esc` abort (`user_wins`) remain enforced.
- `frame` with `"fast": false` captures strictly via `PrintWindow` (never focuses the target window).
- Applications using Raw Input / DirectInput may ignore background messages; callers detect `change < 0.5` and advise switching to foreground cursor-restore + `User Wins` mode.

## Relaxed Stop Policy & Gamepad Gate (v0.5.1, Windows)

| op | request | answer |
|---|---|---|
| set_policy | stop_policy="hotkey"\|"strict" | `"hotkey"` (default) triggers `user_wins` only on `Ctrl+Shift+F12` or `Pause`; `"strict"` restores legacy `Esc` + cursor-displacement + idle checks |
| fair | | runs `Guard()` (WeChat/admin) and `Fair()` (anti-cheat) checks before virtual gamepad output |
