import logging

from app import main


def _isolate(monkeypatch, root_handlers: list[logging.Handler]) -> logging.Logger:
    app_logger = logging.getLogger("app")
    monkeypatch.setattr(logging.getLogger(), "handlers", root_handlers)
    monkeypatch.setattr(app_logger, "handlers", [])
    monkeypatch.setattr(app_logger, "level", logging.NOTSET)
    return app_logger


def test_app_info_logs_go_to_stderr_when_host_configures_nothing(monkeypatch):
    app_logger = _isolate(monkeypatch, [])
    main.configure_logging()
    main.configure_logging()  # idempotent: create_app runs it on every app
    assert app_logger.level == logging.INFO
    [handler] = app_logger.handlers
    assert isinstance(handler, logging.StreamHandler)


def test_hosts_that_configure_logging_keep_their_handlers(monkeypatch):
    app_logger = _isolate(monkeypatch, [logging.NullHandler()])
    main.configure_logging()
    assert app_logger.level == logging.INFO and app_logger.handlers == []
