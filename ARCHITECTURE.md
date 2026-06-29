# Architecture

X4D Engineering Explorer is intentionally kept separate from the X4D Document Register / DMS Connector application.

## Design Principles

1. Keep UI thin.
2. Put scanning logic in `explorer`.
3. Put preview logic in `preview`.
4. Put converter logic in `converters`.
5. Put exports in `reports`.
6. Keep settings and paths in `core`.
7. Keep future extensions in `plugins`.

## Main Modules

- `app.py` - entry point
- `core/paths.py` - app/temp/cache paths
- `core/settings.py` - JSON settings
- `core/startup.py` - startup initialization
- `core/logger.py` - logging
- `explorer/scan_engine.py` - file scanning
- `preview/preview_manager.py` - preview routing
- `converters/oda_converter.py` - DWG to DXF conversion
- `reports/excel_export.py` - Excel export
- `ui/main_window.py` - main UI
