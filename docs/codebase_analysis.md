# AztecOSINT Codebase Analysis Report

## Overview
This document provides a comprehensive technical analysis of the AztecOSINT codebase, covering architecture, dependencies, code quality, and test coverage as of December 2025.

## Key Modules
*   **Controllers**
    *   `MainController`: Acts as the central orchestrator ("God Object") managing UI signals, database operations, and tool execution.
    *   `GraphController`: Specialized controller handling network visualization logic.
*   **Services**
    *   `CerebroService`: AI integration for intelligence analysis.
    *   `DigitalTwinService`: Manages target entity snapshots over time.
    *   `PluginManager`: Handles the lifecycle of external OSINT tools.
*   **Core**
    *   `PluginExecutor` (formerly `ToolExecutor`): Bridge to CLI tools, supporting embedded and Kitty terminal execution.
*   **Models**
    *   `OSINTDatabase`: MongoDB abstraction layer.

## Dependency Map
### External Dependencies
*   **Core**: `PySide6` (GUI), `motor` (Async DB), `pydantic` (Validation).
*   **AI/ML**: `google-generativeai`, `torch`, `opencv-python`.
*   **Scraping**: `scrapy`, `playwright`.

### Internal Coupling
*   **High Coupling**: `MainWindow` ↔ `MainController`. The View initializes complex services directly, violating separation of concerns.
*   **Database Centric**: Services like `Cerebro` and `DeltaEngine` bypass controllers to access `OSINTDatabase` directly.

## Complexity & Code Smells
*   **Fat Controller**: `MainController.py` (>500 lines) handles disparate tasks (UI logic, DB backups, plugin installation), making it hard to test and maintain.
*   **God View**: `MainWindow.py` is similarly bloated, containing significant business logic for service initialization.
*   **Technical Debt**: Approximately 500 "TODO" markers were identified. Key areas include:
    *   `PhoneInfoga` & `Twint`: Significant debt with comments indicating broken matchers.
    *   `SpiderFoot`: Integration has many skipped tests marked "todo".
    *   `theHarvester`: Placeholders for API support and IPv6 handling.

## Test Coverage
*   **Overall Coverage**: ~56%
*   **Test Status**: 76/76 Tests Passed.
*   **Breakdown**:
    *   **High Coverage**: `Plugin System` (92-100%), `Services` (80-100% for Cerebro, Analyzer, Reporting).
    *   **Low Coverage**: `MainController` (38%), `MainWindow` (38%), `OSINTDatabase` (48%).

## Implementation Steps (Refactoring Plan)
Based on the analysis, the following actions are recommended to improve codebase health:

1.  **Refactor MainController**
    *   Objective: Reduce complexity and responsibility.
    *   Action: Split `MainController` into smaller, focused controllers (e.g., `PluginController`, `DatabaseController`, `SessionController`).
2.  **Decouple View Layer**
    *   Objective: Adhere to MVC/Clean Architecture.
    *   Action: Remove service initialization from `MainWindow`. Implement a Dependency Injection container or Factory pattern to inject services.
3.  **Boost Core Coverage**
    *   Objective: Ensure stability of critical paths.
    *   Action: Prioritize writing unit and integration tests for `MainController` and `OSINTDatabase`.
4.  **Address Critical Technical Debt**
    *   Objective: Restore tool reliability.
    *   Action: Review and fix the broken matchers in `PhoneInfoga` and `Twint` identified in the TODOs.
