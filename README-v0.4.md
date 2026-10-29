# Mesh Scout v0.4 · Blender Bridge

**Chrome → WebGL GLB / URL model / ZIP → Blender → `.blend`, `.fbx`, `.glb`, `.obj`, `.stl`, `.usd`**

v0.4 сохраняет возможности Mesh Scout v0.3 (файлы, HTTP Network Inspector, BLOB и экспериментальный WebGL GPU Capture) и добавляет **Blender Extension, упакованный по официальному формату** для Blender 4.2+ и автономный CLI-конвертер без отдельного Python.

Весь процесс происходит на компьютере пользователя; файлы не отправляются в облако. Blender сам обрабатывает геометрию, UV, доступные материалы и найденные текстуры через свои импортеры.

## 🟢 Шаг 1 — обновить Chrome

1. Распаковать архив в постоянную папку, например `C:\Tools\MeshScout-v0.4`.
2. `chrome://extensions/` → Developer mode → удалить прежнюю тестовую Mesh Scout v0.3 → **Load unpacked** → `mesh-scout-v0.4/extension`.
3. Запустить Mesh Scout. Появился бирюзовый блок **Blender Bridge** с кнопками **«Получить аддон»** и **«Как включить»**.

## 🔵 Шаг 2 — установить Blender Bridge

1. В Mesh Scout нажать **Получить аддон** (или взять `mesh_scout_blender_bridge_addon.zip` из корня основного архива).
2. Blender 4.2+ → **Edit → Preferences → Get Extensions** (или **Add-ons**) → меню справа сверху **Install from Disk...** → выбрать ZIP **без распаковки**.
3. Включить **Mesh Scout Blender Bridge** в списке аддонов.
4. В Blender 3D View нажать **N** → вкладка **Mesh Scout**.
5. Убедиться, что **Папка загрузок** соответствует Chrome Downloads. Нажать **▶ Следить**.
6. По умолчанию включены **Автоимпорт в сцену** и **Автоконвертация (фон)**, форматы `.blend` и `.fbx`. Можно отключить импорт в открытую сцену, чтобы работал только фоновый конвертер.

**Если скачанный аддон не появляется:** Blender → Preferences → Get Extensions, кнопка Refresh Local / перезапустить Blender. Если на компьютере Blender 4.0–4.1, используйте исходную папку аддона как legacy (не extension); основной ZIP рассчитан на Blender 4.2+.

## 🟣 Шаг 3 — из WebGL в Blender

1. Открыть страницу с 3D, где у вас есть право экспортировать модель.
2. В Mesh Scout включить **Захват + перезагрузка**, затем **CAPTURE FRAME → GLB**.
3. Подвигать сцену, чтобы WebGL сделал новый draw call.
4. Файл `mesh-scout-gpu-<host>-<date>.glb` окажется в Downloads.
5. Если Blender Bridge следит за этой папкой, он обнаружит файл после завершения записи (два одинаковых опроса с интервалом 2 сек), импортирует в открытую сцену и запустит **отдельный Blender-процесс** для экспорта.
6. Файлы создаются в `Documents/MeshScoutConverted/<model>-<timestamp>-<id>/`. Там же лежат `mesh-scout-report.json` с числом мешей, вершин, полигонов, материалами, SHA256 источника и возможными предупреждениями.
7. Кнопка **Открыть .blend** запускает **новое** окно Blender, не перезаписывая текущий проект.

Режим наблюдения игнорирует старые файлы при включении, чтобы не загрузить случайно полгигабайта вчерашних моделей. Для ранее скачанной модели есть **Импортировать последний**, **Конвертировать последний** и **Выбрать файл / ZIP**.

### Какие папки отслеживаются

- `Downloads/mesh-scout-gpu-*.glb` — захват WebGL.
- `Downloads/mesh-scout-*.zip` — пакеты с зависимостями, собранные Mesh Scout.
- `Downloads/MeshScout/**/*` — файлы, скачанные через кнопку **Скачать** расширения.

Если Chrome сохраняет данные в нестандартном месте или скачивает BLOB под исходным именем, в аддоне выберите **Выбрать файл / ZIP** или измените папку наблюдения.

## 🟡 Только конвертация (Blender можно не открывать)

Перетащите `.glb`, `.fbx`, `.obj`, `.stl`, `.ply`, `.dae`, `.usd`, `.gltf` или Mesh Scout `.zip` на файл **`CONVERT-IN-BLENDER.cmd`** в корне архива. Скрипт найдет `blender.exe` и обработает модель в фоне.

По умолчанию результат `.blend + .fbx`. Форматы можно передать так:

```powershell
.\CONVERT-IN-BLENDER.cmd "C:\Users\YOU\Downloads\mesh-scout-gpu-example.glb" "BLEND,GLB,FBX,OBJ,STL"
```

