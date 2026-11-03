"""Manual identity editing without changing collected or historical observations."""

from copy import deepcopy

from PySide6.QtCore import QObject, Property, QTimer, Signal, Slot

from ip_scanner_helper.application.ports import OperationsRepository
from ip_scanner_helper.domain.operations import environment_key
from ip_scanner_helper.domain.recognition import CATEGORIES, apply_labels, device_label, normalized_mac


class RecognitionController(QObject):
    stateChanged = Signal()

    def __init__(self, scanner, repository: OperationsRepository | None):
        super().__init__(scanner)
        self.scanner, self.repository = scanner, repository
        self._labels, self._environment, self._editing = [], "", None
        self._association = None
        self._data = dict(busy=False, editorOpen=False, ip="", name="", categoryIndex=0, note="",
                          needsEnvironment=False, environmentName="",
                          categoryOptions=["Automática", *CATEGORIES[1:]])
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(250)
        self._timer.timeout.connect(self._load)

    @Property("QVariantMap", notify=stateChanged)
    def state(self):
        return dict(self._data)

    def _publish(self):
        if not self.scanner._closed:
            self.stateChanged.emit()

    def environment_changed(self):
        self._timer.stop()
        self.scanner._jobs.pop("recognition", None)
        self._environment = self.scanner._data["environmentName"].strip()
        self._labels, self._editing = [], None
        self._data.update(busy=False, editorOpen=False, note="")
        if self._environment and self.repository is not None:
            self._data["busy"] = True
            self._timer.start()
        self._publish()

    def _load(self):
        environment = self._environment
        self.scanner._async("recognition", lambda: self.repository.list_device_labels(environment), self._received)

    def _received(self, rows, error):
        self._data["busy"] = False
        if error:
            self._data["note"] = "Não foi possível acessar o cadastro. Os dados existentes foram preservados."
        else:
            self._labels = rows
            self._data.update(editorOpen=False, note="")
            self._editing = None
            self.scanner.operations._refresh_environments()
        self.scanner._refresh()
        self._publish()

    def records(self, devices):
        if (self.scanner._data["viewMode"] == "history" or not self._environment
                or not self._scope_matches(self._environment)):
            return devices
        return apply_labels(devices, self._labels)

    def _scope_matches(self, environment):
        if not environment:
            return False
        c = self.scanner
        if (c._inventory_context or {}).get("environment_id") == environment_key(environment):
            return True
        return bool(self._association and self._association["environment"] == environment
                    and self._association["session"] == c._session
                    and self._association["context"] == c._inventory_context)

    def _current(self):
        c = self.scanner
        if c.demo or c._data["scanning"] or self._data["busy"] or c.history.state["blocking"] or c._data["viewMode"] == "history":
            raise ValueError("Aguarde o fim da coleta e selecione um equipamento do inventário atual.")
        device = next((item for item in c.devices if item["ip"] == c._selected_ip), None)
        if not device:
            raise ValueError("Selecione um equipamento observado nesta coleta.")
        return device

    @Slot()
    def openEditor(self):
        try:
            device = self._current()
            if self.repository is None:
                raise ValueError("Armazenamento de identificações indisponível.")
            needs_environment = not self._scope_matches(self._environment)
            saved = next((row for row in self._labels if row["ip"] == device["ip"]), {}) if not needs_environment else {}
            self._editing = dict(device=deepcopy(device), context=deepcopy(self.scanner._inventory_context),
                                 session=self.scanner._session, environment=self._environment,
                                 needsEnvironment=needs_environment)
            self._data.update(editorOpen=True, ip=device["ip"], name=saved.get("name", ""),
                              categoryIndex=CATEGORIES.index(saved.get("category", "")),
                              needsEnvironment=needs_environment,
                              environmentName=(self.scanner._inventory_context or {}).get("environment_label") or self._environment,
                              note=("Confirme o ambiente dos resultados atuais para guardar o apelido, sem nova varredura. "
                                    if needs_environment else "Nome e categoria serão definidos por você neste ambiente. ")
                              + "O resultado automático e o histórico serão preservados. "
                              + ("O MAC atual será usado para conferir o equipamento nas próximas coletas."
                                 if device.get("origem_mac") == "ARP atual" and normalized_mac(device.get("mac"))
                                 else "Sem MAC atual, a associação será por IP; revise o cadastro se esse IP mudar de equipamento."))
            self._publish()
        except ValueError as exc:
            self.scanner.notice.emit("Identificação do equipamento", str(exc))

    @Slot(str, int)
    @Slot(str, int, str)
    def save(self, name, category_index, environment=None):
        try:
            device = self._current()
            if (not self._editing or device != self._editing["device"]
                    or self.scanner._inventory_context != self._editing["context"]
                    or self.scanner._session != self._editing["session"]
                    or self._environment != self._editing["environment"]):
                raise ValueError("A seleção ou a coleta mudou. Abra a identificação novamente.")
            editing = self._editing
            if editing["needsEnvironment"]:
                if environment is None:
                    raise ValueError("Informe o ambiente desta coleta no editor para guardar o apelido.")
                environment_key(environment)
                environment = environment.strip()
            else:
                environment = self._environment
            if not 0 <= category_index < len(CATEGORIES):
                raise ValueError("Escolha uma categoria válida.")
            mac = normalized_mac(device.get("mac")) if device.get("origem_mac") == "ARP atual" else ""
            label = device_label(device["ip"], name, CATEGORIES[category_index], mac)
            self._data["busy"] = True
            def received(rows, error):
                c = self.scanner
                still_current = (self._editing is editing and c._inventory_context == editing["context"]
                                 and c._session == editing["session"] and c._selected_ip == device["ip"])
                if not error and editing["needsEnvironment"]:
                    if not still_current:
                        self._data["busy"] = False
                        self._publish()
                        return
                    self._association = dict(environment=environment, context=deepcopy(editing["context"]),
                                             session=editing["session"])
                    c.setEnvironmentName(environment)
                    self._timer.stop()
                self._received(rows, error)
            self.scanner._async("recognition", lambda: self.repository.save_device_label(
                environment, label["ip"], label["name"], label["category"], label["mac"]), received)
            self._publish()
        except ValueError as exc:
            self.scanner.notice.emit("Identificação do equipamento", str(exc))

    @Slot()
    def discard(self):
        self._editing = None
        self._data["editorOpen"] = False
        self._publish()

    def close(self):
        self._timer.stop()
