"""Qt adapter: workers produce plain data, the Qt event loop owns UI state."""

from datetime import datetime
from copy import deepcopy
from dataclasses import replace
from ipaddress import IPv4Address
import json
import logging
import os
from pathlib import Path
from queue import Empty, Queue
import shutil
import subprocess
from threading import Thread, Event
import time
from uuid import uuid4

from PySide6.QtCore import QObject, Property, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication, QDesktopServices
from PySide6.QtWidgets import QFileDialog

from ip_scanner_helper.domain.inventory import (
    device_quick_actions,
    collection_state,
    display_name,
    identity_source,
    inventory_metrics,
    matches_device,
    sorted_devices,
)
from ip_scanner_helper.domain.classification import estimate_os_from_ttl
from ip_scanner_helper.domain.scan_summary import collection_summary
from ip_scanner_helper.domain.recognition import category_origin
from ip_scanner_helper.domain.inventory_export import spreadsheet_rows
from ip_scanner_helper.domain.wol import prepare_wake_target
from ip_scanner_helper.domain.topology import build_topology_graph
from ip_scanner_helper.application.scan_service import ScanService
from ip_scanner_helper.application.ports import DesktopServices, PreferencesStore, CredentialVault
from ip_scanner_helper.domain.credentials import CredentialError
from ip_scanner_helper.domain.l2 import correlate_neighbors, neighbor_summary, STATUS_LABELS
from ip_scanner_helper.domain.preferences import DEFAULT_VISIBLE_COLUMNS, Preferences
from ip_scanner_helper.domain.network_context import NetworkContext
from ip_scanner_helper.domain.port_profiles import BUILTIN_PROFILES, PortProfile
from ip_scanner_helper.domain.scan_policy import PROBE_TIMEOUT_DEFAULTS
from ip_scanner_helper.resources import RESOURCE_ROOT
from ip_scanner_helper.application.scanner import ScanOptions
from ip_scanner_helper.application.timing import DEFAULT_TIMEOUTS, ScanTimeouts, ProbeContext
from ip_scanner_helper.domain.targets import parse_targets
from ip_scanner_helper.presentation.qt_model import COLUMNS, InventoryModel
from ip_scanner_helper.presentation.history_controller import HistoryController, session_status
from ip_scanner_helper.presentation.environment_controller import EnvironmentController
from ip_scanner_helper.presentation.bulk_category_controller import BulkCategoryController
from ip_scanner_helper.presentation.schedule_controller import ScheduleController
from ip_scanner_helper.presentation.operations_controller import OperationsController
from ip_scanner_helper.presentation.recognition_controller import RecognitionController

logger = logging.getLogger(__name__)
CATEGORIES = {"Todas as categorias": "TODOS", "Infraestrutura": "SWITCH", "Estações": "ESTACAO",
              "Servidores": "SERVIDOR", "Impressoras": "PRINTER", "Telefonia IP": "VOIP",
              "CFTV": "CFTV", "Não identificados": "UNKNOWN"}


