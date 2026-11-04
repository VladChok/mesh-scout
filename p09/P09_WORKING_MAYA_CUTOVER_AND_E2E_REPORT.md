# P09.7 — WORKING_MAYA_ACCEPT_WITH_LIMITS

2026-11-05, +07. Existing Draft PR #6, codex/p09-windows-qa-20261103. [FRIDAY owner authorization](https://github.com/VladChok/mesh-scout/pull/6#issuecomment-6640217862), текущий GATE B EXECUTE, [контракт](docs/P09_WORKING_MAYA_ADOPTION_TASK.md), [Gate A](P09_WORKING_MAYA_PREFLIGHT_REPORT.md) и18 операционный план прочитаны. Runtime49230729b91027947137b1f5c85141d7b43d15fb не исправлялся. **PRODUCT RELEASE HOLD; no merge/public release.**

**Mesh Scout теперь установлен и реально проверен в основной персонализированной Maya2026.3 владельца, не в QA-профиле.** Прежняя основная74268 штатно завершена после свежего guard и нового backup. Новый основной процесс **116340**, creation **2026-11-05T03:29:08.1536350+07**, использует тот же userAppDir/scripts/prefs/workspace и прежний набор65 плагинов. Автостартовавший Bridge один владеет127.0.0.1:17556. Владелец перезагрузил только Mesh Scout в обычном Chrome и выполнил **один** настоящий Advanced WebGL Ripper Send своего UV-cube.

Фактический job **931cad50-73ec-4573-add8-80d61daf76b8**: done / CLEAN_PASS / clean_delivered=true / fbx_fidelity=PARTIAL. Root **|CapturedAsset_GEO**,8v/12tri/1component/6UVshells/12hardedges, standardSurface/SG, существующая sRGB PNG с точным captured GPU SHA. Имя осталось стандартным CapturedAsset; оно не подменяется предложенным в инструкции P097B_MainCube.

## Итоговые gates

