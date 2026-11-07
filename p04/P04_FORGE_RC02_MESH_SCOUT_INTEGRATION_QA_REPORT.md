# P04 · Mesh Scout → FORGE RC02 · source / isolated QA

**Вердикт: `P04_SOURCE_QA_ACCEPT_WITH_LIMITS`.** Дата: 2026-11-07. Реализован и проверен исходный companion/overlay: успешная локальная P03-квитанция → отдельное «Проверить в FORGE» → закреплённый read-only `diagnose` → связанная с исходником сводка в Mesh Scout. Это приёмка исходников и изолированной проверки на собственных fixture. Browser E2E и рабочая установка остаются `NOT_RUN`.

Основание: [Issue #23](https://github.com/VladChok/mesh-scout/issues/23), [постоянный контракт владельца](https://github.com/VladChok/mesh-scout/issues/23#issuecomment-6706623268). Основная реализация выполнена отдельным Sol 6.1 WORKER; независимый Sol 6.1 REVIEWER не писал implementation. Ограниченный SEARCHER работал на Luna. Новые пользовательские чаты не создавались.

## Закреплённые версии

| Объект | Точный pin |
|---|---|
| Принятая P03.3-база, PR #31 | `05b11c68058aa7dd78a948417041cc1b5f502fda` |
| P04 source commit | `4f4eb37e1ef9c6421c15a385cac71f045b794f1a` |
| FORGE RC02 candidate, maya-toolkit PR #23 | `97c1770a46f659db17b545872b1072d490d6a5e1` |
| RC02 Git tree | `3149662a0d090124ef759bb23e7971e0d3678b6f` |
| RC02 ZIP SHA-256 | `556fcfa4e6c9a2c594acef35faa38e301c043cbdaefcc7a618e45be6d6eb217b` |
| RC02 manifest SHA-256 | `c25b5de27ffe1afabd8b434b196150422381504667c8e01aa069aa31130edcac` |
| Build Lock SHA-256 | `e3b6758d68bc683c3888e0d253fb5153da69725520d0236031af42b79e1743ac` |

Локальный RC02-пакет проверен по каждому из 167 файлов. Детерминированно восстановленный ZIP побайтно совпал с закреплённым SHA; затем использован штатный `extract_verified.py`. Источники всех пяти компонентов сборки приведены в [rc02-verification.json](evidence/rc02-verification.json). Runtime использовал этот assembled release, а не подвижную ветку. Дополнительные Python-файлы, bytecode, изменённые manifest/lock или содержимое дают HOLD.

`p09/` не изменён относительно принятой базы; maya-toolkit не изменён. [native-source-cohort.json](evidence/native-source-cohort.json) содержит SHA фактически исполненных P04 и P03 Maya-файлов. P04 runtime-байты совпали с blob-байтами указанного source commit. P03 runtime SHA относятся к фактическому Windows checkout; базовый commit сохраняет канонические Git-байты. Локальная `.gitattributes` внутри P04 отключает преобразование переводов строк, чтобы опубликованные доказательства и их SHA сохраняли точные байты.

## Реализация и повторное использование

| Слой | Использованная существующая функция | Добавленная граница P04 |
|---|---|---|
| P03 receiver | `preserve`, `write_receipt`, `review_provenance` | Наблюдение нового фактического terminal job в локальном ledger |
| P03 review | private session, tab/document, staged GLB и SHA | Только extension-origin действие после done Clean/Raw; повторное SHA и сравнение выбранных metadata |
| RC02 intake | `mesh_scout_forge.resolve_received_glb` | Более строгий terminal/session gate до queued-or-done resolver |
| FORGE public diagnostic | `project.inspect_asset` → `diagnose` → `evidence` | Фиксированный worker, точная зависимость и отдельные QA jobs |
| FORGE Host | закреплённые executable, новые профили/workspace | Ограничение собственного дерева процессов, timeout, cancel и single-flight |
| Проверенный отчёт | `Agent_Report.json`, `Project_Diagnostic.json`, visual manifest | Ограниченная сводка фактических чисел/кодов, связанная с SHA исходных файлов |

Веб-запрос не задаёт пути, команды, profile, output, URL, executable или approval. SHA подтверждает байты; право на проверку даёт live receiver ledger вместе с private extension association. Исторические квитанции после рестарта не усыновляются. Origin/Host/bearer проверяются на фиксированном loopback capability без изменения pairing/ACL. MAIN-world не получает capability.

Отчёт UI показывает фактические counts, UV/error/normal metrics, число замечаний и безопасные коды, плюс SHA трёх report/manifest файлов. Неизвестное значение остаётся неизвестным. `PASS` означает только `DIAGNOSTIC_VERIFIED / READ_ONLY_DIAGNOSTIC_ONLY`; asset, artistic и topology acceptance остаются `NOT_VERIFIED`. Raw сохраняет `RAW_IMPORTED_WITH_WARNINGS / PARTIAL`. В коде нет repair/export route или автоматического повторного импорта.

## Проверки исходников

| Набор | Результат |
|---|---|
| Полный bundled RC02: Toolkit 170 + artist 3 + installer 5 + release 6 | 184 PASS |
| Релевантные P03: Python 15 + Node 36 | 51 PASS |
| P04 WORKER: Python 25 + Node 8 | 33 PASS |
| Независимые reviewer-owned: Python 26 + Node 7 | 33 PASS |
| Шесть RC02 project-boundary повторно исполнены REVIEWER | 6 PASS, уже входят в первые 184 |

Итого 301 различная автоматическая проверка в перечисленных наборах, плюс повтор шести RC02 проверок. Свидетельства: [RC02](evidence/rc02-regressions.json), [P03](evidence/p03-regressions.json), [P04](evidence/p04-source-tests.json), [independent checks](review/checks.json).

Независимые проверки включают точные receipt-byte SHA, подмену GLB/UUID/session/selection, неизвестную/queued delivery, истечение срока, дублирование session, неправильный root и реальный Windows junction; лишний runtime Python, code/manifest tamper; HTTP auth/duplicate headers/закрытые маршруты; extension sender и явное действие; запрет repair/export. Timeout/cancel действительно запускали новое дочернее Python-дерево и проверяли отсутствие отложенной записи после его завершения. Существующие процессы не являлись целью этих тестов.

## Реальная изолированная Maya 2026.3

`qa/native_driver.py` создал новый private temporary root, новые host config/jobs/profile/workspace и собственные GLB. Проверены SHA mayapy, соседнего maya.exe, Blender и управляющего Python. Старый QA-job с несовпадающим host-config pin не использовался. Никакие бинарники не устанавливались и не заменялись.

Обычные P03 `preserve` и `_import_maya` в новом standalone Maya API `20260300` сформировали настоящие terminal receipts. Ledger наблюдал фактическую запись этих receipts. Listener и браузер в native cohort не запускались. FORGE выполнялся на исходном GLB в собственных дочерних QA-процессах, отдельно от импортированной тестовой сцены.

| Собственный fixture | Настоящий terminal import | FORGE | Кадры |
|---|---|---|---|
| Поддерживаемый статический textured cube, Clean | `CLEAN_PASS / PARTIAL` | `PASS / DIAGNOSTIC_VERIFIED` | 31 |
| Тот же исходный GLB, Raw | `RAW_IMPORTED_WITH_WARNINGS / PARTIAL` | `PASS / DIAGNOSTIC_VERIFIED` | 31 |
| Два textured mesh, Raw | `RAW_IMPORTED_WITH_WARNINGS / PARTIAL` | `HOLD_UNSUPPORTED_FIELDS` | PASS не выдавался |
| Fixture без image, Raw | `RAW_IMPORTED_WITH_WARNINGS / PARTIAL` | `HOLD_UNSUPPORTED_FIELDS` | PASS не выдавался |

В каждом из четырёх реальных handoff до dispatch отклонены шесть подмен: source SHA, UUID задания, session UUID, receipt SHA, добавленный перевод строки в настоящую receipt и изменение сохранённого оригинала. Все 24 контроля завершились HOLD без запуска диагностики. После намеренной порчи собственных тестовых копий исходные байты восстановлены и повторно проверены.

Оба положительных отчёта вернули реальные 24 вершины / 12 треугольников / одну текстуру. Максимальная ошибка world corners `1.6292069290102518e-05` см; UV `1.1175870895385742e-08`; минимальный dot нормалей `1.0`; `UV=VERIFIED_CORNERS`; фактическое число issue — 0. Эти измерения относятся к данному fixture и профилю.

REVIEWER независимо перечитал original/receipt bytes, все state pins, report/diagnostic/manifest, декодировал каждый из 62 PNG, сопоставил package/source/model и проверил различие PID producer/reader при native material readback. Затем он независимо пересчитал сводку из SHA-bound report bytes и сравнил с результатом companion. Его отдельный запуск Maya не требовался: проверялись сохранённые реальные файлы. Изменения parent QA scene отсутствовали по снимкам harness; reviewer отдельно не наблюдал живую сцену.

Полный публичный результат: [native-handoff.json](evidence/native-handoff.json), [изолированные terminal receipt projections](evidence/native-terminal-receipts.json), [native audit](review/native-artifacts-final-report.json). Raw receipts с private paths, сцены, кадры и логи остаются локально. Публичные projections не являются исходными receipt-байтами; их точные private SHA указаны явно. [manifest.json](evidence/manifest.json) связывает опубликованные доказательства с source commit.

## Независимая оценка и пределы

См. [INDEPENDENT_REVIEW.md](review/INDEPENDENT_REVIEW.md). Два обнаруженных P2 исправлены: отмена active inspect после истечения TTL и оставшийся HOLD reason при успешном PASS. Связанные регрессии и новый native cohort прошли. Дополнительно завершено отображение фактического структурированного отчёта, с негативами на подмену report bytes и небезопасные значения. Открытых code findings нет.

Chrome/button native E2E не выполнен; extension controller и отображение проверены source/DOM тестами. Собран unpacked source overlay, но он не загружался в рабочий браузер. Fixture без image отвергнут на unsupported-fields gate: это доказательство fail-closed для данного входа, не отдельной диагностики отсутствующей текстуры. Нет утверждения о полном PBR/FBX, сложных моделях, manifold topology или художественной приёмке.

Primary Maya/Chrome/Bridge/FORGE, сцены владельца, исходные пользовательские модели, pairing/ACL, installation, merge и release не изменялись. Следующий production pilot требует отдельного точного owner GO. Source-only автономия по постоянному контракту сохраняется.

После P04 подготовлена [архитектура Semantic Analyzer и Retopo Engine](FORGE_SEMANTIC_RETOPO_ARCHITECTURE.md). Оба модуля остаются независимыми и опциональными; их реализация не начата.
