# Data model: 000-sdd-bootstrap

Фича не добавляет таблиц БД. Сущности — файловые артефакты governance.

## FeatureRegistry

- **Где**: `specs/README.md`
- **Поля**: номер (`NNN`), каталог, зависимости, когда начинать, статус
- **Правила**: номер каталога = номер реестра; одна активная фича; 001–004 не стартуют до закрытия 000

## Constitution

- **Рабочая копия**: `.specify/memory/constitution.md` (читают skills)
- **Канон для людей**: `specs/memory/constitution.md`
- **Правила**: синхронны; MAJOR/MINOR/PATCH; конфликт = CRITICAL

## NextStepsMap

- **Где**: `.specify/memory/next-steps.md`
- **Связь**: `init-options.json` → `completion_guidance`
- **Правила**: каждая `/speckit-*` заканчивается секцией «Следующий этап»

## ActiveFeaturePointer

- **Где**: `.specify/feature.json` → `feature_directory`
- **Правила**: checkout-state, в `.specify/.gitignore`; override через `SPECIFY_FEATURE_DIRECTORY`

## AgentEntry

- **Где**: `AGENTS.md` раздел SDD; короткий указатель в `README.md`
- **Правила**: нет ссылок на удалённый гайд установки

## Состояния фичи 000

```text
draft spec → plan → tasks → implement docs → playbook deleted → quickstart OK → closed
```