| Gate | Статус | Доказательство / предел |
|---|---|---|
| Fresh old-primary guard | PASS | Owner-run74268 PID+creation/profile guard; unnamed,modified=false,0mesh/refs/unknown,56nodes,65plugins,queues/jobs/uploads empty; повторная проверка перед backup/quit. |
| Extension source | PASS — owner confirmation | Enabled ID phnlbpccdjaoiekeaideeabkmfjpmlmi, собственная установленная папка в обычном Chrome. Browser protocol/privacy policy не обходилась. |
| Новый private backup | PASS |38 файлов+7ABSENT, повторное SHA-чтение, ACL только владелец/SYSTEM; старый backup оставлен независимо. Байты/пути/токены не публикуются. |
| Rollback rehearsal | PASS — отдельные копии |18 операций exact roundtrip,6helper absences restored; чужая внесённая правка в отдельной копии сохранена с HOLD. Фактический rollback основной установки не понадобился. |
| Normal quit / exit | PASS |executeDeferred cmds.quit(force=False), без save/reset/dirty clear/Bridge stop/reload. OS03:27:19.6639553+07: Maya processes=[],17556listeners=[]. Force-kill Maya0. |
|18cold installed changes | PASS |6 старых Python replacements+6helper creations в двух корнях,6own-extension replacements,22extension files unchanged. Все guards до записи, same-volume stage, atomic replace, fsync-журнал, после-SHA проверены. |
| Защищённые файлы | PASS с разграничением фаз |579opaque scripts/prefs точно равны cold-before/cold-after/final-after-import;27 нетронутых ролей45-role inventory сохранены.16 нормальных Maya shutdown prefs rewrites до этой границы выделены ниже, не скрыты. |
| Тот же профиль и startup | PASS |Те же scripts/prefs/workspace, прежние65plugin names совпали множеством. UserSetup неизменен. QA profile/env/disabled plugins не использовались. Вся функциональность65 плагинов не сертифицируется. |
| Шесть actual loaded modules | PASS |Все6 __file__ в основном userScriptDir, SHA ниже; тот же комплект в app Maya-root. Cold process, не hot reload. |
| Receiver / thread / real ticks | PASS |Bridge auto-start через существующий startup; manual Bridge.start0. Ticks6→150→839→841→2467, auth health200; единственный17556=P116340. |
| Startup dirty checkpoint | PASS после решения владельца |Послеautoload30→65plugins/52→56nodes возникли4default IK/HIK solver иmodified=true. Send остановлен до отдельного owner approval именно этой пустой scene. Флаг не сброшен, save/reset0. |
| Settled baselines | PASS |03:35:22.358214 и03:35:23.107723+07: все56records точны, ticks839→841, jobs/queues empty; SHA d7266ed0fccc0580918f25cfac6525834ce77b345fa5a8b983b139bbb6fa2a75. |
| Real Chrome→main Send | PASS |Один user Send, один настоящий job, generator WebGL Ripper1.3.2. Никакого HTTP-upload/mock/mayapy substitute или повторной отправки. |
| Receipt | PASS |Actual authenticated HTTP, disk receipt.json и native terminal job равны; CLEAN_PASS/delivered=true/rollback NOT_REQUIRED. |
| Native geometry/UV/normals | PASS |8v/12tris/1connected component/6UVshells/12hardedges; boundary/nonmanifold0.36actual GPU GLB corners→native Maya independently checked. |
| Origin/pivot/TRS | PASS |BBox≈[-100,0,-100.0000153,100,200.0000305,100.0000153]cm;minY/centerXZ0,TR0/S1,pivots0,root local/world identity, безкомпенсационной группы. |
| StandardSurface/BaseColor | PASS;Full PBR PARTIAL |CapturedAsset_MAT+assignedSG;file.outColor→baseColor;sRGB;PNG exists/exact captured SHA. |
| Existing scene preservation | PASS на границе импорта |Все56records/UUID/matrix/graph exact в terminal. Через51.6365 сек владелец сам изменилpersp и подтвердил это;55 остальных старых records exact. Не rebaseline и не reset камеры. |
| Clean scene | PASS |7new nodes:transform,mesh,standardSurface,SG,file,place2dTexture,materialInfo.0 лишних cameras/namespace/FBX,7import-owned debris deleted. |
| Actual GUI native capture | PASS |Playblast/Qt Outliner,неOS screenshot. Временная camera2nodes создана/удалена поUUID; все63records до/послеcapture exact; текущий пользовательский view/selection/viewport flags восстановлены. |
| Observer cleanup | PASS |Отключён только diagnostic Qt observer Codex; module removed, Bridge Receiver/timer те же. Послеdetach ticks3314→3318. Будущие сцены не снимаются наблюдателем. |
| Main left usable | PASS |Maya116340/Bridge/куб оставлены открыты; повторногоclose/restart/rollback не было. Только собственный stateless HTTP helper остановлен послетеста. |

## Actual source and installed cohort

Оба основных корня проверены, actual loaded root — MAYA_USER_SCRIPTS, не QA. Реальные пути остаются приватными. ID/key/manifest расширения прежние; одинаковая version-label0.9.0 не заменяет SHA.

| Module | Windows SHA256 |
|---|---|
| mesh_scout_maya.py | 581f1fb1230cade4a8844dca37ae40b7cc50b15902c32998e258872e640fe949 |
| mesh_scout_receiver.py | 0975c9b47c34cc5ff88a6ba80c1535cf1a5493e43116f0fc295d294d804107b1 |
| maya_convert.py | abedf94d80b4513028b5bdb90108460ac336a8305f298e5bde39d61b3f9676cd |
| mesh_scout_clean_topology.py | a6ecc5e45cc62be7e58d9c709c992247d29fc6f3678fb9eb3e41f5e02f049e59 |
| mesh_scout_clean_blender.py | d5f1199540fe55e976705980da39d1eb9103c2d49ff2ea034096548b9b9e6099 |
| mesh_scout_clean_maya.py | a84f87629539e4df55b7c36d2cc7290bf60e600609353e6e849dba5cbd63b2ef |

