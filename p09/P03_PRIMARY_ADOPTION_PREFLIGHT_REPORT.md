# P03 PRIMARY ADOPTION PREFLIGHT

**READY_FOR_OWNER_P03_CUTOVER_APPROVAL**

**P03_PRIMARY_DEPLOYMENT=HOLD · P03_PRIMARY_E2E=NOT_RUN · FORGE=HOLD · PUBLIC_RELEASE=HOLD.** Это результат подготовки, не разрешение на установку.

Задание: [FRIDAY6662055781](https://github.com/VladChok/mesh-scout/pull/22#issuecomment-6662055781), Draft [PR22](https://github.com/VladChok/mesh-scout/pull/22). Принятый P03 source pin **028e110080eef83ca7e88087b5dd52cf533de56f**, P02 base3a1eb4b7e4303893a112c68ad8771041072507a5. Принятые source/GPU/Blender/mayapy QA и [Windows CI42053999599](https://github.com/VladChok/mesh-scout/actions/runs/42053999599) использованы повторно как доказательства; прежние четыре source-агента и исследования не перезапускались. Новая работа: read-only installed inventory, один ручной read-only снимок владельца и scratch/security proof. Production payload не изменён.

## Фактические проверки

| Проверка | Результат |
| --- | --- |
| Основной Chrome | PASS по свежему подтверждению владельца: IDphnlbpccdjaoiekeaideeabkmfjpmlmi включён, загружен из прежнего `%LOCALAPPDATA%/MeshScout/extension`, Send/захват/Preview не выполнялись. Другие вкладки, профиль и токены не читались. Off/On/Reload не выполнялись |
| Установленная P02 | PASS: все28 файлов побайтно/SHA и по полному захваченному security/metadata snapshot совпадают с accepted installed-after P02. Исторический приватный backup и сохранённые3 P02 candidate проверены; новый комплект не подменялся прежним трёхфайловым инструментом |
| Процесс/порт | PASS: единственная Maya PID50436, creation2026-11-05T13:55:46.7902900Z; loopback17556 принадлежит ей. Финальный OS-снимок подтверждает тот же процесс и listener. Не посылались команды процессу или HTTP-запросы Bridge |
| Реальные корни Maya | PASS: владелец выполнил ограниченный read-only инспектор. Все4 загруженных Mesh Scout модуля, converter path и все6 обнаруженных module candidates — `MAYA_USER_SCRIPTS`, sys.path index40. APP mirror не является текущим кандидатом; пути сохранены только приватно |
| Receiver/Timer/очереди | PASS на момент ручного снимка: receiver class соответствует загруженному модулю, thread/socket/port17556 и owned Timer callback живы, enabled=true, ticks16215, last_tick_age0.11s. busy/pending=false, queue/ready/uploads0. Семь выбранных code anchors совпали с compilation дисковых исходников. Это не доказательство каждого Python object в памяти и не бессрочная гарантия простоя |
| Текущая сцена | HOLD для любого автоматического закрытия/сброса: unnamed, **modified=true**,0meshes/0refs, cm/Y-up. Эти числа не означают расходность. Никакой save/reset/discard/import не выполнялся; перед cutover нужно новое решение владельца о конкретной сцене |
| Точная область | PASS: **17 физических целей:13 extension +4 active-user Maya**;11 замен и6 созданий. APP mirror6,21 unchanged extension neighbor,2 unchanged USER dependencies, userSetup/pair/native защищены |
| Новый backup/staging | PASS:40 оригинальных файлов (28+6+6), original security/metadata,6 явных отсутствий,17 canonical candidates и private manifest. Только owner+SYSTEM; SHA/privacy повторно проверены после тестов. Старые backup не изменены |
| Scratch/recovery | PASS: независимый свежий прогон19/19, полный17 forward/reverse rollback, real child-process crash после OS swap до VERIFIED, durable INTENT reconciliation без apply replay, ошибки обоих доменов/partial, foreign bytes/ACL/owner, new-file cleanup guards, пути и tampered/missing backup |
| ACL | PASS: реальная модель parent inheritance на копиях. EXT4→new-file4; USER parent6→natural new-file5, как у существующих5-ACE модулей. Windows объединяет наследуемые ACE. Stage DACL copy count0, owner/group setters0; требуется точное natural security match, иначе HOLD. SACL UNVERIFIED_NO_PRIVILEGE_REQUEST |
| Финальная сохранность | PASS:40 installed files,3 parents и4 protected states перепроверены после независимого прогона; SHA/security/creation/write/attrs не изменены. Никакого installed staging или ACL setter |
| Own smoke fixture | PREPARED / HTTP PASS: прежний квалифицированный UV-cube/two-parts HTML6970bytes, SHA1fc144d2aef7a90da4ef8951cffb3e35bb37c09c4236d95598293181b988f9a7. Только loopback availability; сервер штатно остановлен, порт закрыт; браузер/GPU/Send не запускались |

Доказательства: [owner attestation](P03_PRIMARY_PREFLIGHT_EVIDENCE/owner-attestation.json), [runtime](P03_PRIMARY_PREFLIGHT_EVIDENCE/live-readonly.json), [финальная ОС](P03_PRIMARY_PREFLIGHT_EVIDENCE/os-final.json), [финальный disk/backup check](P03_PRIMARY_PREFLIGHT_EVIDENCE/final-disk-check.json), [независимое review](P03_PRIMARY_PREFLIGHT_EVIDENCE/P03_PRIMARY_PREFLIGHT_INDEPENDENT_REVIEW.md), [19-case result](P03_PRIMARY_PREFLIGHT_EVIDENCE/independent-scratch.json). В initial cohort independent JSON поле runtime=PENDING отражает ранний снимок; оно разрешено последующим [live independent check](P03_PRIMARY_PREFLIGHT_EVIDENCE/P03_PREFLIGHT_LIVE_INDEPENDENT.json).

## Точные17 целей

`EXT/file` означает source `p09/payload/extension/file` → подтверждённый installed extension root. `MAYA_USER/file` означает source `p09/payload/maya/file` → **фактический Maya internalVar(userScriptDir)**. Приватная карта содержит абсолютные пути; публичный отчёт их не раскрывает. Шесть новых файлов сейчас отсутствуют. Кандидаты — точные **canonical Git LF bytes** pin028e110, а не случайные CRLF bytes рабочей копии. [Машинная таблица](P03_PRIMARY_PREFLIGHT_EVIDENCE/cohort-17.json) дополнительно содержит Windows-source SHA. Неизменённые соседи не нормализуются и не перезаписываются; ZIP/binary не меняются.

| Цель | Операция | Installed P02 SHA-256 | Подготовленный P03 SHA-256 |
| --- | --- | --- | --- |
| EXT/background.js | REPLACE | `dfcb757d5d0a387770e907462dbb406efb02efd9a3a810ec23b88a25ae3b7b05` | `4c2b5a60822c5c1278b340a7b6efd574467c14070ca9b400b571e7ce1636b9e5` |
| EXT/direct-bridge.js | REPLACE | `b473d94755a6d253c48e7e930edd23dd7c8cce68f2920614cd45e2666ef84b2c` | `4b85217e644428703888744ba6f5c7fd06b0ad1d9560b32aa824858a197d05d3` |
| EXT/direct-popup.js | REPLACE | `bc5276a94129931744f9e720d0a72e565ca9a004dd125eed64751dce627edf37` | `c2de43b64b8abfe1625d26c1d666a1fa9254789b9d8290a695fbef0b5f2476ff` |
| EXT/p03-review-content.js | CREATE | `ABSENT` | `1a3f8a4c934132afb8ea6c7fdcc9dd9e0170b6149936e7f8e9a1d928a3f958cd` |
| EXT/popup.html | REPLACE | `469d8ac2d7a8c55b13b216c85d131d408a81f0ec57fb92f44b7986c29f29cd5c` | `7e02c4b2863e86fd0dc9d4371e7ffc1dd557921ee2a5ccd1dd1c592d5509cbe2` |
| EXT/review-controller.js | CREATE | `ABSENT` | `dcd88cf9e9ab013e94475c983b3bc6aab3156bc4894740b9d8e57cda4e6e2391` |
| EXT/review-store.js | CREATE | `ABSENT` | `ca615d5bcf341bb8c5fcef83babd2b3759fc0268b7bfac6d082ee42efc0626cb` |
| EXT/review-ui.js | CREATE | `ABSENT` | `a3470106942c9dc3667814bfd9037f9811e2aa5088afe33b5ee311695a5e4832` |
| EXT/review.css | CREATE | `ABSENT` | `73f3917a56d7285fc728e2685ea9b39b4cc9199aacafa053c8d923fa8be8e18d` |
| EXT/review.html | CREATE | `ABSENT` | `3ef3539efe373782378dfeedf1214d5201be66f8554146c5ad2b879843cec795` |
| EXT/ripper-bridge.js | REPLACE | `e94b5398f4e1c6bbbe4c206b0fcc3440b3ae23003ed3ba006bd13cff5e376ea3` | `6763ea8b397ae7f94ebfbed860af7b7439a730f0dac6606e3eff141d7c181d6b` |
| EXT/vendor/webglripper/viewer.js | REPLACE | `32133d98118c851b9296f6870df284e577844a138242f83257f023d28ec37568` | `78d415c66a3ac4b7412b3b209d2537b143be2fdf0214f1e9322a8eb839b25611` |
| EXT/vendor/webglripper/webglripper.js | REPLACE | `42f79a569d55175119c296813be159c7f672e54eeafca09d1e41c359df381cab` | `3c40e0a7d5c6d8cd3019469afa931cda53ff05c97344b2105728cae2520ec938` |
| MAYA_USER/maya_convert.py | REPLACE | `abedf94d80b4513028b5bdb90108460ac336a8305f298e5bde39d61b3f9676cd` | `37fa01db08de3acc34572f1a1f8765286a7087401488d29b13ccf81568817cb3` |
| MAYA_USER/mesh_scout_clean_maya.py | REPLACE | `a84f87629539e4df55b7c36d2cc7290bf60e600609353e6e849dba5cbd63b2ef` | `84fff3b2b3dab78653c2d2699bb28e74c73e4b347694a70ee9d72afa5593873e` |
| MAYA_USER/mesh_scout_maya.py | REPLACE | `581f1fb1230cade4a8844dca37ae40b7cc50b15902c32998e258872e640fe949` | `a10c890bcd16e86a413050597484c4227dbeddbb10c2416ce353bbc0f9723061` |
| MAYA_USER/mesh_scout_receiver.py | REPLACE | `0975c9b47c34cc5ff88a6ba80c1535cf1a5493e43116f0fc295d294d804107b1` | `05aed510f68a191a603a9f7962193b463ede5c0e97f9f94eb127ee268062d4db` |

Это не обновление всей папки extension или Maya scripts. После будущей успешной установки extension будет34files; active USER остаётся6modules. Всего наблюдаемый набор с защищённым APP mirror —46 файлов вместо40.

Неизменяемые USER dependencies: `mesh_scout_clean_topology.py`, `mesh_scout_clean_blender.py`. Все21 existing extension neighbors и эти2 dependencies проверены на source equivalence к P03, с сохранением original raw SHA; ZIP сравнен побайтно. [Protected neighbors](P03_PRIMARY_PREFLIGHT_EVIDENCE/protected-neighbors.json), [security commitments](P03_PRIMARY_PREFLIGHT_EVIDENCE/security-commitments.json).

**APP_MAYA_MIRROR остаётся P02, намеренно вне17 целей.** Сейчас он не участвует в sys.path/CONVERT. Это protected latent fallback, а не согласованный P03 ресурс установщика. Если при новом startup обнаружится этот корень либо понадобится Repair/изменение startup precedence — STOP: потребуется отдельно рассмотренная расширенная область. Нельзя молча добавить ещё4 mirror-замены, менять userSetup или запускать старый installer/uninstaller. Привязка, Native Messaging manifest/exe и manifest/key/ID расширения сохраняются.

## Порядок после отдельного owner GO

1. **Новая проверка и backup.** Подтвердить ID/path/idle Chrome, актуальные PID+creation/profile/module roots и Receiver/Timer/queues/uploads; заново сверить40 snapshots, protected4, six absences, source pin и candidate17. Обновить приватный backup непосредственно перед cutover; нынешний снимок не бессрочное разрешение. Любое изменение источника, owner/ACL, процесса или неожиданной сцены — HOLD.
2. **Владелец защищает сцену.** Текущая dirty unnamed scene не разрешена к discard. Владелец сохраняет нужное самостоятельно либо явно подтверждает расходность именно свежепроверенной сцены. Агент не сбрасывает dirty flag, не сохраняет сцену автоматически и не закрывает её по числу мешей. Выделить согласованную расходную сцену для последующих двух smoke.
3. **Остановить обоих потребителей, только по новому разрешению.** Владелец поддерживаемым UI выключает только Mesh Scout на chrome://extensions; Off подтверждается. Основная Maya штатно закрывается после решения о сцене; фактический выход нужного PID и свободный17556 проверяются. Без hot reload, stop/start живого Bridge, force-kill, второго QA-экземпляра вместо основного или закрытия всего Chrome. Если GUI-driver неисправен, используются только эти минимальные ручные действия владельца.
4. **Новая17-file generation при обоих неактивных потребителях.** Проверить все expected old/ABSENT и все staged bytes до начала. Работать под тем же обычным Windows owner, без UAC/привилегий и без других писателей целевых файлов; при иной identity — HOLD, не takeownership. Создавать уникальные stages рядом с точными целями на том же volume из приватных bytes, **не переносить приватные файлы с их DACL в installed root**. Natural stage owner/group/DACL/control/attrs должны точно совпасть с исходной целью/доказанным шаблоном для new files; иначе HOLD, без автоматического ACL repair. Перед каждым OS swap durable INTENT с before snapshot, SHA, stage/FileID; после — SHA/security/metadata/full-neighbor check и VERIFIED. Порядок соответствует scratch: EXT13, затем USER4; пользовательские scripts-dir целиком не заменяются.
5. **Activation barrier.** Между файлами нет общей атомарной filesystem-транзакции. Безопасное переключение поколения обеспечивается тем, что Chrome extension OFF и Maya полностью вышла до первой записи и остаются неактивными до проверки всех17 и protected neighbors. Любой partial/crash — STOP без activation, blind retry или автоматического rollback. Journal reconciliation — отдельное действие. Нельзя активировать частично обновлённый extension или смесь модулей памяти/диска.
6. **Cold startup прежнего основного профиля.** Запустить обычную настроенную Maya без QA overrides и без переноса плагинов/prefs. Проверить новые USER4 SHA/anchors, неизменённые2 dependencies, фактический CONVERT/root/candidate resolution, единственный listener17556 её нового PID, Receiver/thread и **рост ticks между двумя read-only наблюдениями**. Проверить P03 capabilities `review_provenance_v1`/`maya_raw_preserve_v1` через отдельно разрешённую проверку получателя. Наличие Timer handle не заменяет firing proof. При ошибке startup/чужом профиле/неожиданном recovery-dialog — HOLD, не чинить userSetup или prefs. Обычный Maya quit/start может сам записать prefs; прямые записи агента запрещены, а байтовая неизменность всего профиля через штатный жизненный цикл не обещается.
7. **Только после receiver proof включить полный Mesh Scout P03.** Тот же ID/key/root, без чистки storage/preferences/IndexedDB, без QA token и rotation pairing/native registration. Проверить реальный popup/Preview/trusted confirmation UI без Send, saved recipient/Clean и понятные статусы. Новые страницы должны получить P03 content scripts; Reload/Off-On только Mesh Scout, не чужие расширения. При unknown persisted review/import — HOLD и reconciliation, не удалять защитную запись ради прохождения теста.

Прежний P02 UI + P03 receiver совместимы по старому протоколу, но это не разрешает частичную установку. P03 Preview со старым receiver не получает нужные capabilities и должен HOLD до upload. P02 quick send не используется как обход барьера. Version0.9.0/0.6.0 не определяет поколение; определяют SHA, реальные roots, capabilities и owned runtime. [Предложенный17-operation journal](P03_PRIMARY_PREFLIGHT_EVIDENCE/proposed-17-journal.json) имеет исключительно NOT_EXECUTED.

## Rollback — проверен на копиях, не выполнен на основной системе

- Условия те же: оба потребителя неактивны, точная identity, verified current baseline/candidate, целый приватный backup. Reverse order: USER4, затем EXT13. Перед восстановлением каждого файла полный guard; old/untouched оставить, candidate восстанавливать только при совпадении known SHA/security/metadata. Original raw bytes, SDDL/owner/group/control, Win32 creation/write times и attrs возвращены в scratch. Старые FileID не объявляются восстановленными; для удаления new files проверяется записанный **created FileID плюс SHA и полный snapshot**.
- New6 удалять только если именно наш созданный файл с matching identity/content/security; чужие новые файлы/правки/ACL/owner не перетирать и не удалять. Stale INTENT сначала сопоставить с реальным состоянием; scratch child завершён после swap до VERIFIED, новая recovery object подтвердила known stage/FileID и запретила forward replay. Неизвестные rollback phases/OS outcome — HOLD. Это process-crash proof одной границы, не сертификация всех power-loss сценариев.
- **Файловый rollback не undo сцены и не reset browser storage.** Успешный импорт, receipts/original GLB и P03 IndexedDB не удаляются; P02 игнорирует P03 DB. Unknown delivery остаётся HOLD; до его reconciliation не разрешать новые Send через откатную P02. Pairing/userSetup/native/prefs не «восстанавливаются» записью, поскольку агент их не изменяет. Не использовать старый uninstaller или массовые ACL/ownership команды.

## Подготовленные два smoke — сейчас NOT_RUN

Владелец отдельно разрешает **ровно1 Clean +1 explicit Raw** на собственных локальных fixtures и согласованной расходной сцене основного профиля. Сервер запускается на новом ephemeral localhost URL после GO и живёт до получения receipt; старые URL не переиспользуются. [HTTP-only готовность](P03_PRIMARY_PREFLIGHT_EVIDENCE/fixture-final.json); источник — прежний qualified owned HTML, без нового GPU исследования.

| Действие | Владелец / агент | Обязательное доказательство |
| --- | --- | --- |
| Scene/runtime baseline | Владелец выбирает/разрешает расходную сцену; агент read-only фиксирует baseline приватно | Новый PID/creation, USER/P03 cohort, ticking Timer, empty queues, старые объекты/UV/material graph hashes. Не выводить содержимое чужой сцены |
| Clean | Владелец: `/cube.html` → Preview → выбранный cube → trusted Clean confirmation **один раз** | Настоящие UUID/session/payload SHA, terminal done/CLEAN_PASS/rollback NOT_REQUIRED;8v/12tri/1component/6UVshells/12hardedges, UV/corner normals, minY/baseXZ/pivots0, TR0/S1, clean GEO/MAT/standardSurface+sRGB+existing original BaseColor PNG SHA, no FBX debris, old baseline unchanged, no save/reset/download |
| Raw | Владелец: `/two-parts.html`, выбрать только second part/index1 → отдельная Raw acknowledgement → **один Send** | Новый настоящий UUID/session/SHA; terminal RAW_IMPORTED_WITH_WARNINGS,24 source vertices/12tri, исходные parts/UV/normals/winding/position/material/BaseColor PNG SHA, no weld/no normalization/no Clean PASS. Не требовать Clean pivot/names/world-zero от Raw. Old baseline включает и предыдущий Clean asset |
| Проверка и завершение | Агент читает real receipts/файлы SHA и численные snapshots; screenshots только разрешённым GUI-способом | Один job на каждую отправку, состояние старых объектов и пользовательские настройки защищены; временные диагностические наблюдатели если отдельно разрешены — затем сняты, Bridge остаётся работать |

При первой ошибке/неподтверждённом результате остановиться: не повторять Send, не переключать режим автоматически, не удалять импортированные объекты или защитные записи. Положительный primary GUI/MTimer и primary Clean/Raw не заявляются заранее по mayapy/source QA.

## Контрольная точка FRIDAY / владельца

Можно рассматривать отдельное разрешение на **полный17-target cold cutover**, свежий приватный backup и conditional rollback, Off/On только Mesh Scout, штатное закрытие/обычный restart основной Maya после решения о сцене, реальную UI-проверку и два ограниченных ручных smoke. Пока таких действий не было. Смена PID/roots/сцены/SHA/ACL до GO требует свежей оценки, а не расширения разрешения по умолчанию.

Новый независимый reviewer использован только для этого preflight: nineteen-case scratch и installed postcheck PASS. Первичная гипотеза о6-ACE stage уточнена фактическим Windows наследованием: parent6 даёт child5, корректировать DACL не потребовалось. Review также усилило path/output/manifest guards и реальный durable crash proof. [Helper SHA](P03_PRIMARY_PREFLIGHT_EVIDENCE/helper-sha256.json). SACL недоступна без дополнительных прав; привилегии не включались. Отчёт не сертифицирует сторонние плагины или весь пользовательский профиль.

**Итог: READY_FOR_OWNER_P03_CUTOVER_APPROVAL.** Установленная P02, работающая основная Maya/Receiver и protected data сохранены. P03 ещё не установлен, primary E2E не запускался. FORGE не затронут, merge/public release не выполнялись.