class ScannerController(QObject):
    stateChanged = Signal()
    notice = Signal(str, str)
    settingsChanged = Signal()
    columnsChanged = Signal()
    credentialsChanged = Signal()

    def __init__(self, service: ScanService, desktop: DesktopServices, *, demo=False, auto_discover=True,
                 preferences: Preferences | None = None, preferences_store: PreferencesStore | None = None,
                 credential_vault: CredentialVault | None = None, history_service=None, operations_repository=None,
                 windows_administration=None, parent=None):
        super().__init__(parent)
        self.demo = demo
        self._preferences = Preferences() if demo else (preferences or Preferences())
        self._preferences_store = None if demo else preferences_store
        self._vault = None if demo else credential_vault
        self.window_preferences = lambda: self._preferences.window
        self._interface_hint = (self._preferences.interface_id, self._preferences.interface_name)
        self._inventory_context = None
        self._inventory_gateway = None
        self._inventory_targets = ()
        self.table = InventoryModel(self)
        self.table.widths.update(dict(self._preferences.column_widths))
        self.table.set_columns(self._preferences.visible_columns)
        self.service = service
        self.desktop = desktop
        self.devices = []
        self._device_positions = {}
        self.errors = []
        self._limited = []
        self._jobs = {}
        self._l2_cancel = Event()
        self._switch_cancel = Event()
        self._completions = Queue()
        self._interfaces = []
        self._gateway = None
        self._session = None
        self._started = None
        self._selected_ip = ""
        self._search, self._category, self._quality = "", "TODOS", "Todos"
        self._sort_key, self._reverse = self._preferences.sort_key, self._preferences.sort_reverse
        self._closed = False
        self._data = {
            "demo": demo, "target": "192.0.2.0/28" if demo else self._preferences.last_target, "scanning": False, "stopping": False,
            "status": "Pronto para iniciar", "progress": 0.0, "completed": 0, "total": 0, "wolBusy": False,
            "elapsed": "00:00", "errorCount": 0, "errorsText": "Nenhum erro nesta execução.",
            "interfaceLabels": [], "interfaceIndex": -1, "interfacesBusy": False,
            "categories": list(CATEGORIES), "detailsOpen": False, "selectedIp": "", "selected": {},
            "visibleCount": 0, "deviceCount": 0, "metrics": inventory_metrics([]), "updatedAt": "",
            "columnOptions": [], "sortKey": self._sort_key, "sortReverse": self._reverse,
            "switchBusy": False, "switchRows": [], "switchStatus": "", "switchTitle": "", "switchIp": "",
            "switchCancellable": False,
            "l2Busy": False, "l2Status": "", "l2Neighbors": [], "l2Vlans": [], "l2Coverage": [],
            "portsText": "", "viewMode": "inventory",
            "scanMetrics": {}, "scanSummary": "",
            "targetTimeout": self._preferences.target_timeout, "workers": self._preferences.workers,
            "probeRateLimit": self._preferences.probe_rate_limit,
            "mode": self._preferences.mode, "preferencesError": "", "environmentName": "", "networkContext": {},
            "theme": self._preferences.theme, "inventoryRevision": 0,
            "portProfile": self._preferences.port_profile.name, "portCount": len(self._preferences.port_profile.ports),
            "credentialId": self._preferences.credential_id, "credentials": [], "credentialIds": [""],
            "credentialLabels": ["Entrada manual"], "credentialIndex": 0, "vaultReady": False,
            "vaultEnabled": self._vault is not None, "vaultError": "", "vaultStatus": "",
            "limitedCount": 0, "limitedTargetsText": "",
            "canExportCsv": False,
        }
        self._operations = OperationsController(self, None if demo else operations_repository, windows_administration)
        self._recognition = RecognitionController(self, None if demo else operations_repository)
        self._history = HistoryController(None if demo else history_service, load_inventory=self._load_history,
                                          can_modify=lambda: not self._closed and not self._data["scanning"] and not self._data["switchBusy"]
                                          and not self._data["l2Busy"] and not self._data["interfacesBusy"] and not bool(getattr(self.service, "running", False))
                                          and not getattr(getattr(self, "_bulk_categories", None), "busy", False),
                                          retention_days=lambda: self._preferences.history_retention_days,
                                          aging_days=lambda: self._preferences.observation_aging_days, parent=self)
        self._history.notice.connect(self.notice.emit)
        self._scheduler = ScheduleController(self)
        self._history.maintenanceRequested.connect(lambda: self._scheduler.pause("Manutenção do banco solicitada. Ative a agenda novamente quando desejar."))
        self._history.maintenanceCompleted.connect(self._maintenance_completed)
        self._environments = EnvironmentController(self)
        self._bulk_categories = BulkCategoryController(self, None if demo else operations_repository)
        self.stateChanged.connect(self._bulk_categories._publish)
        self._recognition.stateChanged.connect(self._bulk_categories._publish)
        self._history.stateChanged.connect(self._bulk_categories._publish)
        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.setInterval(600)
        self.save_timer.timeout.connect(lambda: self.save_preferences(notify=True))
        self._column_options()
        self.timer = QTimer(self)
        self.timer.setInterval(75)
        self.timer.timeout.connect(self.poll)
        self.timer.start()
        self.refreshCredentials()
        if demo:
            self.devices = json.loads((RESOURCE_ROOT / "demo_inventory.json").read_text(encoding="utf-8"))
            self._gateway = "192.0.2.1"
            self._inventory_gateway = self._gateway
            self._inventory_targets = tuple(parse_targets(self._data["target"]))
            self._data.update(status="Demonstração · dados de exemplo", interfaceLabels=["Rede de demonstração"], interfaceIndex=0)
            self._refresh()
        elif auto_discover:
            QTimer.singleShot(0, self.refreshInterfaces)

    @Property("QVariantMap", notify=stateChanged)
    def state(self):
        return dict(self._data)

    @Property(QObject, constant=True)
    def history(self):
        return self._history

    @Property(QObject, constant=True)
    def bulkCategories(self):
        return self._bulk_categories

    @Property(QObject, constant=True)
    def environments(self):
        return self._environments

    @Property(QObject, constant=True)
    def scheduler(self):
        return self._scheduler

    @Property(QObject, constant=True)
    def operations(self):
        return self._operations

    @Property(QObject, constant=True)
    def recognition(self):
        return self._recognition

    def _load_history(self, snapshot):
        if self._data["scanning"] or self._data["switchBusy"] or self._data["l2Busy"]:
            return
        self._scheduler.pause("Histórico aberto. Ative a agenda novamente para retomar as coletas.")
        self._operations.invalidate()
        self._session = None
        self._started = None
        self._jobs.pop("switch", None)
        self._jobs.pop("l2", None)
        self._selected_ip = ""
        self.devices = deepcopy(snapshot["devices"])
        self._inventory_context = deepcopy(snapshot["network_context"])
        self._inventory_targets = tuple(snapshot["targets"])
        self._inventory_gateway = self._inventory_context.get("interface", {}).get("gateway")
        self.errors.clear()
        self._limited = [deepcopy(item) for item in snapshot["incomplete_targets"] if item.get("outcome") != "error"]
        self.errors = [deepcopy(item) for item in snapshot["incomplete_targets"] if item.get("outcome") == "error"]
        coverage = snapshot["coverage"]
        self._data.update(viewMode="history", detailsOpen=False, selectedIp="", selected={},
                          status="Histórico · " + datetime.fromisoformat(snapshot["started_at"]).astimezone().strftime("%d/%m/%Y %H:%M") + " · " + session_status(snapshot["status"]),
                          networkContext=deepcopy(self._inventory_context), scanMetrics={}, scanSummary="",
                          completed=coverage["completed"], total=coverage["total"], errorCount=coverage["errors"],
                          progress=coverage["completed"] / max(1, coverage["total"]),
                          limitedCount=len(self._limited), errorsText="Consulte a cobertura da sessão no histórico.",
                          switchRows=[], switchIp="", switchStatus="", l2Neighbors=[], l2Vlans=[], l2Coverage=[], l2Status="")
        self._refresh()

    def _capture_history(self, *, finished=None):
        incomplete = list(self._limited)
        known = {item["ip"] for item in incomplete}
        for error in self.errors:
            if error.get("ip") and error["ip"] not in known:
                incomplete.append({"ip": error["ip"], "reason": "Falha na consulta do endereço", "outcome": "error"})
                known.add(error["ip"])
        self._history.capture(self.devices, {"completed": self._data["completed"], "total": self._data["total"],
                                            "errors": self._data["errorCount"], "limited_targets": self._data["limitedCount"]},
                              incomplete, finished=finished)

    def _maintenance_completed(self, action):
        if action == "reset":
            self.devices.clear()
            self.errors.clear()
            self._limited.clear()
            self._inventory_context = self._inventory_gateway = self._session = self._started = None
            self._inventory_targets = ()
            self._selected_ip = ""
            self._data.update(status="Histórico zerado · pronto para nova coleta", viewMode="inventory", detailsOpen=False,
                              completed=0, total=0, progress=0, elapsed="00:00", errorCount=0, limitedCount=0,
                              networkContext={}, switchRows=[], l2Neighbors=[], l2Vlans=[], l2Coverage=[], scanMetrics={}, scanSummary="",
                              errorsText="Nenhum erro nesta execução.", limitedTargetsText="", switchIp="", switchStatus="",
                              switchTitle="", l2Status="", updatedAt="", portsText="", scanTrigger="")
            self._refresh()

    def _publish(self):
        if not self._closed:
            self.stateChanged.emit()

    def _refresh(self):
        self._data["inventoryRevision"] += 1
        self._device_positions = {record["ip"]: index for index, record in enumerate(self.devices)}
        inventory = self._recognition.records(self.devices)
        records = [d for d in self._operations.records(inventory) if matches_device(d, self._search, self._category, self._quality)]
        self.table.replace(sorted_devices(records, self._sort_key, self._reverse))
        if not any(d["ip"] == self._selected_ip for d in records):
            self._selected_ip = ""
            self._data["detailsOpen"] = False
        self._data.update(visibleCount=len(records), deviceCount=len(self.devices), metrics=inventory_metrics(inventory),
                          canExportCsv=bool(self._inventory_targets or self.devices))
        self._selection()
        self._bulk_categories.sync()
        self._publish()

    def _selection(self):
        device = next((dict(d) for d in self.table.records if d["ip"] == self._selected_ip), {})
        if device:
            label, note = identity_source(device)
            device.update(identitySource=label, identityNote=note, displayName=display_name(device), collectionState=collection_state(device))
            device["category_origin"] = category_origin(device)
            if not device.get("so_estimado"):
                device["so_estimado"] = estimate_os_from_ttl(device.get("ttl"))
            device["evidenciasTexto"] = "\n".join(map(str, device.get("evidencias", [])))
            device["actions"] = device_quick_actions(device)
        self._data.update(selectedIp=self._selected_ip, selected=device)

    @Slot(str)
    def setTarget(self, value):
        if not self._data["scanning"]:
            self._data["target"] = value
            self._scheduler.configuration_changed()
            self._schedule_save()

    @Slot(str)
    def setEnvironmentName(self, value):
        if self._bulk_categories.busy:
            return
        if not self._data["scanning"] and value != self._data["environmentName"]:
            self._data["environmentName"] = value
            self._scheduler.configuration_changed()
            self._recognition.environment_changed()
            self._operations.environment_changed()

    @Slot()
    def refreshCredentials(self):
        entries = []
        try:
            if self._vault is not None:
                entries = self._vault.list_credentials()
                self._data.update(vaultReady=True, vaultError="")
        except CredentialError as exc:
            self._data.update(vaultReady=False, vaultError=str(exc))
        except Exception:
            self._data.update(vaultReady=False, vaultError="O cofre está indisponível. O arquivo foi preservado.")
        identifiers = ["", *[entry["id"] for entry in entries]]
        labels = ["Entrada manual", *[entry["name"] + (" · " + entry["environment"] if entry["environment"] else "") for entry in entries]]
        selected = self._data["credentialId"]
        if selected not in identifiers:
            identifiers.append(selected)
            labels.append("Credencial indisponível · escolha outra")
        self._data.update(credentials=entries, credentialIds=identifiers, credentialLabels=labels,
                          credentialIndex=identifiers.index(selected))
        self.credentialsChanged.emit()
        self._publish()

    @Slot(str)
    def selectCredential(self, identifier):
        entry = next((entry for entry in self._data["credentials"] if entry["id"] == identifier), None)
        if identifier and entry is None:
            self.notice.emit("Credencial indisponível", "Atualize o cofre e escolha uma credencial existente.")
            return
        self._data["credentialId"] = identifier
        if entry is not None and entry["environment"]:
            self._data["environmentName"] = entry["environment"]
        self._data["credentialIndex"] = self._data["credentialIds"].index(identifier)
        self._scheduler.configuration_changed()
        self._schedule_save()
        self._publish()

    def _community(self, manual):
        identifier = self._data["credentialId"]
        if not identifier:
            return manual.strip()
        if self._vault is None:
            raise CredentialError("A credencial selecionada está indisponível. Escolha uma credencial ou a entrada manual.")
        try:
            credential = self._vault.resolve(identifier)
        except CredentialError:
            raise
        except Exception:
            raise CredentialError("A credencial selecionada está indisponível. Atualize o cofre ou escolha a entrada manual.") from None
        if credential.environment:
            selected_environment = self._data["environmentName"].strip()
            if not selected_environment or NetworkContext.named_environment_id(credential.environment) != NetworkContext.named_environment_id(selected_environment):
                raise CredentialError("A credencial pertence a outro ambiente. Informe o ambiente correto ou selecione a credencial novamente.")
        return credential.community

    @Slot(str, str, str, str, result=str)
    def saveCredential(self, identifier, name, community, environment):
        if self._vault is None:
            return ""
        try:
            saved = self._vault.save_credential(identifier, name, community, environment)
        except CredentialError as exc:
            self._data["vaultError"] = str(exc)
            self._publish()
            return ""
        except Exception:
            self._data["vaultError"] = "Não foi possível salvar a credencial. O cofre anterior foi preservado."
            self._publish()
            return ""
        self.refreshCredentials()
        self._data["vaultStatus"] = "Credencial salva no cofre."
        if identifier and identifier == self._data["credentialId"]:
            self._scheduler.pause("Credencial alterada. Ative a agenda novamente para confirmar seu uso.")
        self._publish()
        return saved

    @Slot(str, result=bool)
    def deleteCredential(self, identifier):
        if self._vault is None:
            return False
        try:
            self._vault.delete_credential(identifier)
        except CredentialError as exc:
            self._data["vaultError"] = str(exc)
            self._publish()
            return False
        except Exception:
            self._data["vaultError"] = "Não foi possível remover a credencial. O cofre anterior foi preservado."
            self._publish()
            return False
        self.refreshCredentials()
        self._data["vaultStatus"] = "Credencial removida."
        if identifier == self._data["credentialId"]:
            self._scheduler.pause("Credencial removida. Escolha outra e ative a agenda novamente.")
        self._publish()
        return True

    def _schedule_save(self):
        if self._preferences_store is not None and not self._closed:
            self.save_timer.start()

    def preferences_snapshot(self):
        return replace(self._preferences, window=self.window_preferences(),
                       visible_columns=tuple(column[0] for column in self.table.columns),
                       column_widths=tuple(self.table.widths.items()), sort_key=self._sort_key,
                       sort_reverse=self._reverse, last_target=self._data["target"],
                       interface_id=self._interface_hint[0], interface_name=self._interface_hint[1],
                       mode=self._data["mode"], workers=self._data["workers"], target_timeout=self._data["targetTimeout"],
                       credential_id=self._data["credentialId"])

    def save_preferences(self, *, notify=False, preferences=None):
        if self._preferences_store is None:
            return True
        try:
            self._preferences_store.save(self.preferences_snapshot() if preferences is None else preferences)
        except (OSError, ValueError) as exc:
            logger.warning("Não foi possível salvar as preferências: %s", exc)
            message = "Não foi possível salvar as preferências. " + str(exc)
            previous = self._data["preferencesError"]
            self._data["preferencesError"] = message
            self._publish()
            if notify and message != previous:
                self.notice.emit("Preferências não salvas", message)
            return False
        self._data["preferencesError"] = ""
        self._publish()
        return True

    @Slot(result="QVariantMap")
    def preferencesDraft(self):
        prefs = self.preferences_snapshot()
        draft = prefs.to_dict()
        draft["profile_catalog"] = [{"id": p.id, "name": p.name, "ports_text": p.ports_text(), "builtin": p in BUILTIN_PROFILES}
                                    for p in (*BUILTIN_PROFILES, *prefs.custom_port_profiles)]
        draft["timeout_catalog"] = [{"key": key, "value": dict(prefs.probe_timeouts)[key], "default": value}
                                    for key, value in PROBE_TIMEOUT_DEFAULTS]
        return draft

    @Slot("QVariantMap", result=bool)
    def applyPreferences(self, values):
        try:
            merged = self.preferences_snapshot().to_dict()
            merged.update({key: values[key] for key in ("mode", "workers", "target_timeout", "port_profile_id", "probe_timeouts", "probe_rate_limit", "theme", "schedule_interval_minutes", "history_retention_days", "observation_aging_days") if key in values})
            if "custom_port_profiles" in values:
                profiles = values["custom_port_profiles"]
                if not isinstance(profiles, list):
                    raise ValueError("Perfis personalizados inválidos.")
                merged["custom_port_profiles"] = [PortProfile.from_text(p.get("id"), p.get("name"), p.get("ports_text")).to_dict()
                                                   for p in profiles if isinstance(p, dict)]
                if len(profiles) != len(merged["custom_port_profiles"]):
                    raise ValueError("Perfil personalizado inválido.")
            # JavaScript numbers arrive through QVariantMap as doubles.
            for key in ("workers", "probe_rate_limit", "schedule_interval_minutes", "history_retention_days", "observation_aging_days"):
                if isinstance(merged[key], float) and merged[key].is_integer():
                    merged[key] = int(merged[key])
            preferences = Preferences.from_dict(merged)
        except (ValueError, TypeError) as exc:
            self._data["preferencesError"] = str(exc)
            self._publish()
            return False
        if not self.save_preferences(preferences=preferences):
            return False
        self._preferences = preferences
        self._data.update(mode=preferences.mode, workers=preferences.workers, targetTimeout=preferences.target_timeout,
                          portProfile=preferences.port_profile.name, portCount=len(preferences.port_profile.ports),
                          probeRateLimit=preferences.probe_rate_limit, theme=preferences.theme)
        self._scheduler.configuration_changed()
        self._scheduler.stateChanged.emit()
        self.settingsChanged.emit()
        if self._history.state["view"] == "addresses":
            self._history.showAddresses()
        self._publish()
        return True

    @Slot(result="QVariantMap")
    def topologySnapshot(self):
        # Built only for the visible topology page, never for each table update.
        return build_topology_graph(self._recognition.records(self.devices), self._inventory_gateway)

    @Slot(str)
    def selectDeviceByIp(self, ip):
        if any(row["ip"] == ip for row in self.table.records):
            self._selected_ip = ip
            self._selection()
            self.openDetails()

    @Slot(result="QVariantMap")
    def storageInfo(self):
        log_path = next((str(handler.baseFilename) for handler in logging.getLogger().handlers
                         if getattr(handler, "baseFilename", None)), "")
        return {"settings": str(getattr(self._preferences_store, "path", "")),
                "database": self._history.state["dbPath"], "logs": log_path}

    @Slot(str)
    def openStorageFolder(self, kind):
        value = self.storageInfo().get(kind)
        if value:
            folder = Path(value).parent
            if not folder.is_dir() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))):
                self.notice.emit("Arquivos locais", "A pasta ainda não está disponível.")

    @Slot(str, int, float)
    def setScanDefaults(self, mode, workers, timeout):
        if not self._data["scanning"]:
            try:
                preferences = replace(self._preferences, mode=mode, workers=workers, target_timeout=timeout)
            except ValueError:
                return
            self._data.update(mode=preferences.mode, workers=preferences.workers, targetTimeout=preferences.target_timeout)
            self._scheduler.configuration_changed()
            self._schedule_save()

    @Slot(str)
    def search(self, value):
        self._search = value
        self._refresh()

    @Slot(str)
    def category(self, value):
        self._category = CATEGORIES.get(value, "TODOS")
        self._refresh()

    @Slot(str)
    def quality(self, value):
        self._quality = value
        self._refresh()

    @Slot(int)
    def selectRow(self, row):
        if 0 <= row < len(self.table.records):
            self._selected_ip = self.table.records[row]["ip"]
            self._selection()
            self._publish()

    @Slot(int, result=int)
    def moveSelection(self, direction):
        rows = self.table.records
        if rows:
            current = next((i for i, d in enumerate(rows) if d["ip"] == self._selected_ip), -1)
            index = max(0, min(len(rows) - 1, current + direction))
            self.selectRow(index)
            return index
        return -1

    @Slot()
    def openDetails(self):
        if self._selected_ip:
            self._data["detailsOpen"] = True
            self._publish()

    @Slot()
    def closeDetails(self):
        self._data["detailsOpen"] = False
        self._publish()

    @Slot(int)
    def sortColumn(self, column):
        if 0 <= column < len(self.table.columns):
            key = self.table.columns[column][0]
            self._reverse = not self._reverse if key == self._sort_key else False
            self._sort_key = key
            self._data.update(sortKey=key, sortReverse=self._reverse)
            self._refresh()
            self._schedule_save()

    def _column_options(self):
        keys = {column[0] for column in self.table.columns}
        self._data["columnOptions"] = [{"key": key, "label": title, "checked": key in keys,
                                        "mandatory": key in ("ip", "nome")} for key, title, _ in COLUMNS]

    @Slot(str, bool)
    def setColumn(self, key, visible):
        keys = {column[0] for column in self.table.columns}
        keys.add(key) if visible else keys.discard(key)
        self.table.set_columns(keys)
        self._column_options()
        self._publish()
        self.columnsChanged.emit()
        self._schedule_save()

    @Slot()
    def resetColumns(self):
        self.table.set_columns(DEFAULT_VISIBLE_COLUMNS)
        self._column_options()
        self.columnsChanged.emit()
        self._publish()
        self._schedule_save()

    @Slot(int, float)
    def resizeColumn(self, column, width):
        if 0 <= column < len(self.table.columns) and 60 <= width <= 1200:
            self.table.set_width(column, float(width))
            self._schedule_save()

    @Slot(int, result=float)
    def columnWidth(self, column):
        return self.table.columns[column][2] if 0 <= column < len(self.table.columns) else 140.0

    @Slot(int, result=str)
    def columnTitle(self, column):
        if not 0 <= column < len(self.table.columns):
            return ""
        key, title, _ = self.table.columns[column]
        return title + (("  ↓" if self._reverse else "  ↑") if key == self._sort_key else "")

    @Slot(str, int)
    @Slot(str, int, float)
    def startScan(self, community, workers, target_timeout=DEFAULT_TIMEOUTS.target_s):
        if self.demo or self._closed or self._data["scanning"] or self._history.state["blocking"]:
            return
        self._scheduler.pause("Varredura manual solicitada. Ative a agenda novamente quando desejar.")
        try:
            targets, options = self._prepare_scan(community, workers, target_timeout)
            self._launch_scan(targets, options)
        except (ValueError, RuntimeError, CredentialError) as exc:
            self.notice.emit("Não foi possível iniciar", str(exc))

    def _prepare_scan(self, community, workers, target_timeout, *, targets_override=None):
        if self._bulk_categories.busy:
            raise ValueError("Aguarde a gravação das identificações antes de iniciar outra coleta.")
        if self._environments.is_archived(self._data["environmentName"].strip()):
            raise ValueError("Ambiente arquivado. Restaure-o em Configurações → Ambientes antes de coletar.")
        targets = parse_targets(self._data["target"]) if targets_override is None else list(targets_override)
        index = self._data["interfaceIndex"]
        interface = self._interfaces[index] if 0 <= index < len(self._interfaces) else None
        label = self._data["environmentName"].strip()
        context = NetworkContext.for_scan(self._data["target"] if targets_override is None else "", interface, environment_label=label,
                                          environment_confirmed=bool(label))
        options = ScanOptions(community=self._community(community), workers=workers, mode=self._data.get("mode", "Completo"),
                              timeouts=ScanTimeouts(target_s=target_timeout, **dict(self._preferences.probe_timeouts)),
                              network_context=context, port_profile=self._preferences.port_profile,
                              probe_rate_limit=self._preferences.probe_rate_limit)
        return targets, options

    def _launch_scan(self, targets, options, *, trigger="manual"):
        if self._bulk_categories.busy:
            raise RuntimeError("Aguarde a gravação das categorias antes de iniciar outra coleta.")
        self._recognition.discard()
        self._session = self.service.start(targets, options)
        self._operations.invalidate()
        if trigger != "favorites":
            self._operations._favorite_scan.clear()
        context = options.network_context
        self._inventory_context = context.snapshot(self._session, targets)
        self._inventory_targets = tuple(targets)
        self._inventory_gateway = context.gateway
        self._history.scan_started(self._session, self._inventory_context, options, targets)
        self.devices.clear()
        self.errors.clear()
        self._limited.clear()
        self._jobs.pop("switch", None)
        self._switch_cancel.set()
        self._l2_cancel.set()
        self._jobs.pop("l2", None)
        self._started = time.monotonic()
        self._selected_ip = ""
        self._data.update(scanning=True, stopping=False, viewMode="inventory", detailsOpen=False, switchBusy=False, switchCancellable=False, switchRows=[],
                          l2Busy=False, l2Status="", l2Neighbors=[], l2Vlans=[], l2Coverage=[], progress=0.0,
                          scanMetrics={}, scanSummary="", targetTimeout=options.timeouts.target_s, workers=options.workers,
                          networkContext=deepcopy(self._inventory_context), limitedCount=0, limitedTargetsText="",
                          completed=0, total=len(targets), elapsed="00:00", errorCount=0,
                          errorsText="Nenhum erro nesta execução.", scanTrigger=trigger,
                          status="Varredura agendada · consultando endereços…" if trigger == "scheduled" else "Consultando endereços da rede…")
        self._refresh()
        self._schedule_save()
        return self._session

    @Slot(str)
    def setMode(self, mode):
        if not self._data["scanning"] and mode in ("Rápido", "Completo"):
            self._data["mode"] = mode
            self._scheduler.configuration_changed()
            self._schedule_save()

    @Slot()
    def stopScan(self):
        self._scheduler.pause("Interrupção solicitada. Ative a agenda novamente quando desejar.")
        if self._data["scanning"]:
            self.service.cancel()
            self._data.update(stopping=True, status="Encerrando consultas em andamento…")
            self._publish()

    def _async(self, key, operation, callback):
        token = uuid4().hex
        self._jobs[key] = token
        def run():
            try:
                result, error = operation(), None
            except Exception as exc:
                logger.error("Falha na tarefa %s (%s)", key, type(exc).__name__)
                result, error = None, "A tarefa não pôde ser concluída. Consulte o log."
            self._completions.put((key, token, callback, result, error))
        Thread(target=run, daemon=True, name=f"qt-{key}").start()

    @Slot()
    def refreshInterfaces(self):
        if self.demo or self._data["scanning"] or self._data["interfacesBusy"]:
            return
        self._data["interfacesBusy"] = True
        self._publish()
        self._async("interfaces", self.desktop.discover_interfaces, self._received_interfaces)

    def _received_interfaces(self, result, error):
        if self._data["scanning"]:
            self._data["interfacesBusy"] = False
            return
        self._interfaces = result or []
        adapter_id, name = self._interface_hint
        index = next((i for i, item in enumerate(self._interfaces)
                      if (item.adapter_id == adapter_id if adapter_id else bool(name) and item.name == name)), -1)
        self._gateway = self._interfaces[index].gateway if index >= 0 else None
        self._data.update(interfacesBusy=False, interfaceLabels=[item.label for item in self._interfaces], interfaceIndex=index)
        if self._interfaces and not self._data["target"] and not (adapter_id or name):
            self.selectInterface(0)
        self._scheduler.configuration_changed()
        self._publish()

    @Slot(int)
    def selectInterface(self, index):
        if 0 <= index < len(self._interfaces) and not self._data["scanning"]:
            selected = self._interfaces[index]
            self._gateway = selected.gateway
            self._interface_hint = (selected.adapter_id, selected.name)
            self._data.update(target=selected.network, interfaceIndex=index)
            self._scheduler.configuration_changed()
            self._publish()
            self._schedule_save()

    @Slot()
    def poll(self):
        changed = dirty = False
        for _ in range(200):
            try:
                event = self.service.events.get_nowait()
            except Empty:
                break
            if event.session_id != self._session:
                continue
            changed = True
            payload = event.payload
            if event.kind == "device":
                device = dict(payload["device"])
                position = self._device_positions.get(device["ip"])
                if position is None:
                    self._device_positions[device["ip"]] = len(self.devices)
                    self.devices.append(device)
                else:
                    self.devices[position] = device
                dirty = True
            elif event.kind == "progress":
                self._data.update(completed=payload["completed"], total=payload["total"], errorCount=payload["errors"],
                                  progress=payload["completed"] / max(1, payload["total"]))
            elif event.kind == "error":
                self.errors.append(payload)
                self._data["errorsText"] = "\n\n".join(f"{error.get('ip', 'Varredura')}: {error['message']}" for error in self.errors)
            elif event.kind == "incomplete":
                self._limited.append(payload)
                self._data.update(limitedCount=len(self._limited), limitedTargetsText="\n\n".join(
                    f"{item['ip']}: {item['reason']}" for item in self._limited))
            elif event.kind == "finished":
                for device in self.devices:
                    if device.get("coleta_completa") is False and not device.get("motivo_coleta_incompleta"):
                        device["status"] = "Identificação interrompida" if payload["cancelled"] else "Identificação incompleta"
                        dirty = True
                status = ("Interrompida" if payload["cancelled"] else "Concluída com erros" if payload["errors"]
                          else "Concluída com coletas incompletas" if payload.get("limited_targets") else "Concluída")
                self._data.update(scanning=False, stopping=False, completed=payload["completed"],
                                  total=payload["total"], errorCount=payload["errors"],
                                  progress=payload["completed"] / max(1, payload["total"]),
                                  status=status, scanMetrics=payload.get("metrics", {}),
                                  scanSummary=collection_summary(self.devices, payload),
                                  updatedAt=datetime.now().astimezone().strftime("%H:%M"))
                if self._started is not None:
                    elapsed = int(time.monotonic() - self._started)
                    self._data["elapsed"] = f"{elapsed // 60:02d}:{elapsed % 60:02d}"
                self._capture_history(finished=payload)
                self._scheduler.finished(event.session_id, cancelled=payload["cancelled"])
        for _ in range(20):
            try:
                key, token, callback, result, error = self._completions.get_nowait()
            except Empty:
                break
            if self._jobs.get(key) == token:
                callback(result, error)
                changed = True
        if self._started and self._data["scanning"]:
            elapsed = int(time.monotonic() - self._started)
            label = f"{elapsed // 60:02d}:{elapsed % 60:02d}"
            if label != self._data["elapsed"]:
                self._data["elapsed"] = label
                changed = True
        if dirty:
            self._capture_history()
            self._refresh()
        elif changed:
            self._publish()

    @Slot(str)
    def copy(self, key):
        value = self._data["selected"].get(key)
        if value:
            QGuiApplication.clipboard().setText(str(value))

    @Slot(str)
    def action(self, name):
        device = self._data["selected"]
        if not device or self.demo or self._closed:
            return
        try:
            ip = str(IPv4Address(device["ip"]))
            if name in ("http", "https"):
                ports = str(device.get("portas", ""))
                if name == "https":
                    port = ":8443" if "8443" in ports and "443" not in ports.replace("8443", "") else ""
                else:
                    port = ":8080" if "8080" in ports and "80" not in ports.replace("8080", "") else ""
                QDesktopServices.openUrl(QUrl(f"{name}://{ip}{port}"))
            elif name == "rdp":
                subprocess.Popen(["mstsc.exe", f"/v:{ip}"])
            elif name == "ping":
                subprocess.Popen(["cmd.exe", "/c", "ping", "-t", ip], creationflags=subprocess.CREATE_NEW_CONSOLE)
            elif name == "ssh":
                subprocess.Popen(["cmd.exe", "/k", "ssh", ip], creationflags=subprocess.CREATE_NEW_CONSOLE)
            elif name == "tracert":
                subprocess.Popen(["cmd.exe", "/k", "tracert", "-d", ip], creationflags=subprocess.CREATE_NEW_CONSOLE)
            elif name in ("telnet", "ftp"):
                program = shutil.which(name + ".exe")
                if not program:
                    self.notice.emit("Ferramenta indisponível", f"O cliente {name.upper()} não está instalado ou não está no PATH do Windows.")
                    return
                subprocess.Popen([program, ip], creationflags=subprocess.CREATE_NEW_CONSOLE)
            elif name == "smb":
                subprocess.Popen(["explorer.exe", f"\\\\{ip}"])
            elif name == "wol":
                self._wake_device(str(device.get("mac") or ""), ip)
            elif name == "radmin":
                self._open_radmin(ip)
        except (ValueError, OSError) as exc:
            self.notice.emit("Não foi possível executar a ação", str(exc))

    def _open_radmin(self, ip):
        radmin_path = shutil.which("radmin.exe")
        if not radmin_path:
            candidates = [
                os.path.expandvars(r"%ProgramFiles(x86)%\Radmin Viewer 3\radmin.exe"),
                os.path.expandvars(r"%ProgramFiles%\Radmin Viewer 3\radmin.exe"),
                os.path.expandvars(r"%ProgramFiles(x86)%\Radmin\radmin.exe"),
                os.path.expandvars(r"%ProgramFiles%\Radmin\radmin.exe"),
                r"C:\Program Files (x86)\Radmin Viewer 3\radmin.exe",
                r"C:\Program Files\Radmin Viewer 3\radmin.exe",
            ]
            for candidate in candidates:
                if Path(candidate).is_file():
                    radmin_path = candidate
                    break
        if not radmin_path:
            self.notice.emit("Radmin Viewer não encontrado",
                             f"O executável do Radmin Viewer (radmin.exe) não foi encontrado no sistema.\n\n"
                             f"Instale o Radmin Viewer 3 para conectar diretamente a {ip}:4899.")
            return
        subprocess.Popen([radmin_path, f"/connect:{ip}:4899"])

    def _wake_device(self, mac, ip):
        if self._data["wolBusy"]:
            return
        sender = self.desktop.wake_on_lan
        if sender is None:
            raise ValueError("Serviço Wake-on-LAN não disponível.")
        index = self._data["interfaceIndex"]
        interface = self._interfaces[index] if 0 <= index < len(self._interfaces) else None
        target = prepare_wake_target(mac, ip, interface)
        self._data["wolBusy"] = True
        self._publish()

        def finished(result, error):
            self._data["wolBusy"] = False
            if self._closed:
                return
            self._publish()
            if error or result:
                self.notice.emit("Não foi possível executar a ação", error or result)
            else:
                self.notice.emit("Wake-on-LAN enviado",
                                 f"Pacote para {target.mac} ({ip}) enviado de {target.source} "
                                 f"via {interface.name}, broadcast {target.broadcast}. "
                                 "O envio não confirma que o equipamento ligou.")

        def send():
            if self._closed:
                return "Aplicativo encerrado antes do envio."
            try:
                sender(target.mac, ip, interface)
            except (ValueError, OSError) as exc:
                return str(exc)
            return None

        def checked(interfaces, error):
            if self._closed:
                self._data["wolBusy"] = False
                return
            index = self._data["interfaceIndex"]
            selected = self._interfaces[index] if 0 <= index < len(self._interfaces) else None
            if error or interface not in (interfaces or ()) or selected != interface:
                finished(None, "A interface mudou ou está indisponível. Atualize as interfaces e tente novamente.")
                return
            self._async("wol", send, finished)

        self._async("wol", self.desktop.discover_interfaces, checked)

    def export_to(self, path, kind):
        records = self._recognition.records(self.devices)
        if kind == "csv":
            self.desktop.export_csv(path, spreadsheet_rows(records, self._inventory_targets))
        elif kind == "json":
            self.desktop.export_json(path, records)
        elif kind == "html":
            Path(path).write_text(self.desktop.render_map(records, self._inventory_gateway), encoding="utf-8")
        elif kind in ("drawio", "xml", "dot"):
            self.desktop.export_diagram(path, records, self._inventory_gateway, kind)
        else:
            raise ValueError("Formato de exportação inválido.")

    @Slot(str)
    def export(self, kind):
        if self._data["scanning"] or (not self.devices and (kind != "csv" or not self._inventory_targets)):
            return
        formats = {"csv": ("inventario_rede.csv", "CSV (*.csv)"), "json": ("inventario_rede.json", "JSON (*.json)"),
                   "drawio": ("topologia_rede.drawio", "Draw.io / Diagrams.net (*.drawio *.xml)"),
                   "dot": ("topologia_rede.dot", "Graphviz (*.dot)")}
        if kind not in formats:
            return
        filename, file_filter = formats[kind]
        path, _ = QFileDialog.getSaveFileName(None, "Exportar inventário", filename, file_filter)
        if path:
            try:
                self.export_to(path, kind)
                self.notice.emit("Arquivo salvo", str(path))
            except (OSError, ValueError) as exc:
                logger.exception("Falha na exportação")
                self.notice.emit("Erro na exportação", str(exc))

    @Slot(str)
    def mapSwitch(self, community):
        if self.demo or self._data["scanning"] or not self._selected_ip or self._data["switchBusy"] or self._data["l2Busy"] or self._history.state["blocking"]:
            return
        try:
            captured_community = self._community(community) or "public"
        except CredentialError as exc:
            self.notice.emit("Credencial indisponível", str(exc))
            return
        ip = self._selected_ip
        self._switch_cancel = Event()
        context = ProbeContext.standalone(30, self._switch_cancel)
        self._data.update(switchBusy=True, switchCancellable=True, switchRows=[], switchIp=ip, switchTitle=self._data["selected"].get("nome", ip), switchStatus="Consultando interfaces e tabelas MAC… Limite de 30 segundos.")
        records = [dict(d) for d in self.devices]
        self._publish()
        self._async("switch", lambda: self.desktop.switch_mapper.mapear_switch(ip, captured_community, records, context=context),
                    lambda ports, error: self._received_switch(ports, error, source="Tabela MAC via SNMP"))

    @Slot()
    def cancelSwitch(self):
        if self._data["switchCancellable"]:
            self._switch_cancel.set()
            self._data["switchStatus"] = "Interrompendo consulta SNMP…"
            self._publish()

    @Slot(str)
    def collectL2(self, community):
        if (self.demo or self._data["scanning"] or self._data["switchBusy"] or self._data["l2Busy"]
                or not self._selected_ip or self.desktop.l2_collector is None or self._history.state["blocking"]):
            return
        try:
            captured_community = self._community(community) or "public"
        except CredentialError as exc:
            self.notice.emit("Credencial indisponível", str(exc))
            return
        ip = self._selected_ip
        captured_context = deepcopy(self._inventory_context or {"comparison_scope": "session:" + (self._session or "current")})
        self._l2_cancel = Event()
        context = ProbeContext.standalone(30, self._l2_cancel)
        self._data.update(l2Busy=True, l2Status="Consultando LLDP, CDP e VLANs… Limite de 30 segundos.",
                          l2Neighbors=[], l2Vlans=[], l2Coverage=[], switchIp=ip,
                          switchTitle=self._data["selected"].get("nome", ip))
        self._publish()
        self._async("l2", lambda: self.desktop.l2_collector.collect(ip, captured_community, context=context),
                    lambda result, error: self._received_l2(ip, captured_context, result, error))

    @Slot()
    def cancelL2(self):
        if self._data["l2Busy"]:
            self._l2_cancel.set()
            self._data["l2Status"] = "Interrompendo consulta; preservando os dados recebidos…"
            self._publish()

    def _received_l2(self, ip, network_context, result, error):
        self._data["l2Busy"] = False
        if error or not isinstance(result, dict):
            self._data["l2Status"] = "Não foi possível coletar. Verifique credencial, permissões e suporte das MIBs."
            self._publish()
            return
        host = next((device for device in self.devices if device.get("ip") == ip), None)
        if host is None:
            return
        previous = host.get("l2_observation")
        preserve_previous = bool(previous and result["partial"] and not result["neighbors"] and not result["vlan_ports"]
                                 and not result["local_chassis"].get("raw_hex"))
        host["l2_last_attempt"] = {key: deepcopy(result[key]) for key in ("observed_at", "partial", "cancelled", "coverage")}
        sample = {**result, "network_context": deepcopy(network_context)}
        if not preserve_previous:
            host["l2_observation"] = sample
        current_records = [dict(device, l2_observation=sample) if device.get("ip") == ip else device for device in self.devices]
        neighbors = [item for item in correlate_neighbors(current_records) if item["observer_ip"] == ip]
        rows = [{"summary": neighbor_summary(item), "protocol": item["protocol"],
                 "localPort": item["local_port"].get("name", "—"), "remotePort": item["remote_port"].get("value") or "—",
                 "remoteName": item.get("remote_name") or item["remote_chassis"].get("value") or "Não informado",
                 "address": item["target_ip"] or ", ".join(item["management_addresses"]) or "Sem IP informado",
                 "status": STATUS_LABELS[item["status"]]} for item in neighbors]
        vlans = [{"port": item["name"], "bridgePort": str(item["bridge_port"]),
                  "ifIndex": str(item["if_index"]) if item["if_index"] else "Não mapeado",
                  "pvid": str(item["pvid"]) if item["pvid"] else "—",
                  "tagged": (", ".join(map(str, item["tagged"])) or "Nenhuma registrada") + (" (parcial)" if not item["membership_complete"] else ""),
                  "untagged": (", ".join(map(str, item["untagged"])) or "Nenhuma registrada") + (" (parcial)" if not item["membership_complete"] else "")} for item in result["vlan_ports"]]
        coverage = [{"table": key, "text": f"{item['entries']} entradas · {item['requests']} requisições · "
                    + (item["reason"] or ("Objeto indisponível" if item["unsupported"] else "Percurso concluído; tabela pode estar vazia"))
                    + (" · fallback GETNEXT/redução de lote" if item["fallback"] else "")} for key, item in result["coverage"].items()]
        coverage.extend({"table": "Consistência de VLAN", "text": issue} for issue in result.get("vlan_issues", []))
        status = "Consulta interrompida" if result["cancelled"] else "Consulta parcial" if result["partial"] else "Consulta concluída"
        status += f" · {len(rows)} relatos de vizinhos · {len(vlans)} portas com evidências de VLAN. "
        status += "Ausência de entradas não comprova ausência de vizinhos. Modo acesso/trunk e expiração não determinados."
        if preserve_previous:
            status += " A observação anterior foi preservada no inventário com seu horário original."
        self._data.update(l2Neighbors=rows, l2Vlans=vlans, l2Coverage=coverage, l2Status=status)
        self._history.inventory_updated(self.devices)
        self._selection()
        self._publish()

    @Slot(str)
    def importMacTable(self, text):
        if self.demo or not self._data["switchIp"] or self._data["switchBusy"] or self._data["l2Busy"]:
            return
        try:
            ports = self.desktop.switch_mapper.mapear_por_texto(text, self.devices)
            self._received_switch(ports, None, source="Tabela MAC importada de texto")
        except ValueError as exc:
            self.notice.emit("Tabela inválida", str(exc))

    @Slot(str, str, int)
    def collectTelnet(self, user, password, port):
        ip = self._data["switchIp"]
        if self.demo or not ip or self._data["scanning"] or self._data["switchBusy"] or self._data["l2Busy"] or self._history.state["blocking"]:
            return
        if not 1 <= port <= 65535:
            self.notice.emit("Porta inválida", "Informe uma porta de 1 a 65535.")
            return
        records = [dict(d) for d in self.devices]
        self._data.update(switchBusy=True, switchStatus="Coletando tabela via Telnet…")
        self._publish()
        self._async("switch", lambda: self.desktop.switch_mapper.mapear_por_telnet(ip, user, password, port, records),
                    lambda ports, error: self._received_switch(ports, error, source="Tabela MAC via Telnet"))

    def _received_switch(self, ports, error, *, source="Mapeamento de portas"):
        was_cancelled = self._data["switchCancellable"] and self._switch_cancel.is_set()
        self._data["switchBusy"] = False
        self._data["switchCancellable"] = False
        if error:
            self._data["switchStatus"] = "Falha na consulta. Verifique o log e as credenciais."
            return
        rows = []
        observed_at = datetime.now().astimezone().isoformat()
        ip = self._data["switchIp"]
        for device in self.devices:
            device["switch_observations"] = [item for item in device.get("switch_observations", []) if item.get("switch_ip") != ip]
        hosts_by_mac = {d.get("mac", "").upper().replace("-", ":"): d for d in self.devices}
        for port in ports or []:
            for mac in port.get("macs", []):
                host = hosts_by_mac.get(mac.upper().replace("-", ":"))
                if host:
                    host.setdefault("switch_observations", []).append({"switch_ip": ip, "port": port["nome"],
                        "direct_link_confirmed": False, "source": source, "observed_at": observed_at})
            for host in port.get("hosts") or [{}]:
                rows.append({"port": port["nome"], "status": port["status"], "mac": host.get("mac", "—"),
                             "host": host.get("nome", "Nenhum MAC aprendido"), "ip": host.get("ip", "—")})
        partial = any(port.get("coleta_parcial") for port in ports or [])
        status = ("Coleta parcial; consulte o log." if partial else "Coleta concluída.") if ports else "Nenhuma tabela obtida. Verifique comunidade, permissões e suporte da MIB."
        if was_cancelled:
            status = "Coleta interrompida; resultados recebidos preservados."
        self._data.update(switchRows=rows, switchStatus=status + " MAC aprendido não comprova conexão física direta.")
        self._history.inventory_updated(self.devices)
        self._selection()
        self._publish()

    @Slot()
    def close(self):
        if self._closed:
            return
        self._scheduler.close()
        self._operations.close()
        self._recognition.close()
        self.save_timer.stop()
        self.save_preferences()
        self._closed = True
        self._l2_cancel.set()
        self._switch_cancel.set()
        self.timer.stop()
        self.service.cancel()
        self._capture_history()
        if not self._history.close():
            logger.error("O histórico não terminou a gravação no prazo de encerramento.")