[Actual18 manifest](P09_WORKING_MAYA_CUTOVER_EVIDENCE/applied-18-manifest.json), [fsync journal](P09_WORKING_MAYA_CUTOVER_EVIDENCE/journal-redacted.json), [backup/rehearsal](P09_WORKING_MAYA_CUTOVER_EVIDENCE/backup-summary.json), [profile/runtime](P09_WORKING_MAYA_CUTOVER_EVIDENCE/runtime-summary.json), [OS](P09_WORKING_MAYA_CUTOVER_EVIDENCE/main-final-os.json). Git blobs в5role-операциях отличаются CRLF/LF only; установлены **точные рассмотренные Windows bytes**, совпавшие с payload R1 PE SHA0dbbffafc4d3d07ef5824bd0a260873af143645e7bf724b6ba3761a3c865d876. Installer/uninstaller executable не запускались.

Запущен прежний Maya.exe/cwd/пользовательский профиль с одним дополнительным -command для delayed diagnostic observer. Он не вызывал Bridge.start, не менял userSetup/registry/environment settings и не отключал плагины. Ранний снимок52nodes/30plugins был до конца autoload; settled56/65 проверен отдельно. Observer теперь удалён, обычный запуск пользователя не зависит от Codex workspace/этого аргумента.

## Actual main job and independent measurements

[Actual receipt](P09_WORKING_MAYA_CUTOVER_EVIDENCE/actual-receipt.json), [independent verification](P09_WORKING_MAYA_CUTOVER_EVIDENCE/verified-primary-import.json), [only owned new native nodes](P09_WORKING_MAYA_CUTOVER_EVIDENCE/native-owned-import-nodes.json). Terminal03:37:44.962553+07; существующие56records не публикуются целиком.

- Captured GLB SHA **0a18eb9a14492de5321f2c2137f6ab9c7de650c7f2984bd12685212666d1208f**, generator **WebGL Ripper 1.3.2**; geometry-only derivative **1656e3563ad8395d3ac7750211a8025e9377bccc8dd4625ce0c203a503aa5196**. Original GLB immutable, это genuine GPUcapture.
- PNG SHA **7d676548230a1511b73f2c54bcd15d8bfadf7c42a42b51e3dda958fbcbad546a** одинаков в embedded GPU readback и существующем Maya fileTextureName. Это GPU-реконструированный BaseColor, не обещание оригинальной авторской PNG всех сайтов. Путь обычного MeshScoutImportsMaya, не QA-cache/HTTPсайт.
- Независимо проверены36corners actual source GLB→final native mesh:position key tolerance0.001cm,UV1e-5/единыйformat V-flip,normal dot>0.9999; topology/hardedges/SG graph проверены отдельно.
- Первичная строгая late-сверка выявила подтверждённую пользовательскую камеру и tiny float difference **нового** mesh:point max4.76837158203125e-7cm,normal max1.19209286886246e-9;normal dot min1. Faces/UV/metrics/hardedges/graph/root exact. Late native float comparison явно1e-6; независимый original-accessor oracle тоже PASS. Старые56records в terminal не получили tolerance-исключений. Сырые snapshots не переписывались, геометрия не исправлялась, повторных Send0.
- Owner сообщил Chrome «готово отлично». Точный popup final text/Chrome screenshot **NOT_RECORDED**; chrome:// policy не обходилась. UI результат owner-reported; настоящий main receipt/GLB/native metrics/PNG доказаны независимо.

## Settings, startup and camera ownership

**Whole-cycle byte identity всехprefs не заявляется.** Сама Maya при штатном выходе пересохранила16 файлов до cold-before:mainWindowStates1,scriptEditorTemp1,shelves2,hotkeys9,pluginPrefs1,workspaces1,userPrefs1. Агент не вызывал savePrefs и не редактировал их. Во время18file writes и отcold-before доfinal-after-import все579opaque scripts/prefs точно равны,0non-MeshScout scripts changed. Generated .pyc/__pycache__ и reparse paths исключены из opaque-сверки. Каталоги сторонних plugin binaries рекурсивно не сканировались и не являлись целями18 операций. Не выполнялся restore поверх штатно сохранённых пользовательских настроек. [Summary](P09_WORKING_MAYA_CUTOVER_EVIDENCE/final-preservation-summary.json).

userSetup SHA4fbc6b84191d778b797e290ba40ad339049d14619b9ab29459b28c1b25369500 сохранён с чужойsys.path customization. Pair/native registry/manifest/binary и прочие27protected roles не менялись. Обновлённый Blender ZIP — только вложенный файл extension; Blender addon/prefs не устанавливались. Профиль не переносился в QA. Совпадение65loaded plugins/путей/наблюдаемойработы не сертифицирует всю функциональность XGen/V-Ray/прочегоtoolchain.