Если Blender установлен не в стандартном месте, можно указать полный путь через переменную среды `MESH_SCOUT_BLENDER` или `BLENDER_EXE`.

Пример запуска напрямую:

```powershell
& "C:\Program Files\Blender Foundation\Blender 4.5\blender.exe" `
  --background --factory-startup --disable-autoexec `
  --python ".\blender\mesh_scout_bridge\converter.py" -- `
  --input "C:\Users\YOU\Downloads\model.glb" `
  --out-dir "C:\Users\YOU\Documents\MeshScoutConverted" `
  --formats BLEND,FBX,GLB
```

Blender предоставляет импортеры, экспортеры и собственный Python. Не требуется ставить Python, pip, FFmpeg, Node.js или поднимать HTTP-сервер для работы расширения и аддона на Windows.

## ZIP с GLTF/OBJ и текстурами

Пакеты формируются старым режимом **ZIP + файлы** в Mesh Scout. Конвертер распаковывает архив в папку конкретного задания, извлекает модель и зависимости. Поддерживает относительные пути, но **запрещает** выход из директории, абсолютные пути, симлинки и чрезмерно большие архивы. Если в исходном пакете отсутствует текстура или BIN, Blender её не восстановит.

Лимиты: архив до 400 MiB, распакованный контент до 400 MiB, до 180 записей, одна запись до 350 MiB. Встроенный GPU Capture v0.3 по-прежнему имеет свои меньшие пределы и ограничения.

## Какие форматы поддерживаются

| Вход Blender | Выход Blender Bridge |
|---|---|
| GLB, GLTF (с зависимостями), FBX, OBJ, STL, PLY, DAE, USD, USDC, USDZ, Mesh Scout ZIP | BLEND, GLB, FBX, OBJ, STL, USD |

**Не гарантируется:** полная конвертация сложных шейдеров между форматов, сохранение всех анимаций, ригов, PBR и текстур. `OBJ` и `STL` по природе не сохраняют часть атрибутов. Если Mesh Scout GPU Capture не извлёк риг или GPU-текстуру, Blender не сможет восстановить их из пустоты.

## Проверка / статус

```sh
node --test tests/*.test.cjs
python -m unittest discover -s tests -p 'test_blender_bridge.py' -v
```

На момент сборки **28/28 JS + 11/11 Python** тестов пройдены. Python тесты используют имитацию `bpy` для проверки запуска и маршрутизации экспорта; **реальный Blender на тестовом компьютере отсутствует, поэтому фактическая работа импортеров/экспортеров и установка аддона в Blender пока не подтверждены**. WebGL GPU Capture v0.3 был alpha и остаётся alpha; в v0.4 код GPU захвата не менялся.

Первый ручной тест на Windows: запустить Blender, включить аддон, **▶ Следить**, затем запустить `start-demo.cmd` и захватить `http://127.0.0.1:8765/gpu-cube.html` с помощью расширения. Проверить импорт куба в Blender и файлы `.blend` и `.fbx` в папке результатов.

## Архитектура

```text
Chrome + Mesh Scout extension (v0.4)
    | file / WebGL draw calls / ZIP
    v
Windows Downloads   (no localhost ports, no external services)
    |
    +--> Blender 4.2+ / Mesh Scout Bridge Extension
    |       | watch and GUI import (main Blender thread)
    |       +--> subprocess: Blender --background -Y --python converter.py
    |                                 |
    |                                 +--> .blend / FBX / GLB / OBJ / STL / USD
    |                                 +--> mesh-scout-report.json
    |
    +--> CONVERT-IN-BLENDER.cmd (drag and drop without GUI)
```

**Безопасность:** код не обходит платные загрузки, DRM, авторизацию или лицензионные ограничения. Используйте только модели с правом на экспорт. Сайтовые 3D-файлы остаются недоверенными: избегайте их загрузки на основном рабочем Blender-проекте. Blender background работает с `--factory-startup --disable-autoexec`; это снижает риск выполнения Python-скриптов из сцен, но не является песочницей против уязвимостей парсеров. Текущая рабочая `.blend` **не автосохраняется**.

### Состав

- `extension/` — Chrome/Edge extension v0.4, все GPU возможности v0.3.
- `mesh_scout_blender_bridge_addon.zip` — установочный Blender Extension 4.2+.
- `blender/mesh_scout_bridge/` — исходники Blender аддона, конвертер и наблюдатель.
- `CONVERT-IN-BLENDER.cmd` — drag-and-drop Windows batch.
- `blender/tools/convert-file.ps1` — поиск Blender и его запуск.
- `tests/test_blender_bridge.py` — независимые unit tests.

Новый модуль аддона MIT; исходные компоненты Mesh Scout v0.3 сохранены без изменения авторства. В репозиторий пользователя ничего не заливалось.
