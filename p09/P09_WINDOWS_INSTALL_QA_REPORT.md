# P09 Windows Install / QA Report

Дата: 2026-11-03, Asia/Krasnoyarsk. Задача: [issue #5](https://github.com/VladChok/mesh-scout/issues/5).

**Общий статус: HOLD. Главный критерий Chrome → «Отправить» → открытая Maya ещё не подтверждён. GUI PASS не объявляется.**

По уточнению пользователя работа сосредоточена на Maya; Blender GUI отложен. Управление интерфейсом было остановлено пользователем физической клавишей Escape. После этого UI-действия прекращены.

## Состояние установки и доказательств

| Проверка | Статус | Фактический результат |
|---|---|---|
| START_HERE.md и CODEX_INSTALL_QA.md | PASS | Прочитаны полностью до запуска установщика; документы использованы как описание задачи, а не дополнительное разрешение |
| SHA-256 входных файлов, ZIP CRC | PASS | Все три заданных SHA совпали; четыре ZIP без CRC-ошибок и небезопасных путей |
| EXE embedded payload ↔ source | PASS | Из исходного EXE извлечён embedded ZIP; 31 файл extension/Maya побайтно совпал с source bundle |
| Инвентаризация приложений | PASS | Maya 2026.3, Blender 5.2.3 LTS Steam, Chrome 155.0.8059.85 |
| Резервные копии | PASS | MeshScout, Blender user configs/addons, Maya 2026 scripts скопированы до установки; SHA-манифест сохранён локально |
| Исходный EXE: реальная установка | PASS | setup.log: сохранение прежнего pairing, Maya opt-in, Blender extension CLI success, Install completed |
| Пользовательская регистрация Native Messaging | PASS | Реальный HKCU указывает на `%LOCALAPPDATA%/MeshScout/config/native-host.json`; разрешён один стабильный extension ID |
| Настоящий NativeHost executable | PASS | Bootstrap возвращает правильный ключ только разрешённому extension origin; website/другое расширение/команда отклонены; ключи в доказательства не записаны |
| Автосопряжение именно Chrome → NativeHost | HOLD | NativeHost проверен непосредственно. Chrome Reload выполнен пользователем; новое получение ключа из расширения независимо не зафиксировано |
| Maya opt-in: сохранность userSetup.py | PASS | Исходные байты сохранены; исходный скрипт дополнен P09-блоком, установщик создал backup |
| Maya opt-out / repair / uninstall | PARTIAL | Windows Go-тесты реальных файлов и отдельного HKCU QA-ключа прошли; полный цикл через GUI исправленного EXE не выполнен |
| Реальные DCC listeners | PARTIAL | Одновременно наблюдались 127.0.0.1:17553 (Blender) и 17556 (Maya). После перечитывания Maya-модуля 17556 перестал слушать; восстановление GUI не подтверждено |
| Изменение открытых сцен агентом | PASS | Агент не закрывал, не сбрасывал и не сохранял пользовательские GUI-сцены. Скрипт Maya зафиксировал baseline: 56 node UUID, modified=true |
| GLB → Maya engine | PARTIAL | Настоящий mayapy/FBX: 1 mesh, 3 vertices, 1 UV set, 3 UV coordinates, 1 PNG, 1 linked albedo |
| GLTF + BIN + PNG → Maya engine | PARTIAL | Те же измерения; правильные зависимости и исходные байты PNG |
| OBJ + MTL + PNG → Maya engine | PARTIAL | Геометрия/UV и albedo подключены; исходные изображения сохранены |
| Chrome GLB → уже открытая Maya GUI | HOLD | Успешного browser receipt и after-screenshot нет |
| Chrome GLTF + BIN + PNG → Maya GUI | HOLD | Успешного browser receipt и after-screenshot нет |
| Chrome OBJ + MTL + PNG → Maya GUI | HOLD | Успешного browser receipt и after-screenshot нет |
| Прямой локальный протокол → открытая Maya GUI | HOLD | Попытка записана отдельно от Chrome; завершилась ConnectionRefusedError 10061 до отправки модели |
| WebGL Ripper Advanced → Maya | HOLD | В настоящем Chrome виден работающий синтетический текстурированный WebGL-куб; capture/export/import не подтверждены |
| Blender GUI и P07 GUI regression | HOLD | Отложены по указанию пользователя; GUI PASS отсутствует |
| Blender backend → FBX adapter | PARTIAL | Настоящий Blender 5.2.3 импортировал три формата, сохранил UV и исходные изображения; это не Chrome/GUI E2E |
| Offline receiver | PASS | Отсутствующий Maya receiver даёт реальный отказ соединения; ложный success не получен |
| Negative transport/security tests | PASS | 13 проверок: token/origin/Host, checksum, malformed GLB, traversal/symlink/ratio, chunk bounds, cancel/repeated ID, codec HOLD, port exclusivity |
| Исправленный Windows installer build | PASS | Собран из проверенных исходников переносимым Go 1.27.3; GUI установка этого нового EXE ещё HOLD |

## Среда и происхождение файлов

- Maya: `E:/apps/Maya_2026/Maya2026/bin/maya.exe`, product version `26.3.0.3310` (Maya 2026.3).
- Blender: `E:/apps/steam/steamapps/common/Blender/blender.exe`, `5.2.3 LTS`, build `e13b728c6880`.
- Chrome: `C:/Program Files/Google/Chrome/Application/chrome.exe`, `155.0.8059.85`.
- Windows: реальная локальная Windows x64; точная сборка ОС зафиксирована в `P09_TEST_ARTIFACTS/environment.json`.
- В PATH отсутствовали Python/Go. Python-тесты выполнены настоящим bundled Python Blender. Go загружен в рабочую папку с [официального источника](https://go.dev/dl/?mode=json), SHA проверен; системная установка Go не выполнялась.
- Архив P09 не был опубликован в исходном репозитории. Его исходники добавлены отдельно в `p09/`, поверх неизменённой базовой ветки `baseline/p05-v13`.
- Рабочая ветка: `codex/p09-windows-qa-20261103`. Draft PR: [#6](https://github.com/VladChok/mesh-scout/pull/6). P06 PR #1 и P07 PR #3 не изменялись. Merge и release не выполнялись.

| Файл | SHA-256 |
|---|---|
| MeshScout-P09-QuickSetup.zip | `ebcf2c4005de67385ce2a9eec5d8b223438877f5fe5719624a7c831fb7e6b584` |
| Исходный MeshScout-Setup-P09.exe | `6a6a3f02b72389c1f0caed1b69be3a1ec1935502c3920e039142f5d74294f3b2` |
| MeshScout-P09-Source.zip | `06249c084174f44f5d16f14bcb240b9abd7f738152a36e669bf17deda451406f` |
| Исправленный MeshScout-Setup-P09-QA.exe | `bb952891216cb1103a499a6e635c730c6816f68ff29021cdbe9c3145e2c05455` |
| Контрольный PNG | `f98da5e423d2134c6aefb635f3ec27a7c951726f327c2a23f5aad88f5010dca7` |

## Обнаруженные ошибки и исправления

### 1. FBX мог обновлять существующие одноимённые объекты

Воспроизведение: импортировать GLB и GLTF с одинаковым именем mesh. При стандартном FBX Add-and-Update повторный импорт не создавал mesh и мог сопоставлять существующее имя вопреки namespace. Ошибка воспроизведена настоящим mayapy.

Исправление: использовать `FBXImportMode add` только на время импорта и восстанавливать прежний режим в finally; namespace включает полный UUID. Поведение режима соответствует [документации Autodesk Maya 2026](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Interoperability/files/GUID-699CDF74-3D64-44B0-967E-7427DF800290.htm).

Проверка: три последовательных импорта при существующем `P09_Triangle` и материале `P09_Albedo`. Матрица исходного объекта, цвет исходного материала и прежние node UUID сохранены; FBX import mode восстановлен.

### 2. Albedo не подключалась к FBX phong/lambert

Воспроизведение: FBX создаёт shader с входом `.color`; P09 проверял только `.baseColor`.

Исправление: выбирать доступный вход baseColor/color и emissionColor/incandescence; sRGB для цветовых карт. Неподдерживаемые входы, normal/ORM/opacity получают явные предупреждения.

Проверка: реальный Maya file node → `P09_Albedo.color`, sRGB; SHA исходного и скопированного PNG совпадает. Полная PBR fidelity остаётся PARTIAL.

### 3. Неверные UV в receipt

P09 всегда записывал `uv_layers=0`, а UI ожидал отсутствующее поле `uv`. Добавлены реальные Maya `polyUVSet`, `polyEvaluate(uvcoord=True)`, количество UV-мешей и UV-координат. Измерено: 1 UV set / 3 coordinates для каждого triangle fixture.

### 4. Отменённая задача и результат от старого receiver

Отменённая queued-задача могла попасть в конвертацию; устаревший результат worker мог сбросить busy новой задачи. Исправлены обе ветки; отдельные unit tests прошли. Это не заявляется GUI-проверкой cancel.

### 5. Неудачный импорт оставлял новые nodes

FBX import не является надёжно undoable. Проверка с намеренным отказом подключения текстуры выявила остаточные nodes. Исправление удаляет только nodes, созданные текущим Add-импортом; `undo()` не вызывается, чтобы не отменить предшествующее действие художника. Реальный mayapy error-injection test подтверждает восстановление исходного набора UUID.

### 6. Удаление P09 отключало общую установку MeshScout

Исходный uninstaller без проверки удалял общий NativeHost key, удалял pair.json, отключал Blender autostart и не восстанавливал P08-файлы. Удаление Maya marker также оставляло добавленный перевод строки.

Исправленный installer сохраняет первый pre-P09 snapshot затронутых файлов и прежнюю регистрацию. Repair сохраняет этот snapshot. Uninstall восстанавливает прежние байты/регистрацию, удаляет новые принадлежащие P09 файлы и сохраняет более поздние пользовательские правки. Maya-блок удаляется вместе с собственным начальным переводом строки без изменения соседнего кода. При отсутствии snapshot исправленный uninstaller останавливается, сохраняя общую установку. Выполняющийся EXE и rollback snapshot могут остаться на диске; это отражено в логике/журнале.

Проверки Windows: новый install, прежний P08 NativeHost, repair, точные CRLF-байты userSetup, правки пользователя после установки, новые owned files — PASS на изолированных файлах и отдельном HKCU QA-ключе. Полное GUI-удаление рабочей установки не выполнялось.

### 7. Windows скрывал отказ oversized chunk сбросом TCP

При CHUNK+1 Windows мог сбросить socket с непрочитанными байтами; клиент не получал JSON 400. Добавлено ограниченное чтение почти допустимого блока перед закрытием. Большие тела не вычитываются без ограничений. Все 13 transport tests после исправления PASS.

### 8. Диагностика запуска и кнопка Maya

Кнопка Start/Stop теперь обновляет надпись при изменении receiver. Ошибка регистрации Maya timer закрывает уже созданный socket и показывает HOLD вместо утечки receiver. Эти изменения собраны и проверены исходными тестами; реальные GUI restart/recovery остаются HOLD.

## Реальные измерения Maya backend

Проверялись настоящие Blender и mayapy, без подмены DCC API. `cmds.file(new=True)` использовался только в отдельном mayapy-процессе, не в GUI пользователя.

| Fixture | Mesh / вершины / UV coords | Текстура | Мировые bounds в Maya (см) |
|---|---|---|---|
| p09.glb | 1 / 3 / 3 | 1 исходный PNG, albedo linked | примерно (100,200,300)–(200,300,300) |
| p09.gltf + BIN + PNG | 1 / 3 / 3 | тот же SHA, albedo linked | примерно (100,200,300)–(200,300,300) |
| OBJ + MTL + PNG | 1 / 3 / 3 | тот же SHA, albedo linked | примерно (0,0,0)–(100,100,0) |

GLTF/GLB: Y-up, метры → Maya Y-up, сантиметры; измеренные bounds соответствуют исходным координатам с погрешностью FBX около 0.00002 см. Более сложная иерархия, negative scale, skin и animation этой проверкой не покрыты.

## Тесты и команды

- Node P09: **7/7 PASS** (`node --test` с явным списком `tests/*.cjs`).
- Python P09: **10/10 PASS** (`python -m unittest discover -s tests -p 'test_*.py' -v`).
- Native Go: **3/3 PASS** (`go test -v ./...`).
- Installer Go: **4 top-level tests PASS**, включая 2 подслучая реального HKCU.
- P06/P07 receiver against P09: **13/13 PASS** после Windows transport fix.
- Настоящий Maya backend: три формата, одноимённые существующие объекты, восстановление FBX-настройки, failure cleanup — **PASS на уровне backend**, итог fidelity **PARTIAL**.
- `build_from_source.py`: **PASS** для исходного и исправленного исходного дерева; совпадение EXE-хеша разных toolchains не заявляется.

Сырой запуск старой P07 test suite против P09: Node 41/45; Python 23/26. Ошибки Node относятся к старому ожиданию Basic по умолчанию, версии 0.7.0 и побайтной идентичности standalone/extractor transport, который не входит в отдельный P09 bundle. Python: старый mock bpy без user_resource, Windows default text encoding и реальный TCP reset oversized chunk. Последний исправлен и перепроверен. Общий P07 regression PASS не объявляется; сырые неудачные логи сохранены.

## Артефакты и скриншоты

В `P09_TEST_ARTIFACTS/` находятся package-integrity.json, environment.json, installer-original.log, native-host-live.json, baseline/fixed test logs, build logs, fixture hashes, Blender/Maya backend measurements, Maya protocol failure log и диагностические скрипты.

**Скриншоты Maya/Blender не получены.** Внешний Windows capture многократно завершился `FrameArrived timed out` / `window capture timed out`. Подготовлен capture через API Maya, но успешного GUI-импорта для after-снимка не было. Наличие окна, user confirmation или результат mayapy не заменены заявлением GUI PASS. Chrome WebGL cube был виден в живом browser screenshot, но его GPU export/import не проверен.

## Что установлено сейчас

- Исходный P09 EXE выполнен на рабочем Windows-профиле. Прежний P08 EXE сохранён, ключ pairing повторно использован.
- Исправленные Maya scripts скопированы в LocalAppData/MeshScout/maya и Documents/maya/2026/scripts; оригинал P09-модуля отдельно сохранён перед hotfix.
- Не все последние изменения подтверждены в памяти GUI: на последней проверке порт 17556 отсутствовал. Повторный запуск Bridge и GUI E2E остаются HOLD.
- `MeshScout-Setup-P09-QA.exe` — **новый QA-кандидат**, собран, но не прошёл повторную GUI-установку. Его snapshot rollback не распространяется задним числом на уже выполненную исходную установку.
- Исходный установленный uninstaller содержит описанный дефект. Его запуск для рабочей установки не проверялся и для восстановления P08 использовать его нельзя.
- Полные локальные резервные копии находятся в `work/backups/`; они содержат пользовательские конфиги и не публикуются в Git/PR. Pairing tokens не опубликованы.

## Оставшиеся release gates

1. Восстановить 17556 в открытой Maya и проверить real Chrome bootstrap без ручного ключа.
2. По одному отправить p09.glb, p09.gltf и OBJ из Chrome; собрать успешные browser receipts, before/after Maya screenshots, Outliner/UV/Hypershade и независимые измерения сцены.
3. Advanced WebGL Ripper: textured GLB, non-compact mode, Maya import, UV и shader graph, truthful partial warnings.
4. Maya PBR normal/ORM/AO/roughness/metallic/opacity остаются HOLD/PARTIAL. Draco, Meshopt, KTX2, WebP, procedural shaders, WebGPU, skin/animation не объявляются поддержанными.
5. Full GUI install/repair/uninstall candidate, Maya opt-out, restart/recovery, GUI cancel/repeated import.
6. Blender GUI / P07 full regression — отложены пользователем.

**Release / merge: HOLD.**
