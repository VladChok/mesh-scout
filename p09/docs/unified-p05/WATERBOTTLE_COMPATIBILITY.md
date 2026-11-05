# WaterBottle · HOLD до выпуска сцены

Проверен исходный GLB `b337e526fd6a162013c2984aeec163f5fbb4f717252724dfc3f3458bd51df94b`. В нём один узел, один примитив, 2 549 вершин, 4 510 треугольников и один материал `BottleMat`. Дополнительных материалов в этом файле нет. Четыре уникальных PNG RGB8 2048×2048 обеспечивают пять ролей. Все используют UV0.

| Роль | Каналы в исходнике | SHA-256 |
|---|---|---|
| BaseColor | RGB, sRGB | `62d0ad9b4e2c75e9bc7d67644a50d697563000ffa586d2e185ea38f5000e0a63` |
| Occlusion / Roughness / Metallic | одна PNG, R / G / B соответственно, Raw | `10cc809d9762e8c671f1ae73618dd5fdd07792d2c6ec9c4691cdb991617c9369` |
| Normal | RGB, Raw | `284883ce27cc22351557616bad247ef88de4ad42c7a74b493205c92dbd23e536` |
| Emissive | RGB, sRGB, исходный emissiveFactor (1, 1, 1) | `e9b03ea395b0182917f876befda2d31639ce46058c832dd64e5ad02cde5bddb9` |

Среди ориентированных граней **80 содержат разные значения tangent.w в трёх вершинах одного треугольника**. Например, у грани 2990 исходные ID (1740, 1743, 1742) и знаки (−1, +1, −1). Спецификация glTF определяет такой касательный базис как неопределённый. Выбор одного знака означал бы изменение авторского материала при освещении. Перечень всех 80 граней, индексов и знаков сохранён в `WaterBottle_Source_Analysis.json`. [Khronos glTF 2.0 §3.7.2.1](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#meshes)

Настоящая попытка Mesh Scout в QA Maya завершилась `HOLD_OCCLUSION_INDIRECT_ONLY_EMISSIVE_PROFILE_MIXED_HANDEDNESS_WITHIN_FACE`. Локальный PRESERVE-профиль также ограничен тремя ролями Avocado. Проверены исходные байты AO и emissive. Перенос этих двух ролей, независимое открытие материала WaterBottle и визуальная проверка сцены имеют статус `NOT_VERIFIED`. Пакет WaterBottle не опубликован. Для следующего теста мульти­материальности нужен другой согласованный ассет.

Модель WaterBottle создана Microsoft, лицензия CC0. [Карточка ассета Khronos](https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/WaterBottle)
