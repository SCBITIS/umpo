# FastenAI v2 — Архитектура приложения

## Контекст и решение

Пишем новое приложение с нуля на **PyQt6**, используя `fastenai/` как референс.  
ML-модуль (`src/`) не трогаем — берём как есть через адаптер.  
Модель: `yolov8x_obb_100ep_v3_tuned_20ep_v1.pt` (в корне проекта).

---

## Структура папок

```
FastenAI2/
├── yolov8x_obb_100ep_v3_tuned_20ep_v1.pt   # модель (не трогаем)
├── src/                                      # ML-модуль (не трогаем)
│   ├── detector.py
│   ├── measure.py
│   ├── utils.py
│   └── viewer.py
├── fastenai/                                 # старое приложение (референс)
└── app/                                      # НОВОЕ приложение
    ├── main.py                               # точка входа
    ├── config.py                             # AppConfig (dataclass)
    ├── core/
    │   ├── domain/
    │   │   ├── models.py                     # Detection, Category, SessionState, CommitRecord
    │   │   └── rules.py                      # ICategoryRule, BoltSizeRule, RoundSizeRule, AllOfClassRule
    │   ├── interfaces/
    │   │   └── detector.py                   # IDetector (ABC)
    │   └── services/
    │       ├── detect_service.py             # DetectService
    │       ├── measure_service.py            # MeasureService (OBB + round via src/)
    │       ├── calibration_service.py        # CalibrationService (find_reference_square из src/)
    │       ├── categorize_service.py         # CategorizeService
    │       ├── commit_service.py             # CommitService
    │       └── overlay_service.py            # OverlayService (рисует OBB)
    ├── infra/
    │   ├── detectors/
    │   │   └── ultralytics_obb.py            # UltralyticsOBBDetector (адаптер YOLO)
    │   └── sources/
    │       └── camera_source.py             # CameraSource (cv2.VideoCapture)
    ├── ui/
    │   ├── main_window.py                   # MainWindow (QMainWindow)
    │   ├── dialogs/
    │   │   ├── camera_select.py             # CameraSelectDialog
    │   │   ├── calibration.py               # CalibrationDialog
    │   │   └── add_template.py              # AddTemplateDialog
    │   ├── panels/
    │   │   ├── camera_panel.py              # CameraPanel (видеопоток)
    │   │   ├── template_panel.py            # TemplatePanel (управление шаблонами)
    │   │   └── results_panel.py             # ResultsPanel (счётчики + таблица)
    │   ├── widgets/
    │   │   ├── video_label.py               # VideoLabel (рендер кадра с OBB)
    │   │   └── counts_table.py              # CountsTable (QTableWidget)
    │   └── styles/
    │       └── theme.py                     # apply_theme() — светлый бежевый стиль
    └── services_container.py                # ServiceContainer (dataclass DI)
```

---

## Доменные модели (`core/domain/models.py`)

```python
Detection          # id, class_name, points (4×2), confidence, measurements: dict
Category           # id, name, class_name, color_bgr, rule_id, rule_params
SessionState       # mm_per_px, categories, counters, commit_history
CategoryCounters   # live_count, committed_total
CommitRecord       # timestamp, snapshot_path, deltas: {cat_id -> int}, note
FrameResult        # detections, matches, live_counts, uncategorized_count
```

---

## Правила категоризации (`core/domain/rules.py`)

| rule_id | Класс | Параметры | Описание |
|---|---|---|---|
| `all_of_class` | Bolt/Nut/Washer | — | Считать все объекты класса (Режим 1) |
| `bolt_size` | Bolt | `nominal_length_mm`, `nominal_width_mm`, `tol_length_mm`, `tol_width_mm` | По OBB длина+ширина ± допуск |
| `round_size` | Nut/Washer | `nominal_outer_mm`, `nominal_inner_mm`, `tol_outer_mm`, `tol_inner_mm` | По диаметрам из Hough ± допуск |

**Незакатегоризированные объекты** (не подошли ни под одно правило) → подсвечиваются **красным**.

---

## Два режима работы

### Режим 1 — Подсчёт по типу (дефолт)
- 3 дефолтные категории: Болт / Гайка / Шайба с правилом `all_of_class`
- Включены по умолчанию при старте, пользователь может снять галочку
- Результат фиксации: `{Болт: 10, Гайка: 12, Шайба: 16}`

### Режим 2 — Подсчёт по типоразмеру (шаблон)
- Пользователь добавляет шаблон через `AddTemplateDialog`
- Для болта: номинал длина + ширина + допуски
- Для гайки/шайбы: номинал внешний + внутренний диаметр + допуски
- Объекты не подошедшие под шаблон → красный
- Оба режима могут работать **одновременно** (разные категории в одной сессии)

---

## Поток данных (один кадр)

```
CameraSource.get_frame()
    → FrameProcessorWorker (QThread)
        → DetectService.run(frame)          # YOLO OBB → List[Detection]
        → MeasureService.enrich(detections) # добавляет length_mm/width_mm/outer_mm/inner_mm
        → CategorizeService.categorize()    # matches, live_counts, uncategorized_count
        → FrameResult
    → MainWindow (QueuedConnection signal)
        → VideoLabel.set_frame()            # рисует OBB: цвет категории или красный
        → ResultsPanel.update_counts()      # обновляет счётчики
```

