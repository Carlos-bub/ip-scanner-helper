"""Command line entry point for the Qt Quick desktop application."""

import argparse

from ip_scanner_helper.infrastructure.logging_config import configure_logging
from ip_scanner_helper.bootstrap import create_desktop_services, create_scan_service, create_preferences_store, create_credential_vault
from ip_scanner_helper.bootstrap import create_history_service
from ip_scanner_helper.bootstrap import create_operations_repository
from ip_scanner_helper.infrastructure.windows_admin_client import WindowsAdministrationClient


def main(argv=None):
    parser = argparse.ArgumentParser(description="IP Scanner Helper · inventário de rede para Windows")
    parser.add_argument("--demo", action="store_true", help="Exibe dados fictícios sem sondar a rede")
    parser.add_argument("--self-check", action="store_true", help="Valida a interface com dados fictícios e encerra")
    parser.add_argument("--screenshot", help="Salva uma captura da interface em PNG")
    parser.add_argument("--log-dir", help="Diretório dos logs")
    parser.add_argument("--windows-helper", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.windows_helper:
        from ip_scanner_helper.infrastructure.windows_admin import worker_main
        try:
            return worker_main()
        except (OSError, ValueError):
            return 2
    configure_logging(args.log_dir)
    from ip_scanner_helper.presentation.qt_app import run
    history = None if args.demo or args.self_check else create_history_service()
    try:
        return run(args, service=create_scan_service(), desktop=create_desktop_services(),
                   preferences_store=None if args.demo or args.self_check else create_preferences_store(),
                   credential_vault=None if args.demo or args.self_check else create_credential_vault(),
                   history_service=history,
                   operations_repository=None if args.demo or args.self_check else create_operations_repository(),
                   windows_administration=None if args.demo or args.self_check else WindowsAdministrationClient())
    finally:
        if history is not None:
            history.close()


if __name__ == "__main__":
    raise SystemExit(main())
