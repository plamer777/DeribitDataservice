# Диагностика Python-рефакторинга

Читай только разделы, относящиеся к текущему finding. Инструкции проекта и настроенные contracts имеют приоритет над
этими эвристиками.

## Import cycles и type-only imports

- Проследи полный import cycle и определи владельца общей концепции. Предпочитай перенос устойчивой abstraction/data
  type к нижнему уровню сокрытию цикла.
- Используй `if TYPE_CHECKING:` только когда imported object нужен исключительно static analysis. Проверь, не требуют
  ли symbol runtime inspection аннотаций, dependency injection, ORM mapping, serialization, plugin discovery или
  `get_type_hints()`.
- Используй local import только когда delayed loading является частью ожидаемого lifecycle. Не скрывай им нарушенное
  направление зависимостей без объяснения.
- Вводи `Protocol`, когда несколько implementations действительно разделяют structural consumer contract, а не только
  ради подавления одного цикла.

## Неиспользуемые параметры и сигнатуры

Перед удалением внешне неиспользуемого параметра проверь:

- test fixture с setup/teardown side effects;
- base class, override, `Protocol`, callback, hook, decorator или framework signature;
- dependency injection или command-handler registration;
- совместимость public API и внешних callers.

Для pytest fixture, нужной только ради side effect, предпочитай `pytest.mark.usefixtures`, если это соответствует стилю
проекта. Сохраняй обязательный contract parameter с точечным документированным подавлением только когда policy это
разрешает. Реально лишний параметр удаляй вместе с callers и тестами.

## Runtime-sensitive annotations

Python annotations могут читаться runtime через ORM, serializers, validators, web frameworks, DI containers или
reflection utilities. Перед модернизацией forward reference, `Optional`, `Annotated` или annotation-only import:

1. Определи всех runtime consumers аннотаций.
2. Сохрани representation, требуемое поддерживаемыми Python/framework versions.
3. Запусти минимальный framework-level initialization/schema test, проверяющий registration.
4. Используй точечное обоснованное подавление, только если runtime-safe форма намеренно конфликтует с lint rule.

Не превращай framework-specific исключение в repository-wide policy.

## Duplicate code

- Подтверди, что похожие блоки выражают одну ответственность и должны изменяться совместно. Похожий syntax сам по себе
  не является устойчивой abstraction.
- Выделяй общую policy, calculation, builder, parser или test fixture только после определения inputs, outputs,
  invariants и variation points.
- Сохраняй duplication, если объединение свяжет независимые domains или потребует boolean flags/branching, скрывающих
  поведение; объясни, почему signal не требует действия.
- Для service-level duplicate-code analysis прочитай каждый файл из diagnostic, не фильтруя результат по строкам diff.

## Async, ресурсы и границы транзакций

При выделении или перестановке кода сохраняй:

- cancellation propagation и awaited operations;
- порядок входа в context managers и cleanup;
- transaction begin, commit, rollback и retry boundaries;
- lock scope и синхронизацию shared state;
- exception type, chaining и cleanup behavior.

Добавь focused failure-path tests, если рефакторинг пересекает такую границу. Структурно более чистая реализация не
является behavior-preserving, если меняет cleanup, cancellation или atomicity.

## Migrations, schemas и внешние контракты

Считай database migrations, ORM mappings, generated schemas, API payloads, CLI output, events и serialized data
наблюдаемым поведением. Не переписывай их механически. Запусти project-specific migration, mapper/configuration, schema
или compatibility check в дополнение к unit tests и `quality-gate changed`.

## Размер и декомпозиция пакетов

Используй configured limits как повод для анализа:

1. Составь карту direct modules, imports, public exports, tests и responsibilities затронутого package.
2. Группируй сначала по связной domain capability, затем по архитектурной роли.
3. Выбери направление зависимостей, совместимое с существующими project contracts.
4. Перемещай по одной связной группе, сохраняй public imports при необходимости и запускай focused tests после каждого
   шага.
5. Не создавай package с одним произвольным фрагментом только ради уменьшения counter.

В тестах сначала выноси reusable fakes, stubs, builders и fixtures в domain-named support modules. Делить крупные test
modules нужно по behavior/domain, а не на numbered parts.

### Findings структуры пакета

- `PKG001` сообщает о превышении настроенного лимита direct modules. До предложения границ прочитай весь package.
- `PKG002` и `PKG003` — advisory hints по role/name families. Подтверди их кодом, зависимостями и ownership; не меняй
  структуру только из-за hint.

Если detector feedback является false/partial/missing или приводит к подтверждённой декомпозиции, создай и проверь
observation:

```shell
quality-gate packages review --package <repository-relative-package>
quality-gate packages review --validate <observation-json>
```

Зафиксируй responsibilities, относящиеся файлы, расхождение detector, предлагаемое улучшение, ожидаемую пользу и риск
false positive. Не создавай duplicate observation при неизменившемся состоянии и не добавляй exclusion только ради
устранения finding.
