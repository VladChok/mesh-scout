# P04: настоящий browser E2E и панель Maya

**Результат: `P04_BROWSER_AND_MAYA_GUI_QA_ACCEPT_WITH_LIMITS`.** 2026-11-07. Этот этап закрывает browser/GUI NOT_RUN из первоначального source QA; рабочая установка остаётся отдельным этапом. Основной source commit — `0f2d43108885ffc19975256f9a4dedef0a136e89`; итоговый evidence commit добавляет только документы, проверки и изображения.

## Пользовательский маршрут

В новом Chrome-профиле фактически выполнены захват собственного WebGL-меша, выбор одной части, подтверждение в extension-origin review, настоящий P03 импорт и terminal receipt, нажатие «Проверить в FORGE» и показ реального отчёта. Отдельно пройдены Clean и Raw; каждый вернул 31 проверенный диагностический кадр. Успешные receipts, sender identity и IndexedDB terminal rows не подставлялись. До явного Inspect диагностика не запускалась.

QA-копия расширения использовала собственные порты и токен отдельного receiver. Native Messaging удалён из QA manifest, bootstrap установленного Bridge заблокирован, все три обычных endpoint переназначены, fetch ограничен собственными loopback origins. Полные before/after inventories и фактические запросы сохранены. Рабочие Chrome/Bridge не подключались.

См. [browser evidence](evidence/ui-browser/browser-e2e.json), [независимый review](review/UI_BROWSER_REVIEW.md). Оба реальных отчёта сохраняют два `EXTERNAL_PIVOT`; `PASS` не означает отсутствие замечаний или художественную приёмку.

## Найденная несовместимость и исправление

Первый настоящий browser handoff корректно вернул `HOLD_UNSUPPORTED_FIELDS`: WebGL Ripper сохранял служебные source/capturedAt/offset в `asset.extras`, которое frozen RC02 не принимает. В P04-generated vendor эти же данные теперь записываются в уже поддерживаемое `scenes[0].extras` **до генерации и SHA нового GLB**.

Независимое парное исполнение обоих фактических GLB writers проверило полное равенство BIN и всего JSON за исключением точного переноса metadata, включая null и non-null offset. Нет изменений геометрии, материалов, accessors, sampler или selection. Существующие GLB/receipts не переписываются; старый неподдерживаемый receipt остаётся HOLD. Исходный `p09/` и весь frozen RC02 не изменялись. Адаптация действует на новые GLB P04 overlay, включая Download.

Отчёт браузера получил читаемый шрифт и свёрнутые технические сведения. Настоящий click раскрыл Job/SHA, которые были сопоставлены с фактическими bytes receipt и оригинала. Неизвестные метрики не заменяются нулём.

Снимки браузера сохранены локально вместе с полными QA-артефактами; публичный JSON связывает фактическое содержимое UI с native proof.

## Нативная панель Maya

В **новой GUI Maya 2026.3** создан свой Raw fixture и наблюдался настоящий terminal receipt. QtTest отправил реальные события кнопкам Inspect, «Открыть отчёт» и session-кнопке повторного вызова. FORGE проверил исходный GLB и выдал 31 кадр; 53 GUI heartbeat подтвердили, что интерфейс продолжал отвечать. Закрытие/повторный вызов панели сохранили то же задание. Исходный GLB, receipt и тестовая Maya-сцена не менялись при диагностике.

Панель имеет выбор подтверждённого импорта, явные Inspect/Cancel, отчёт и свёрнутые Job/SHA. Без receipt Inspect недоступен. Работа выполняется вне GUI thread; widget updates идут в main thread. Существующие shelves и preferences не записываются. Собственная session toolbar удаляется только при совпадении Qt owner stamp; закрытие service снимает только собственный observer и разрешает новое корректное подключение.

![Панель в настоящей Maya](evidence/ui-browser/maya-panel.png)

[GUI evidence](evidence/ui-browser/maya-gui.json) и [исполненный byte cohort](evidence/ui-browser/maya-gui-source-cohort.json). REVIEWER независимо проверил сохранённый original/receipt, FORGE state pins, report/diagnostic/manifest, 31 PNG, material readback и точную summary. Он просмотрел native PNG; повторный GUI запуск reviewer не выполнял. Сохранность живой сцены — проверка harness, не независимое наблюдение сцены. Sky увидел новое QA-окно, но его screenshot API дважды вернул timeout; опубликованные изображения получены фактическим Qt widget grab.

GUI-harness имеет общий верхний бюджет 12 GiB/24 процесса для GUI-родителя и дочерних процессов; PinnedForge сохранил 4 GiB/8 и не принимает resource limits из browser wire. Первые GUI попытки дали startup/MemoryError. Дополнительно был найден зависший временный helper копирования, расходовавший RAM; остановлен только этот проверенный новый helper, память восстановилась. Он не входит в product/demo. Эти события не доказывают, что сама GUI всегда требует более 4 GiB. Успешный GUI cohort сохранён отдельно от неудачных попыток.

## Доступный запуск одним файлом

Подготовлен **FORGE Demo.cmd** в отдельном операторском bundle. Он проверяет manifest, исходники, конфигурацию и точный RC02, затем открывает новую Maya с собственным кубом. Пользователь сам нажимает Inspect и открывает отчёт; автоматической диагностики/установки в основную Maya нет. Демо можно завершить обычным закрытием QA Maya. Receipt пригоден для нового Inspect 20 минут; отдельная demo-сессия имеет верхнюю границу 24 часа.

Actual normal-user `FORGE Demo.cmd --verify-only` прошёл. 29 файлов исходников bundle и отдельный config (30 pinned files) проверены. Текущий manifest SHA-256: `3f5b72b64b305c5e1c03f1dbd7fe2e1580ba4972cf975aa03c97c626af33fb1e`. Затем обычный запуск самого CMD открыл ещё одну отдельную Maya: фактический marker подтвердил READY, demo=true и собственный fixture. Inspect не нажимался автоматически; окно передано пользователю. Локальный путь передан владельцу отдельно; private config и токены в Git не публикуются.

## Проверки и пределы

В финальном прогоне: 33 Python + 8 Node focused, 39 Python + 7 Node независимо написанных проверок, всё PASS. Вместе с прежними 184 RC02 и 51 P03 — 322 различных проверки; повторённые reviewer шесть RC02 тестов не прибавляются к сумме. См. [checks](evidence/ui-browser/checks.json).

Нет открытых code findings. Это доказательство рабочего маршрута и UI на собственных поддерживаемых fixture. Сложные/неподдерживаемые GLB сохраняют HOLD; полный PBR/FBX, manifold topology и художественная приёмка не заявляются. Raw остаётся PARTIAL. Никакого repair/export, semantic/retopo implementation, merge или release.

Рабочие Maya/Chrome/Bridge, пользовательские сцены, auth/ACL/pairing не изменялись. Панель и demo намеренно isolated-only. Production bootstrap ещё не реализован: [план следующего этапа](PRIMARY_DEPLOYMENT_PLAN.md) требует конкретного проверенного change set и одного точного owner GO перед применением.
