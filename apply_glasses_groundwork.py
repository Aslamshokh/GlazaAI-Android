"""EYES AI 1.1.0 — заготовка под умные очки. Старые функции не трогаются.

Запускать в папке Android-проекта (там, где лежат папки app и volunteer):
    python apply_glasses_groundwork.py
Повторный запуск ничего не ломает. Перед правкой каждый файл копируется в *.bak_glasses.
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(".")
KT = ROOT / "app/src/main/kotlin/com/aslamshoh/glazaai"
for need in (KT / "store/SettingsStore.kt", KT / "ui/SettingsScreen.kt", ROOT / "app/build.gradle.kts"):
    if not need.exists():
        print(f"Не найден {need}. Запустите скрипт из папки GlazaAI-Android-update.")
        sys.exit(1)

NEW_FILES = {
    "camera/FrameSource.kt": '''package com.aslamshoh.glazaai.camera

import android.graphics.Bitmap

/** Какая камера снимает. */
enum class CameraSourceKind { PHONE, GLASSES }

/**
 * Источник кадров: камера телефона или камера умных очков.
 * Всё распознавание в приложении работает с обычными Bitmap, поэтому очки подключаются
 * без изменений сервера и экранов: источник просто отдаёт такие же кадры.
 */
interface FrameSource {
    val kind: CameraSourceKind

    /** Готов ли источник отдавать кадры прямо сейчас (для очков: подключены и разрешены). */
    fun isAvailable(): Boolean

    /** Непрерывные кадры для живых режимов («Предметы», «Рядом»). null — отписаться. */
    fun setFrameListener(listener: ((Bitmap) -> Unit)?)

    /** Один кадр для сканера (текст, купюра, документ). */
    fun captureFrame(onResult: (Bitmap?) -> Unit)

    fun start()
    fun stop()
}
''',
    "camera/GlassesFrameSource.kt": '''package com.aslamshoh.glazaai.camera

import android.graphics.Bitmap

/**
 * Камера умных очков.
 *
 * СЕЙЧАС — заготовка: очки считаются «не подключены», поэтому приложение всегда работает с камерой
 * телефона, как раньше. Место подключения реальных очков (Meta Wearables Device Access Toolkit):
 *  1) обновить Kotlin до 2.2.x и добавить зависимость набора;
 *  2) в start() открыть сессию и поток камеры, каждый кадр превратить в Bitmap и вызвать listener;
 *  3) в captureFrame() вернуть один кадр потока (или снимок);
 *  4) isAvailable() должен возвращать true, только пока очки подключены и разрешения выданы.
 */
object GlassesFrameSource : FrameSource {
    override val kind: CameraSourceKind = CameraSourceKind.GLASSES

    @Volatile
    private var listener: ((Bitmap) -> Unit)? = null

    override fun isAvailable(): Boolean = false

    override fun setFrameListener(listener: ((Bitmap) -> Unit)?) {
        this.listener = listener
    }

    override fun captureFrame(onResult: (Bitmap?) -> Unit) {
        onResult(null)
    }

    override fun start() = Unit

    override fun stop() = Unit
}
''',
    "camera/FrameSourceSelector.kt": '''package com.aslamshoh.glazaai.camera

import com.aslamshoh.glazaai.store.SettingsStore

/** Выбор камеры: очки, если человек их выбрал и они подключены, иначе всегда телефон. */
object FrameSourceSelector {
    private fun wantsGlasses(): Boolean = SettingsStore.cameraSource == "glasses"

    fun effectiveKind(): CameraSourceKind =
        if (wantsGlasses() && GlassesFrameSource.isAvailable()) CameraSourceKind.GLASSES else CameraSourceKind.PHONE

    /** Что сказать голосом, если выбраны очки, а они не подключены; иначе null. */
    fun fallbackNotice(): String? =
        if (wantsGlasses() && !GlassesFrameSource.isAvailable()) "Очки не подключены, работаю с камерой телефона" else null
}
''',
}


def read(p: Path):
    raw = p.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    return raw.replace("\r\n", "\n"), nl


def write(p: Path, text: str, nl: str):
    shutil.copy(p, str(p) + ".bak_glasses")
    p.write_text(text.replace("\n", nl), encoding="utf-8", newline="")


def insert_after(text, anchor, add, label):
    if anchor not in text:
        print(f"  ! не нашёл место для: {label}")
        return text, False
    return text.replace(anchor, anchor + add, 1), True


def insert_before(text, anchor, add, label):
    if anchor not in text:
        print(f"  ! не нашёл место для: {label}")
        return text, False
    return text.replace(anchor, add + anchor, 1), True


ok = True

# 1. Новые файлы
for rel, body in NEW_FILES.items():
    dst = KT / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        print(f"= уже есть {rel}")
    else:
        dst.write_text(body, encoding="utf-8")
        print(f"+ создан {rel}")

# 2. SettingsStore: настройка «какая камера»
p = KT / "store/SettingsStore.kt"
t, nl = read(p)
if "cameraSource" in t:
    print("= SettingsStore: уже есть cameraSource")
else:
    t, a = insert_after(t, '    private const val KEY_TACTILE = "glazaai.tactileDescriptions"\n',
                        '    private const val KEY_CAMERA_SOURCE = "glazaai.cameraSource"\n', "ключ KEY_CAMERA_SOURCE")
    t, b = insert_before(t, "    private var seenHints: Set<String> = emptySet()\n",
                         '    /** Какая камера снимает: "phone" — телефон (по умолчанию), "glasses" — умные очки. */\n'
                         '    var cameraSource by mutableStateOf("phone")\n'
                         '        private set\n\n', "поле cameraSource")
    t, c = insert_after(t, "        tactileDescriptions = prefs.getBoolean(KEY_TACTILE, true)\n",
                        '        cameraSource = if (prefs.getString(KEY_CAMERA_SOURCE, "phone") == "glasses") "glasses" else "phone"\n',
                        "чтение cameraSource в init")
    t, d = insert_before(t, "    fun updateTutorialHints(value: Boolean) {\n",
                         "    fun updateCameraSource(value: String) {\n"
                         '        cameraSource = if (value == "glasses") "glasses" else "phone"\n'
                         "        prefs.edit().putString(KEY_CAMERA_SOURCE, cameraSource).apply()\n"
                         "    }\n\n", "функция updateCameraSource")
    if a and b and c and d:
        write(p, t, nl)
        print("+ SettingsStore: добавлена настройка камеры")
    else:
        ok = False
        print("! SettingsStore НЕ изменён (файл отличается от ожидаемого)")

# 3. SettingsScreen: переключатель
p = KT / "ui/SettingsScreen.kt"
t, nl = read(p)
if "GlassesFrameSource" in t:
    print("= SettingsScreen: уже есть")
else:
    section = (
        '        SettingsSection(title = "Камера") {\n'
        "            ToggleRow(\n"
        '                label = "Снимать камерой очков",\n'
        '                checked = SettingsStore.cameraSource == "glasses",\n'
        "                description = if (GlassesFrameSource.isAvailable())\n"
        '                    "Очки подключены: кадры берутся с их камеры, голос идёт в очки."\n'
        "                else\n"
        '                    "Очки пока не подключены — приложение работает с камерой телефона. Выключено — всегда камера телефона."\n'
        '            ) { SettingsStore.updateCameraSource(if (it) "glasses" else "phone") }\n'
        "        }\n\n"
    )
    t, a = insert_before(t, '        SettingsSection(title = "Чтение") {\n', section, "раздел «Камера»")
    t, b = insert_before(t, "import com.aslamshoh.glazaai.store.SettingsStore\n",
                         "import com.aslamshoh.glazaai.camera.GlassesFrameSource\n", "import GlassesFrameSource")
    if a and b:
        write(p, t, nl)
        print("+ SettingsScreen: добавлен раздел «Камера»")
    else:
        ok = False
        print("! SettingsScreen НЕ изменён (файл отличается от ожидаемого)")

# 4. Версия приложения
p = ROOT / "app/build.gradle.kts"
t, nl = read(p)
if 'versionName = "1.1.0"' in t:
    print("= версия уже 1.1.0")
elif "versionCode = 1\n" in t and 'versionName = "1.0.0"' in t:
    t = t.replace("versionCode = 1\n", "versionCode = 2\n", 1).replace('versionName = "1.0.0"', 'versionName = "1.1.0"', 1)
    write(p, t, nl)
    print("+ версия приложения: 1.1.0 (versionCode 2)")
else:
    print("  (версию не менял: в build.gradle.kts она другая — поменяйте вручную при желании)")

print("\nГотово." if ok else "\nЧасть правок не применена — пришлите вывод этого окна.")
