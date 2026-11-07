# Следующий этап: рабочая установка

Статус: `PREPARED_NOT_INSTALLED`. Operator bootstrap, текущая P03.3 cohort, точный193-файловый пакет и backup/restore rehearsal подготовлены. Фактическая отдельная Maya проверила подключение, новый Raw receipt, отключение и повторное подключение без усыновления старого receipt. См. [состав и инструкции](OPERATOR_HOST_PREPARATION.md). Рабочие программы и файлы не изменены.

## Что уже доказано

Настоящий Chrome/WebGL Ripper → P03 Clean/Raw → live receipt → явная кнопка FORGE → отчёт и 31 кадр прошёл в отдельных профилях. Нативная панель Maya 2026.3 также прошла GUI-проверку: Inspect, отчёт, повторный вызов session-кнопкой, сохранность исходника/receipt/QA-сцены и отзывчивость интерфейса.

FORGE Demo.cmd запускает отдельную Maya с собственным fixture и ручной кнопкой Inspect. Это доступная демонстрация, а не bootstrap рабочей Maya. Isolated-only marker нельзя ставить рабочему профилю или обходить ради установки.

## Подготовленный production bootstrap

Подготовлены и отдельно проверяются:

1. Явную операторскую команду, подключающуюся к уже действующему проверенному P03 receiver и его токену. Она не запускает новый Bridge и не усыновляет старые receipts.
2. Manifest с точными profile/import/job roots, executable/code pins и портами. Рабочий профиль должен называться рабочим, не QA.
3. Один новый script и отдельный shelf-файл: например, <MAYA_PROFILE>/2026/scripts/mesh_scout_forge_p04.py и <MAYA_PROFILE>/2026/prefs/shelves/shelf_MeshScout_FORGE.mel. Существующие P03-файлы, userSetup и чужие полки не меняются.
4. Инвентаризацию фактического unpacked extension44 и новых Maya destinations. Read-only процесс владельца подтвердил P09 LF плюс точный14-файловый IMAGE16 integration overlay; неизвестного source drift не осталось. Права доступа не менялись.
5. Точные новые bytes/SHA, резервную копию baseline и репетицию отката на копии. Занятый или изменившийся destination означает HOLD.

`operator_host` реализует отдельный рабочий bootstrap. Isolated launcher и его QA marker остаются прежним отдельным входом; рабочий профиль не выдаётся за QA.

## Одно разрешение перед применением

Когда исходники bootstrap, инвентаризация и откат готовы к просмотру, запросить один точный owner GO: список файлов и SHA, конкретный extension target/reload, новый Maya shelf/script, host roots и rollback. Подтверждение не требуется для каждого технического решения внутри подготовки.

Рабочие Maya с несохранёнными сценами не закрывать принудительно. Холодный перезапуск возможен после добровольного сохранения/закрытия владельцем либо через отдельно согласованный альтернативный профиль. Не менять auth/ACL/pairing, не заменять frozen RC02, не добавлять repair/export.

После разрешённого применения проверить supported Clean/Raw и unsupported HOLD, source/receipt SHA, неизменность исходных сцен и target inventory. Установка не повышает asset/topology/artistic acceptance и не разрешает реализацию Semantic Analyzer или Retopo Engine.
