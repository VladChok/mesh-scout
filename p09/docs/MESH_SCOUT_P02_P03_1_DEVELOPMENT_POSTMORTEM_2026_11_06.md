# Mesh Scout · P02 → P03.1 · разбор ошибок разработки и экономия повторных итераций

**Дата фиксации:** 2026-11-06. **Владелец решения:** FRIDAY. **Технический исполнитель:** ORCHESTRATOR (Codex).  
**Тип:** постоянная история конкретного проекта / lessons learned, без изменения product/runtime.  
**Состояние:** P02 — owner CLEAN_PASS на реальном установленном маршруте; P03 — 17-файловая установка и Maya receiver проверены, owner Clean прошёл; P03.1 — 6-файловое обновление установлено, защищённое старое Review-задание остаётся UNCONFIRMED. Следующий PR #27 имеет source-QA PASS, но на момент записи его 12-файловый live cutover и архивирование не подтверждены. **Не превращать readiness или OWNER GO в выполненное действие.**

## 0. Зачем этот документ

Сохранить не только какие инструменты заработали, но и **где именно создавали лишние итерации**, что оказалось ошибкой требований, архитектуры, тестирования, внедрения или работы агентов. FRIDAY/ORCHESTRATOR должны открывать документ перед следующим Chrome-extension → native DCC, Maya-плагином, self-hosted bridge, установщиком, браузерным preview и любым workflow с долговременными заданиями.

**Нельзя честно назвать часы/стоимость:** проверенного person-hours ledger и полного timestamp-анализа нет. Уровни CRITICAL/HIGH/MEDIUM ниже отражают число блокировок, количество перестроенных этапов, масштаб вмешательств и наблюдаемое повторение, а **не измеренное время**. Не утверждать, что конкретный инструмент или агент вызвал чужую ACL-мутацию: причинность не доказана.

## 1. Лента проверенных событий (смысловые контрольные точки)

