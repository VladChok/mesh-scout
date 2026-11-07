# FORGE в рабочем профиле Maya: явный операторский bootstrap

Этот модуль отличается от isolated demo. Он подключает только уже работающий проверенный P03 receiver внутри **точного рабочего профиля Maya**. Импорт модуля и создание script/shelf bytes ничего не устанавливают и не запускают. Применение, baseline/backup, source packet и проверка отката принадлежат отдельному deployment-процессу.

Операторская команда открывает панель **«Mesh Scout → FORGE · Рабочий профиль»**. Если обычный приёмник Mesh Scout не запущен, команда показывает понятный HOLD и просит запустить его обычным способом. Она не вызывает `bridge.start`, не перезапускает приёмник, не загружает сцену и не меняет текущий selection. Никаких isolated marker или `allow_isolated=True` для рабочего профиля нет.

## Конфигурация и проверка

`config.py::FIELDS` задаёт закрытую локальную schema `mesh-scout-forge-operator-host/v1`, `mode=PRIMARY_PROFILE`. `profile_root` соответствует `cmds.internalVar(userAppDir=True)` — корню Maya, **не** папке `2026`. `scripts_root` соответствует `userScriptDir`. Конфигурация закрепляет import/output/job roots, origin, SHA существующего pair-файла, fixed17556/17557, exact runtime/P03 source cohort, binaries, FORGE host config и frozen RC02. Сам token не записывается в новый конфиг и не показывается в UI/логе. Paths/commands/config никогда не поступают из browser wire.

Допускаются целиком два независимо известных P03 source cohort: базовый принятый P03 и `P03_3_IMAGE16_AND_789e0b`. Второй связан с exact source/readback `9ecdb5c71a3c08e103f9c9c1010d6c4f867bf8a5` и тремя clean handlers accepted `789e0b21095fddb14cc230ac1fb5ceb370b588c6`. Проверяется raw SHA каждого фактического файла и известный LF-normalized whole cohort. Произвольные новые live hashes не становятся доверенными после самоподписания конфигурации; неизвестная смесь даёт HOLD.

Перед подключением проверяется **реально загруженный** код receiver class, nested HTTP handler, tick и timer callback через существующий утверждённый P03 read-only verifier. Сам verifier независимо сверяется с pinned raw source до каждого вызова. Существующий listener17556 должен принадлежать этому Maya PID, socket/thread должны быть живы, timer включён, текущий writer — исходным receiver writer. In-flight uploads/imports/queues блокируют hot-attach. Занятый17557 даёт HOLD; запасного порта нет.

Новый script использует временный MetaPathLoader только для точных предварительно проверенных raw Python bytes. Проверяется полный runtime inventory; `.pyc`, `.pyd` и дополнительные Python-модули дают HOLD. Foreign/cached aliases не удаляются и не перезагружаются. Проверка ожидаемых функций/классов, globals/code и локальных imported aliases не пропускает чужую замену из-за изменённого `__module__`. Finder удаляется после вызова; `sys.path`, bytecode preferences и environment не переопределяются.

## Новый импорт и явная проверка

Сначала нажми FORGE, затем выполни **новый обычный** Mesh Scout Clean или Raw импорт. P04 observer регистрируется до него. Все существовавшие к моменту подключения job IDs навсегда исключены из нового ledger, даже при повторном `write_receipt(old_id)`. Старые jobs/receipt-файлы не усыновляются. После действительного terminal receipt Inspect работает с исходным GLB и exact byte SHA receipt. Истечение TTL не продлевается; интерфейс просит новый импорт.

UI и browser обращаются к одному trusted Companion. Inspect остаётся явным, single-flight, bounded read-only FORGE operation в отдельных дочерних QA-процессах. Полная runtime/config/executable/P03 integrity повторно проверяется до и после запуска; drift блокирует child. Receiver/generation/instance/socket/pair changes переводят контекст в HOLD. Exact активное задание сохраняет отмену даже при expiry/restart. Raw/PARTIAL не становится Clean; asset/topology/artistic acceptance остаются NOT_VERIFIED.

Закрытие окна снимает только polling UI; observer/companion остаются доступны браузеру и повторному открытию. Shelf содержит отдельную явную Disconnect. Она отказывает при pending/active работе, затем удаляет только собственный UI и observer/service, сохраняя чужие более поздние callbacks. Повторное подключение создаёт новый пустой ledger; restart не даёт автоматического reconnect/adoption.

`prepare.render(config_path, config_sha256, runtime_root, runtime_code)` возвращает только bytes двух новых файлов: `mesh_scout_forge_p04.py` и `shelf_MeshScout_FORGE.mel`. Генератор не вызывает `saveShelf`, userSetup, autoload, file writes или сценовые команды. `deploy.py` управляется отдельно ORCHESTRATOR и не входит в runtime14-файловый пакет. Frozen FORGE и существующие P03 product bytes не меняются.

Shelf action читает script по точному `scripts_root`, проверяет SHA сгенерированных bytes и исполняет только этот raw source во временном namespace. Обычного `import mesh_scout_forge_p04`, stale `.pyc` или доверия к уже кешированному outer entry нет. Далее script проверяет весь граф runtime как описано выше.

Для подготовки до установки будущих config/script destinations используй keyword `config_bytes=<точные проверенные bytes>` у `prepare.render`. Их SHA должен совпасть с `config_sha256`; чтения ещё не установленного destination и записи файлов нет. Без этого keyword допускается чтение уже подготовленного pinned config.

Focused tests моделируют source/config/state negatives и используют настоящий accepted verifier с новым ephemeral receiver для проверки live-code anchors, без Maya initialization и без основных портов. Это source evidence; native profile rehearsal и фактическая рабочая установка должны получить отдельную реальную проверку, а не synthetic PASS.
