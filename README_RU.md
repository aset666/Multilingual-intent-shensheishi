# Shensheishi Intent Voice Bot

Упрощённый Telegram-бот для демонстрации обученной модели классификации намерений.

## Что делает бот

1. Получает голосовое сообщение Telegram.
2. Преобразует его в WAV и распознаёт речь через локальный Faster Whisper.
3. Передаёт текст вашей XLM-RoBERTa.
4. Показывает `intent` и уверенность модели.
5. Для погоды обращается к Open-Meteo, а события календаря хранит в SQLite.
6. Показывает задержку ASR, классификатора, сервиса и TTS.
7. Озвучивает ответ через Edge TTS.

Бот выполняет две реальные функции: получает текущую погоду и управляет локальным календарём. Остальные intents пока демонстрируют распознавание класса. Модель обучена на русском и английском, поэтому эти языки являются основными.

## Реальные функции

Погода работает через бесплатный Open-Meteo без API-ключа:

```text
Какая погода в Алматы?
What is the weather in Astana?
```

Если город не указан, используется `DEFAULT_CITY` из `.env`.

Календарь хранится локально в `data/calendar.db`:

```text
Добавь встречу завтра в 15:00
Какие события у меня завтра?
Удали событие 3
```

Это локальный демонстрационный календарь. Он не синхронизируется с Google Calendar.

## 1. Добавление модели

Откройте сохранённую в Google Drive папку `xlmr_model`. Скопируйте **всё её содержимое** в:

```text
models/xlmr_model/
```

Должно получиться:

```text
models/xlmr_model/config.json
models/xlmr_model/model.safetensors
models/xlmr_model/tokenizer.json
models/xlmr_model/tokenizer_config.json
models/xlmr_model/sentencepiece.bpe.model
```

Файл весов может называться `pytorch_model.bin`. Это тоже нормально. Не создавайте двойную папку `models/xlmr_model/xlmr_model`.

`config.json` должен содержать `id2label` с названиями 58 классов. Если вместо названий бот показывает `LABEL_0`, `LABEL_1`, значит при сохранении модели соответствие классов не попало в конфигурацию.

## 2. Установка на Windows

Рекомендуется Python 3.11 или 3.12. Запустите:

```text
install.bat
```

Первая установка и первая загрузка Whisper могут занять время. Модель Whisper `small` загружается автоматически при первом запуске и затем хранится в кэше компьютера.

Если проект был установлен до добавления ограничения PyAV и появляется ошибка
`open() got an unexpected keyword argument 'metadata_errors'`, выполните в папке проекта:

```bat
.venv\Scripts\python.exe -m pip install --force-reinstall "av<19"
```

## 3. Настройка

После установки откройте `.env` и укажите:

```dotenv
TELEGRAM_BOT_TOKEN=ваш_токен
ALLOWED_USER_IDS=ваш_telegram_id
DEFAULT_CITY=Almaty
SHOW_LATENCY=true
```

Чтобы узнать ID, временно оставьте `ALLOWED_USER_IDS` пустым, запустите бота и отправьте `/id`. Затем добавьте ID в `.env` и перезапустите.

Никому не отправляйте файл `.env` и токен бота.

## 4. Запуск

```text
start.bat
```

Отправьте боту `/start`, затем голосовое сообщение, например:

- «поставь будильник на семь утра»;
- «какая сегодня погода»;
- «включи музыку»;
- `wake me up at nine on Friday`;
- `what is the weather today`.

Для быстрой проверки классификатора можно отправить обычное текстовое сообщение.

## Важные замечания

- XLM-RoBERTa занимает около 700 МБ, поэтому она не включена в этот архив.
- На CPU первая обработка может быть медленной.
- Для TTS нужен интернет. Если Edge TTS недоступен, текстовый результат всё равно можно проверить в обработчике, но голосовой ответ завершится ошибкой.
- Для реальной погоды также нужен интернет. Если Open-Meteo недоступен, бот вернёт обычный демонстрационный ответ.
- Бот отвечает только пока запущен `start.bat` и компьютер не спит.

## Эксперимент с шумным аудио

Подготовьте WAV-файлы и CSV:

```csv
file,true_intent
experiments/audio/alarm.wav,alarm_set
experiments/audio/weather.wav,weather_query
```

Запустите:

```bat
.venv\Scripts\python.exe tools\benchmark_noisy_audio.py --manifest experiments\manifest.csv
```

Скрипт создаст лёгкий и сильный искусственный шум, измерит intent accuracy и полную задержку. Результат сохранится в `experiments/noise/noise_benchmark.json`.

## INT8-сжатие модели

Запустите:

```bat
.venv\Scripts\python.exe tools\compress_model_int8.py
```

Сжатая CPU-модель появится в `models/xlmr_int8`. После проверки укажите:

```dotenv
XLMR_MODEL_DIR=models/xlmr_int8
```

Скрипт сравнивает размер, скорость и несколько предсказаний. Перед отчётом о финальном Macro F1 необходимо отдельно прогнать весь test set.
