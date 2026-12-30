# Helper protocol

The helper is a long-running child process. It reads one JSON object per line on stdin and writes one JSON object per line on stdout (UTF-8, no BOM, flushed). It exits when stdin closes. It never prints anything else on stdout.
Every answer has `ok`. On failure: `{"ok":false,"out":"short English reason"}`. One bad request must never end the process.

| op | request | answer |
|---|---|---|
| trusted | | `trusted`: true when the process may control other apps |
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
