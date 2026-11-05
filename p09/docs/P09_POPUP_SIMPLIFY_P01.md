# 🟣 FRIDAY · MESH SCOUT POPUP P01 · SIMPLIFY CHROME UI

**Goal:** make everyday static WebGL → Clean Maya Import a two-action workflow, while keeping advanced capture and source-inspection tools available on demand.

**User request:** fewer buttons in the browser extension popup; simplify UX.  
**Source baseline:** accepted personal MVP P09.7, original Draft PR #6 at `df796cefd38dee5c47a167bd9cd37f6fa9c55d61`.  
**Implementation branch:** `codex/mesh-scout-popup-simplify-p01`, isolated from the installed working Maya/Chrome candidate.  
**Status:** INITIAL SOURCE UI PATCH / STATIC VALIDATION PASS / CHROME GUI QA NOT RUN.

## Proposed default screen

```text
⬡  Mesh Scout                      ●
   example.com                      ON

 1. Найти 3D
 [ Найти на странице ]
  3 моделей · 5 ресурсов

 2. Отправить
 Модель
 [ Текущая WebGL-сцена       ▾ ]
 Получатель
 [ Maya 2026                ▾ ]

 ☑ Clean Maya Import
   Связная геометрия, UV-швы,
   пивот в нуле и BaseColor.
   ▸ Имя модели (необязательно)

 [       Отправить в Maya        ]
 Подключено / Выполняется / Готово / HOLD

 ▸ Дополнительные инструменты
```

**Only TWO prominent action buttons** by default: Find and Send. Keep model selector, Maya/Blender selector, status. Show Clean Maya opt-in on the main screen; **preserve the previous checkbox value and default state** (do not turn it on automatically, as that changes proven import semantics). Hide Clean controls when Blender selected, but never delete the stored preference.

## Preserved behind collapsed tool groups

- WebGL engine switch (Advanced Ripper / Basic GPU), one-frame capture, preview, object pick; scan HTML / stop / clear.
- File/Network table, search, source download, models/textures/requests, index JSON export.
- Connection/pairing, HTTPS additional origins, cancel transfer, Blender addon, guide.

These remain reachable in `Дополнительные инструменты`, then one of three subgroups. Preserve IDs, event handlers, current native pairing/allowed-origins security, type validation and exact model/target routing. **Do not modify manifest permissions, extension ID, Chrome profile, pair token, Bridge, Maya files or native host.**

## Changes implemented in this source draft

- `p09/payload/extension/popup.html`: restructured markup; all **40 original element IDs retained**, one new `clean-options` wrapper. Main screen now contains artist workflow and visible Clean toggle. Diagnostics moved into nested details.
- `p09/payload/extension/popup.css`: compact layout/spacing and nested tool-group styles; dark visual language retained.
- `p09/payload/extension/direct-popup.js`: conditional visibility of `clean-options` for Maya vs Blender, without changing upload protocol.
- `p09/tests/test_p09_popup_simplify.cjs`: static Node regression guard for two prominent actions, preserved legacy controls and DOM IDs, collapsed nested details and Clean option semantics.

A local independent static audit of GitHub source found **zero missing IDs among 59 literal UI references**, no duplicate IDs, balanced details tags, two main buttons, Clean option in primary flow, and no visible developer tools before the collapsed details.

## Mandatory Codex browser-QA gate (not yet completed)

In a **disposable Chrome extension profile** using this branch's unpacked source, not the owner's daily browser or live Maya:
1. Run `node --check` for all extension JS, `node --test p09/tests/*.cjs`, focused P09 UI and P09.6C tests, and if required full Windows CI. Report exact counts, not presumed PASS. Source-only static checks are not runtime validation.
2. Take *real popup screenshots* at 370px width, closed/open advanced, Maya and Blender target, long model name, empty page, 3D discovered, sending, success, CLEAN_HOLD and CLEAN_ROLLBACK_HOLD. Check no content clipped, accessible keyboard focus/labels, right scroll constraints and popup height. Preserve Chrome permissions and extension stable ID.
3. Verify Find still arms capture/expected page reload; model dropdown, direct Send and pairing/token storage still work; Advanced/Basic selection and existing optional actions remain accessible after expanding. Never launch a Send to primary Maya in this P01 task.
4. Check status message remains visible and not overwritten by target switching mid-job. Cancel control must remain available in advanced tools at minimum; suggest context-specific cancel visibility if safe, but don't silently alter cancellation semantics.
5. For success use mocked/stubbed test receipts or disposable QA receiver. Do not leak real user paths/tokens, and do not report real Maya end-to-end PASS from a mock.
6. Correct only UI/source regressions, not production transport or backend. Preserve two-action layout and existing default import semantics.
7. Provide `p09/P09_POPUP_SIMPLIFY_P01_QA_REPORT.md` + sanitized Chrome screenshots, updated tests, a final reviewed source SHA and Windows CI link.

**Release boundary:** Current working primary Maya and deployed Chrome extension are already accepted. **Do not replace installed popup files or hot reload the owner's primary extension without a separate explicit authorization.** UI P01 remains a Draft PR for review. No merge/public release.

## Pass/fail

- Artist-visible actions: exactly two prominent buttons.
- Clean Maya option visible + saved setting preserved, hidden when Blender chosen.
- All pre-existing controls and IDs present; advanced tools still function.
- Browser screenshots and keyboard accessibility reviewed; popup fit/scroll usable.
- P09.7 source and real receipt/CLEAN_PASS/CLEAN_HOLD legacy behavior unchanged.
- No runtime installed changes, no token/pair/native/permissions change.
