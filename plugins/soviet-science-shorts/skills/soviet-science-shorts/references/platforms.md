# Запуск на macOS, Windows и Linux

Рендереру нужны Python 3.10 или новее, Pillow и FFmpeg с libx264. Команды `ffmpeg` и `ffprobe` должны быть в PATH. Папку скилла и выпуск можно перенести вместе с относительными путями. Виртуальное окружение на новой машине создайте заново.

- **macOS**. Установите Python и FFmpeg через Homebrew либо используйте готовые сборки. Apple Silicon поддерживает отдельный голосовой адаптер MLX.
- **Ubuntu / Debian**. Установите системные пакеты `python3`, `python3-venv` и `ffmpeg`. В других дистрибутивах используйте пакеты своего менеджера.
- **Windows**. Установите Python с лаунчером `py`. Распакуйте сборку FFmpeg и добавьте её каталог `bin` в PATH. Откройте новое окно PowerShell, чтобы оно получило обновлённый PATH.

[Сборки FFmpeg для всех трёх систем](https://ffmpeg.org/download.html) · [Python](https://www.python.org/downloads/) · [Виртуальные окружения Python](https://docs.python.org/3/library/venv.html)

## Пробный запуск

Откройте терминал в папке скилла, рядом со `SKILL.md`. Команды соберут небольшой пример с анимированной схемой, заставками и эффектами. Для пробного просмотра без речи веса голосовой модели не нужны.

**macOS или Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install Pillow
.venv/bin/python scripts/studio.py doctor
.venv/bin/python scripts/studio.py render examples/preview.json --silent --output preview.mp4
```

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install Pillow
.\.venv\Scripts\python.exe scripts\studio.py doctor
.\.venv\Scripts\python.exe scripts\studio.py render examples\preview.json --silent --output preview.mp4
```

В отчёте `doctor` проверьте пути к `ffmpeg` и `ffprobe`, значения `"pillow": true` и `"libx264": true`. В разделе `music_available` у всех трёх тем должно стоять `true`. Для полного выпуска передайте свой `episode.json`, подготовьте озвучку и уберите `--silent`. Этот флаг отключает и голос, и музыку.

## Голосовой режим

Самый переносимый вариант — положить WAV рядом с проектом и прописать их в `voice_file`. Для клонирования голоса на Apple Silicon используйте MLX. На Windows и Linux можно подключить PyTorch на CPU или совместимой видеокарте. Запуск PyTorch зависит от наличия подходящих сборок и ресурсов машины. [Руководство по голосам](voices.md) · [Платформы и сборки PyTorch](https://pytorch.org/get-started/locally/)

Для ручной установки скопируйте всю папку `soviet-science-shorts` с файлом `SKILL.md` в каталог скиллов агента. Можно также запустить рендерер напрямую. Для голосового MCP установите его зависимости в выбранное окружение, затем укажите абсолютный путь к его Python и к голосовому конфигу. PowerShell принимает такие же аргументы. Для путей с пробелами используйте кавычки. FFmpeg загружает медиа из файлов проекта. Если оригинал находится по URL, сначала сохраните локальную копию и укажите относительный путь к ней.