---

## Калибровка

### Поток калибровки
```
Запуск приложения
    → CameraSelectDialog (выбор USB-камеры из списка + превью)
    → CameraSource.start()
    → CalibrationDialog (модальный)
        │  Показывает живой кадр
        │  Ищет белый квадрат 50×50мм через src/measure.find_reference_square()
        │  Статус: "Ищу квадрат..." / "Найден! мм/пкс=0.142" / "Квадрат не найден"
        │  Кнопка "Подтвердить" активна только когда квадрат найден
        └→ SessionState.mm_per_px = result["mm_per_px"]
    → Основное окно (MainWindow)
```

### Повторная калибровка
- Кнопка "Откалибровать заново" в меню-баре → снова открывает `CalibrationDialog`
- Камера не отключается, диалог просто поверх

---

## UI Layout

```
MainWindow (QMainWindow)
├── MenuBar
│   ├── Файл → [Экспорт CSV, Очистить сессию, Выход]
│   └── Камера → [Настройки камеры, Откалибровать заново]
├── QTabWidget
│   ├── Вкладка "Камера"    → CameraPanel
│   ├── Вкладка "Шаблоны"   → TemplatePanel
│   └── Вкладка "Результаты"→ ResultsPanel
└── StatusBar → [статус камеры, мм/пкс, FPS]
```

### CameraPanel
```
[Подключить] [Настройки] [Откалибровать]   [FPS: 30.0]
┌─────────────────────────────────────────────────────┐
│                   VideoLabel                        │
│   (кадр с нарисованными OBB, подписями, счётчик)   │
└─────────────────────────────────────────────────────┘
[Зафиксировать все]  [Отменить]   Фиксаций: 0
```

### TemplatePanel (левая + правая колонки)
```
Левая: Активные категории
  [✓] Болт (все)    ████
  [✓] Гайка (все)   ████
  [✓] Шайба (все)   ████
  [+ Добавить шаблон]  [Удалить выбранное]

Правая: Импорт из Polinom:MDM (заглушка, под будущее)
  [Поиск]
  [Дерево шаблонов]
  [Загрузить из Polinom]  [Импортировать выбранное]
```

### ResultsPanel
```
┌──────────────┐ ┌──────────────┐ ┌──────────────┐
│  42 Обнаружено│ │ 126 Зафикс. │ │ 18 Кадров   │
└──────────────┘ └──────────────┘ └──────────────┘
┌──────────────────────────────────────────────────┐
│ Класс │ Категория │ На кадре │ Зафиксировано │ ░ │
│ Болт  │ Все       │    10    │      48       │   │
│ Гайка │ М16 D=16  │     6    │      18       │   │
└──────────────────────────────────────────────────┘
[Экспорт CSV]  [Очистить сессию]   Последний: никогда
```

---

## AddTemplateDialog — поля по классу

**Болт:**
- Имя (текст)
- Цвет
- Номинальная длина (мм) + Допуск длины
- Номинальная ширина (мм) + Допуск ширины

**Гайка / Шайба:**
- Имя (текст)
- Цвет
- Номинальный внешний диаметр (мм) + Допуск
- Номинальный внутренний диаметр (мм) + Допуск

---

## CalibrationService (`core/services/calibration_service.py`)

Тонкая обёртка над `src/measure.find_reference_square()`:

```python
class CalibrationService:
    def __init__(self, reference_size_mm: float = 50.0): ...
    def try_calibrate(self, frame_bgr: np.ndarray) -> CalibrationResult:
        # CalibrationResult: ok, mm_per_px, box (4 точки для отрисовки), reason
```

---

## MeasureService (`core/services/measure_service.py`)

- Для **Bolt**: длина и ширина через OBB (ребра четырёхугольника) — как в `fastenai`
- Для **Nut/Washer**: внешний и внутренний диаметр через `src/measure.measure_washer_from_detection()` / `measure_round_object_from_detection()`
- Если `mm_per_px` не установлен (до калибровки) → измерения в пикселях, `_mm` поля не заполняются

---

## CommitService — логика фиксации

- **"Зафиксировать все"**: берёт `live_counts` текущего `FrameResult`, прибавляет к `committed_total` каждой категории, сохраняет `CommitRecord` (timestamp + snapshot_path + deltas)
- **"Отменить"**: откатывает последний `CommitRecord`
- Snapshot кадра сохраняется во временный файл рядом с CommitRecord (для истории)

---

## Тема и стиль

- Фон: белый / бежевый (`#FAFAF8` / `#F5F0EB`)
- Акцент: синий (`#4A90D9`)
- Шрифт: системный, 13px
- Все кнопки: закруглённые `border-radius: 6px`
- Минимализм — никаких градиентов, без иконок кроме необходимого

---

## Зависимости (requirements)

```
PyQt6>=6.4
ultralytics>=8.0
opencv-python>=4.8
numpy>=1.24
```

---

## Что НЕ трогаем

- `src/detector.py` — используем через адаптер `infra/detectors/ultralytics_obb.py`
- `src/measure.py` — используем напрямую в `CalibrationService` и `MeasureService`
- `src/utils.py`, `src/viewer.py` — используем утилиты при необходимости
- `fastenai/` — только как референс, не запускаем