| Этап | Работало | Ошибка / блокер | Результат / доказательство |
|---|---|---|---|
| P02 (PR #10) | WebGL Ripper → Maya; 8v, 12 triangles, 6 UV shells, PNG SHA, CLEAN_PASS | Исходники и изолированный PASS поначалу приняли за почти готовую личную версию; требовался отдельный реальный cutover | После owner Off screenshot и точной замены 3 JS owner-sent receipt подтвердил CLEAN_PASS. Личный P02 milestone принят WITH_LIMITS |
| P03 design (Issue #21, PR #22) | Полный Ripper Viewer с выбором мешей, сохранением текстур; Clean/Raw реализованы | Два входа в один Viewer имели **разные полномочия**: legacy Preview без Maya; P03 Review с Maya. На 13 722-triangle пользовательском объекте CLEAN HOLD из-за неоднозначной топологии | Source-QA PASS в изоляции, owner столкнулся с несовпадающими кнопками и статусами |
| P03 cutover | 13 extension targets + 4 USER Maya replacements, подготовленный backup и 19/19 scratch PASS | Перед установкой root ACL 4→6 ACE; все 28 extension DACL отличались; contents 40/40 SHA прежние | Guard остановил install ДО installed writes; расследование/12 scratch ACL tests; одобрена новая derived nested policy и две directory DACL операции с эффектом на 31 объект |
| P03 runtime | 17 файлов установлены, Maya Receiver :17556, Timer ticks 4→8; owner Clean PASS | Chrome/P03 GUI, Raw на основной Maya ещё не проверены; Escape остановил GUI | Ни установка, ни source CI сами по себе не означают owner Raw PASS |
| P03.1 UI (Issue #25, PR #26) | Одна версия Ripper Viewer, P03_REVIEW_START, кнопка Maya и Download; 17 GPU UI/adverse cases и native receipts | Advanced «Предпросмотр GLB» по умолчанию вызывал RIPPER_TRIGGER preview без reviewRid; кнопки Download/Maya разошлись | Патч на 6 файлов установлен с SHA/ACL PASS; GUI acceptance ограничен Escape / блокирующим старым state |
| P03.1 session | Receiver idle и штатный старый cube DONE присутствовали | IndexedDB содержит неустранимую ожиданием protected unconfirmed session, но потерялся receiverJobId; второй Receiver error не содержит payload SHA / review_provenance | Точный исход **невозможно доказать**; 3339-byte owner-private typed backup и старый row hash сохранены; никаких blind clears/resends |
| P03.1 download/recovery (PR #27) | Blender → Advanced → legacy Preview → Download GLB работает независимо от Maya HOLD | В P03.1 обычный путь Maya Review блокирован старой сессией, хотя Preview engine по-прежнему работает | В PR #27 подготовлены 12-file source candidate, bounded one-session archival policy, 19 headless Chrome groups, independent review и Windows CI PASS. Действительная primary mutation/Send на момент записи NOT_VERIFIED |

Исходники: [P02 PR #10](https://github.com/VladChok/mesh-scout/pull/10), [P03 PR #22](https://github.com/VladChok/mesh-scout/pull/22), [P03.1 PR #26](https://github.com/VladChok/mesh-scout/pull/26), [recovery PR #27](https://github.com/VladChok/mesh-scout/pull/27), [FORGE RC02 PR #23](https://github.com/VladChok/maya-toolkit/pull/23).

## 2. Где потеряли больше всего усилий

| Ранг / серьёзность | Наблюдаемая дорогая цепочка | Корневая причина / что доказано | Правило на будущее |
|---|---|---|---|
| **1 · CRITICAL · незавершённое задание без идентичности** | REVIEW_BUSY → поиск статуса → Chrome storage / IDB / Receiver → несколько HOLD → безопасный backup → 11 clone tests → 19 production-shaped tests → новый 12-file recovery PR | Cross-system receipt не был гарантирован до начала receiver I/O; исходный sender мог потерять связь session→job→SHA при ошибке. Доказан отсутствующий receiverJobId и отсутствие binding, **не доказан исход импорта** | **Durable identity before I/O**, IDempotency key, точный terminal receipt, отдельные ACTIVE/UNCONFIRMED/ARCHIVED_UNRESOLVED; заранее реализовать owner-only recovery. Unknown нельзя «считать ошибкой и стереть» |
| **2 · CRITICAL · ACL и host cutover** | 17-file update готов → root DACL drift → независимая экспертиза → 12/12 тестов восстановления → owner approval derived policy → повторные runtime/backup/Off проверки | После запроса дополнительного доступа наблюдался DACL drift, но **кто и когда его вызвал не доказано**. Parent inheritance и nested vendor explicit ACE требовали двух точечных операций | Не расширять права агента на installed roots без pre/post DACL snapshots; работать под обычным владельцем через минимальный owner-run helper; отделять install права от source QA; заранее моделировать nested inheritance и точный rollback |
| **3 · HIGH · Preview UX fork** | Риппер давно умел показать и скачать GLB, но «сделать кнопку в Maya» привело к P03 Review, затем P03.1, а реальный пользователь нажимал legacy Preview и не видел нужного действия | Два UI entry point с разными протоколами: legacy RIPPER_TRIGGER vs authenticated P03_REVIEW_START; source tests не проверяли **именно привычную кнопку пользователя** | Сначала карта всех пользовательских входов → один action contract; UI-capture с реальной кнопки и реальное click-through прежде чем объявлять MVP готовым |
| **4 · HIGH · чрезмерное повторение QA** | Параллельные scratch, независимые повторения, Windows CI, re-check 28/34/40/46 файлов, но пользовательская проблема оставалась | Доказательства source не закрывали runtime, а при каждом HOLD повторяли ранее принятые тесты | Evidence cache на exact source/installed SHA; тестировать только **изменённую границу**; один интегрированный verdict с реальными статусами |
| **5 · HIGH · install generations/версии** | P02 3 JS → P03 17 targets → P03.1 6 extension files → PR27 12 candidate files | Source commit != installed Chrome extension != loaded Maya modules != runtime IDB schema; partial hot reload создаёт смешанное поколение | Version/cohort manifest для whole deployment, installed SHA+ACL, boot-compatible receiver, activation barrier, precise backup/guarded rollback |
| **6 · MEDIUM · Maya import semantics** | Clean отказал на сложном объекте, хотя Viewer показывал модель | При неоднозначных UV seam / независимых shells автоматический weld опасен; отсутствие «опасный Clean» не означает «нет GLB» | Clean STRICT HOLD + explicit Raw PRESERVE WITH WARNINGS + original GLB/texture retained. Никогда не делать автоматический fallback |
| **7 · MEDIUM · GUI automation/owner handoff** | Escape / недоступные координаты / screenshot timeout → автомат остановился, UI acceptance остался NOT_VERIFIED | GUI инструмент не гарантирует наблюдаемость/контроль; остановка пользователя реальна | Human-visible минимальный шаг (один toggle / скриншот); Escape=STOP; после возобновления проверять actual UI, не повторять весь source QA |
| **8 · MEDIUM · разрозненная отчётность** | GO в GitHub vs локальный Codex; Draft PR готов vs установленная версия; assistant проценты 92/95/100 | Несинхронизированные метрики и scope-of-done | Status per layer: SOURCE / QA / INSTALLED / ACTIVATED / PRIMARY_E2E / OWNER_ACCEPTED; GitHub comment **не запускает** Codex; проценты только субъективная оценка с датой |

## 3. Архитектурные ошибки и исправленные принципы

### 3.1 Очередь и статус: не смешивать три разных истины

- **Review IndexedDB**: полномочия и точные session phases; именно тут unconfirmed блокирует новую отправку.
- **chrome.storage.session/directStatus**: подсказка UI, не авторитетный terminal result; после отключения extension volatile статус может исчезать.
- **Receiver job/receipt**: авторитетная подтверждённая доставка, но только если job UUID + payload SHA + session ID связаны и terminal result проверен.
- **Host/OS**: PID/creation/port, busy/queue/uploads/timer; idle НЕ доказывает исход старого задания.
- **UI**: показывает лишь результат сверки, не может одной кнопкой без полномочий reset/cancel/retry или автоматически вызвать DCC.

**Обязательная инварианта нового пайплайна:** до первого POST создать durable operation identity и связь с будущим receiver job; при завершении одним receipt проверить original source SHA, exact session/job/mode, delivered + rollback. Неуспех фиксации identity => отсутствие новых Send до операторского reconciliation. Не считать истечение TTL доказательством отмены.

### 3.2 Выделять независимый бесплатный путь работы

Capture/Preview/Download не должны наследовать блокировку Maya SEND, если для них не нужен Receiver. В P03.1 отдельный путь через Blender recipient позволяет скачать GLB без DCC I/O; PR #27 добавляет независимое «Смотреть / Скачать GLB». **Fail-closed импорт не должен делать весь инструмент бесполезным.**

### 3.3 Доказательства/приёмка разного уровня

| Уровень | Доказывает | НЕ доказывает |
|---|---|---|
| Source unit/CI PASS | Код/контракты на проверенном Git SHA | Установленный Chrome, сохранность сцены |
| Isolated Chrome GPU | Ripper захватил известную fixture и выдаёт GLB | Любой сайт, работа основной Maya |
| Isolated mayapy/Blender | Реальные геометрия/UV/PNG/receipt в QA | Maya GUI Timer/обычная пользовательская сцена |
| Disk cutover 17/6-file PASS | Файлы/ACL восстановлены и поколение установлено | Chrome пользовательская кнопка, import success |
| Chrome UI click screenshot | Конкретная кнопка/вьювер доступны | DCC terminal delivery |
| Owner primary receipt+scene readback | Данный Clean/Raw импорт и исходный asset proof | Все сайты/PBR/rig, художественная приёмка |

### 3.4 Отдельные версии артефактов

Для каждого cutover сохранять: Git source commit, exact cohort filename+SHA для всех изменённых/новых файлов, installed-before SHA/owner/DACL metadata, original security inheritance, private original snapshot, immutable payload/receipt identity, actual live process+module root version и момент owner GUI acceptance. Не сводить изменения в CRLF/EOF к «байты совпали» без diff/addendum.

### 3.5 Временные доказательства и остановки

- Таймерные/GUI наблюдения устаревают. Старый скриншот Off, прошлый PID или signed 15-second idle snapshot не являются разрешением на действие через час.
- Escape=пользователь остановил GUI, не причислять это к product FAIL, но считать живую проверку NOT_RUN.
- Точно один owner action до каждого опасного перехода; статус HOLD должен возвращать **один диагностируемый next action**, а не ещё 4 исследовательских агента.
- Owner-private DB/ACL backups не публикуются; в GitHub только нормализованные агрегаты, pin SHA, review и отсутствие секретов.
- Не расширять рамки безопасности ради скорости: вместо слепого обнуления IDB нужен архив единственной сессии с точным CAS, audit и запретом повторного старого импорта.

## 4. Что сработало, не выбрасывать

1. **Source и live разделены**: установка не выполнялась после неоднозначного ACL drift. Это предотвратило незаметное изменение работающего окружения.
2. **Изолированный Maya с собственными fixture**: Clean и Raw доказаны на корректных входах; сложная двухтекстурная модель даёт честный Clean HOLD.
3. **Raw != Clean**: сохраняет исходную размещённость/части/UV/нормали и возвращает предупреждения вместо фальшивого CLEAN_PASS.
4. **Exact hashes, native receipts, protected snapshots**: были сохранены source/texture identity, история до/после 17-file и 6-file cutover.
5. **Независимый reviewer** нашёл реальные race/unknown identity/ACL-права до live-мутации.
6. **Рабочий workaround для Download GLB** восстановил пользу инструмента даже при заблокированном Maya Send.
7. **FORGE RC02 frozen**: нет необходимости заново разрабатывать Inspector, UV checker, Repair Planner или repair runtime. FORGE отдельный проверенный version-pinned QA-модуль.

## 5. Обязательный короткий старт для следующего проекта (предложенный локальный стандарт)

При первой реализации общего пайплайна браузер→внешний процесс→DCC, даже если это «одна кнопка», до кода сделать один лист:

**ENTRY MAP:** какие реальные кнопки нажимает владелец, какая из них запускает какой обработчик и какие альтернативные пути (Preview/Download/Send) существуют?  
**TRUST MAP:** кто выдаёт permission/жмёт подтверждение, чей origin, как связываются tab/document/session/job/source SHA?  
**STATE MAP:** какие ACTIVE/UNKNOWN/COMMITTED/FAILED/HOLD, где хранятся, как восстанавливаются после браузерного restart и как изолируется старая unknown?  
**INSTALL MAP:** точные файлы, owner account, ACL inheritance, loaded Python roots, code generation compatibility, backup и rollback.  
**SMOKE MAP:** 1 обычный asset, 1 complex HOLD, 1 реальный click flow на привычной кнопке.  
**DONE MAP:** SOURCE_READY ≠ INSTALLED ≠ UI_ACCEPTED ≠ PRIMARY_E2E; кто и какими доказательствами меняет статус?

Не открывать новый большой SEARCHER/ARCHITECT цикл, если проблема локализована в уже прочитанной функции. Отправлять WORKER на минимальный patch + independent review; принятые точные SHA QA-когорты переиспользовать. Если два последовательных bounded прохода не приблизили **пользовательский end-to-end**, остановить расширение области, пересмотреть точку отказа и попросить FRIDAY выбрать **минимальный пользовательский путь**. Это предложение для измеримого пилота, не абсолютная политика для всех задач.

## 6. Как оценивать выигрыш на следующем проекте

С новой задачей завести маленький журнал:

| Поле | Что записывать |
|---|---|
| Boundary count | Количество приложений, БД, доверенных сред, install roots |
| Unique blockers | Несовместимые версии, ACL, UI mismatch, missing identity и др. |
| Repeated checks | Сколько заново запущенных уже принятых QA без изменения source hashes |
| Rework loops | Сколько циклов issue→QA→install HOLD→new issue |
| Time ledger | Начало/конец каждой фактической работы, длительность простоя и вмешательств владельца (только если реально измерено) |
| User-visible proof | Конкретный click+asset и настоящий receipt, не фраза «почти готово» |
| Prevention hit | Какой ранний gate выявил дефект и сколько реальных циклов сэкономил |

Не подменять результат обещанными «часами экономии». После двух следующих независимых интеграционных задач сравнить частоту повторных cutover/UNKNOWN и эффективность предварительных gate.

## 7. Ownership и история

- **OWNER**: выбирает продуктовые кнопки, явно утверждает опасные операции и art acceptance.
- **FRIDAY**: точное описание UX done, риск, приёмка отдельно для SOURCE/INSTALL/UI/E2E, ретроспективные выводы.
- **ORCHESTRATOR**: один связанный task graph, только ограниченные агенты, source/evidence SHA и один финальный report; GitHub comment сам не запускает Windows.
- **ARCHIVIST**: reuse-first audit и provenance без production mutation.
- **WORKER**: минимальный patch в отдельной ветке, изолированные тесты и только согласованный cutover.
- **REVIEWER**: независимая проверка failure paths, unsafe lifecycle, ложных PASS и scope of evidence.
- **FORGE RC02**: frozen version-pinned внешний инструмент QA/repair. Интеграция с Mesh Scout — самостоятельный P04, только через контракт.

**Актуальность:** на момент этой записи live Gate-B из PR #27 ещё не подтверждён отчётом установленной версии; не писать, что full Maya Preview→Raw/ Clean P03.1 уже принят. Следующий отчёт обязан обновить эту строку, не изменяя исторические причины.

**Смежный постоянный стандарт:** Structura, docs/learning/MESH-SCOUT-BOUNDARY-REWORK-GATES.md (отдельный docs-only PR); Structura Coordinator остаётся tracking-only и **не управляет Mesh Scout runtime**.


## 8. P03.1 Gate-B postmortem addendum · безопасный, но непригодный ручной workflow (2026-11-06)

**Новый подтверждённый случай:** [PR #27 Gate-B report](https://github.com/VladChok/mesh-scout/pull/27#issuecomment-6673848978) и [FRIDAY automation issue #29](https://github.com/VladChok/mesh-scout/issues/29). Установка 12 extension files и SHA/ACL/neighbor проверка PASS. Реальная Maya подписала idle PID/port/queue; HMAC/probe PASS. Но приложение требовало вручную передавать challenge, запускать frozen probe, выбрать attestation JSON в Chrome и нажать Apply за **15 секунд**. Подпись истекла, у пользователя возникла усталость и процесс остановился в `prepared`. Фактическое архивирование старой сессии и новый Maya Preview остались HOLD/NOT_VERIFIED.

**Новая ошибка проектирования:** защита операции проверена тестами, но **критический путь доверенного handshake возложен на человека**. Ускорение через увеличение TTL или удаление HOLD не является безопасным исправлением. Технический PASS части системы != пригодность всего пользовательского маршрута. Подпись с коротким TTL должна проверяться и применяться программой в одном связанном owner-initiated действии, а не через копирование файлов/ручной отсчёт.

**Дополнительные профилактические gate:**
1. Везде, где есть подписанная временная квитанция, до кода показать, **кто переносит её к получателю и укладывается ли машина в TTL без действий пользователя**. В обычном desktop UX допускается один осмысленный Confirm, но не ручные PowerShell/DevTools и file-picker в гонке с часами.
2. Проверить в тесте с **искусственно медленным человеком** (например, задержка больше TTL), что приложение само выполняет короткий handshake после подтверждения или возвращает честный HOLD без разрушения данных. Не скрывать проблему широким TTL.
3. При остановке в `prepared/pending` сначала чтение полного текущего состояния и HMAC/CAS reconciliation. Никогда не считать Apply автоматически завершённым или безопасным для повтора.
4. Планы внедрения должны включать **операционный UX-smoke**: число ручных действий, timed dependencies, необходимость копировать файлы/коды. Если это повседневный инструмент, любой ручной timed handoff — дизайн-дефект до owner acceptance.

**Предстоящая задача:** Issue #29, source-only автоматизация. На дату этой записи она поставлена, не реализована; до её испытаний/нового owner approval никакого live архива или Send. Не путать с завершённой 12-файловой установкой.

## 9. P03.2 runtime · Windows same-file path identity (2026-11-06)

**Факт:** после подтверждённого 11-target cold cutover и нормального запуска Maya2026.3 (слушатель17556 жив) G1 runtime guard `mesh_scout_recovery.py::_verify_loaded_code` отказал с `MACHINE_RUNTIME_SOURCE_HOLD`. Тест на реальном Python3.11.9 показал: 14 проверенных кодовых и line-table anchors совпадали, но сырые `co_filename` использовали смешанные `/\`, отличаясь текстом от `Path.resolve()` при совпадении **физического файла** (`samefile()` true). Конкретный первый сработавший live anchor отдельно не снят; первичный traceback и независимый offline pyc анализ подтверждают тип проблемы, но не полный E2E. Установка PASS, runtime verification HOLD, Chrome Off, архив/Send NOT_RUN.

**Новая профилактика:** Windows path identity не равна буквенной строке `co_filename`. Для проверки загруженного кода сравнивать подлинный физический файл по безопасной same-file идентичности и отдельно сохранённые source SHA + Python code object + line table + происхождение загруженного модуля. **Нельзя** просто убрать `co_filename` check или считать `replace('\\','/')` достаточной защитой. До production cutover проверять один настоящий Windows/Maya-style импорт с mixed separators и отрицательные different-file/changed-code cases, особенно когда isolated QA использует другую временную директорию/порт.

**Решение:** [FRIDAY targeted source fix](https://github.com/VladChok/mesh-scout/pull/31#issuecomment-6684232313), без дополнительной установки и ручных действий владельца до отдельного review/GO. Этот блокер — отдельный случай **source test passed / installed bytes pass / loaded runtime fails**, не основание для повторных UI/Blender/GPU тестов.