Во время startup появились стандартныеikSCsolver,ikRPsolver,ikSplineSolver,hikSolver и восстановился вид. Name/type set нового56-node graph совпал с прежней пустой scene. **Точный setter dirty-флага UNKNOWN**, не заявляется исправление исторического P09.5E. До Send отдельно запрошено/получено: «эта сцена расходная; разрешаю один тест без сброса/сохранения». modified=true сохранён, filenameне задавался.

Все56old records точно равны baseline при завершенииjob. Owner позже вращал/менялview и подтвердил это; это не списано на MeshScout и не замаскировано заменойbaseline. Сохранён уже текущий owner view. Нужная работа не закрывалась и не сохранялась агентом.

## Visual proof and diagnostic cleanup

[Actual primary viewport](P09_WORKING_MAYA_CUTOVER_EVIDENCE/primary-cube-proof-viewport.png), [native Outliner](P09_WORKING_MAYA_CUTOVER_EVIDENCE/primary-cube-proof-outliner.png), [capture invariants](P09_WORKING_MAYA_CUTOVER_EVIDENCE/native-capture.json). Actual GUI playblast/Qt, **неOS screenshots**. Один оранжевый куб,HUD8verts/12tris,CapturedAsset_GEO безмусора. PNG SHA **c4a23487c7dea86cb4fa954b7661f8f017cf218dabe815568b12830e5aacfdec**. Диагонали wireframe — существующий режимпоказа/треугольники; связность проверена MFnMesh, не картинкой.

[Cleanup proof](P09_WORKING_MAYA_CUTOVER_EVIDENCE/diagnostics-detached-confirmed.json): owner-run guarded detach остановил только Qt observer Codex; Bridge Receiver/thread/MTimerMessage те же, ticksпродолжаютрасти. ВременныйHTTPhelper остановлен по проверенному script/port/PID, не Maya. Текстуры локальны и от него не зависят. Main оставлена открытой с кубом; дальнейших сцен этот diagnostic observer не записывает.

## Usage, limits and recovery

Дальше использовать прежнюю основную Maya и обычный Chrome: свой разрешённый3Dисточник→MeshScout→Maya2026/current3D→WebGL Ripper/Clean→Send. QA-профиль не нужен. Прежний userSetup обеспечивает startup; панель MeshScout показывает Bridge status. При нескольких Maya только один намеренный main должен владеть17556. Не переносить QA pairing, не hot reload и не старыйuninstaller.

В этом цикле выполнен только один primary Advanced cube. Basic/two-parts/другиеUIтесты вmain **NOT_RUN**, отдельного разрешения не было. R1/backend tests не выдаются заmain. Full PBR/rig/animation PARTIAL; installer-dialog/live-quarantine остаются отдельнымиrelease gates. Авторская topology произвольногоGPUcapture не гарантируется.

Новый приватный backup и условный журнал сохранены; прежняя копия тоже оставлена. Productionrollback NOT_REQUIRED. При будущем откате сначала отдельно защитить текущую сцену, штатно выйти и проверить свободный17556; возвращать только известные candidate-SHA файлы к backup bytes/ABSENT. Interveningчужиеправки→HOLD. Pair/userSetup/native/prefs не «чинить» перезаписью. Работающую Maya автоматически не закрывать.

Runtime-код не менялся; принятые R1 DCC/source tests без причины не повторяли. [Previous report CI41903090682 SUCCESS](https://github.com/VladChok/mesh-scout/actions/runs/41903090682); final exact-head CI — в FRIDAYhandoff. [Artifact SHA](P09_WORKING_MAYA_CUTOVER_EVIDENCE/artifact-sha256.json). Backup/config bytes, ключи, приватные пути, полный env/sys.path, имена плагинов и старое содержимое сцены не публикуются.

**WORKING_MAYA_ACCEPT_WITH_LIMITS: настоящий один Chrome→WebGL Ripper→Clean Maya Import в основной настроенной Maya подтверждён. RELEASE HOLD; Draft PR#6, no merge/public release.**
