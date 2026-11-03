"""Visible multi-selection and reviewed category changes for one inventory scope."""

from copy import deepcopy

from PySide6.QtCore import QObject, Property, Signal, Slot

from ip_scanner_helper.domain.operations import environment_key
from ip_scanner_helper.domain.recognition import CATEGORIES, category_batch


class BulkCategoryController(QObject):
    stateChanged = Signal()

    def __init__(self, scanner, repository):
        super().__init__(scanner)
        self.scanner, self.repository = scanner, repository
        self._selected = set()
        self._scope = None
        self._review = None
        self._data = dict(active=False, busy=False, editorOpen=False, rows=[], note="", environmentName="",
                          needsEnvironment=False, categoryOptions=["Automática", *CATEGORIES[1:]], status="")

    @property
    def busy(self):
        return self._data["busy"]

    def _available(self):
        c = self.scanner
        return bool(not c.demo and not c._closed and self.repository is not None and not c._data["scanning"]
                    and not bool(getattr(c.service, "running", False)) and c._data["viewMode"] != "history"
                    and not c.history.state["blocking"] and not c.recognition.state["busy"] and not self.busy)

    def _visible(self):
        observed = {row["ip"] for row in self.scanner.devices}
        return {row["ip"] for row in self.scanner.table.records if row["ip"] in observed}

    @Property("QVariantMap", notify=stateChanged)
    def state(self):
        return dict(self._data, selectedIps=sorted(self._selected), eligibleIps=sorted(self._visible()), count=len(self._selected),
                    available=self._available(), allVisible=bool(self._visible()) and self._visible() <= self._selected)

    def _publish(self):
        if not self.scanner._closed:
            self.stateChanged.emit()

    def sync(self):
        c = self.scanner
        scope = (c._session, c._inventory_context, c.state["environmentName"], c.state["viewMode"])
        if scope != self._scope or c.state["scanning"]:
            self._scope = deepcopy(scope)
            self._selected.clear()
            self._review = None
            self._data.update(active=False, editorOpen=False, status="")
        else:
            selected = self._selected & self._visible()
            if selected != self._selected:
                self._selected = selected
                self._review = None
                self._data["editorOpen"] = False
        self._publish()

    @Slot(bool)
    def setActive(self, active):
        if self.busy or (active and not self._available()):
            return
        self._data["active"] = active
        if active:
            self.scanner.closeDetails()
        if not active:
            self.clear()
        self._publish()

    @Slot()
    def clear(self):
        if not self.busy:
            self._selected.clear()
            self.cancel()

    @Slot(str)
    def toggle(self, ip):
        if not self._data["active"] or not self._available() or ip not in self._visible():
            return
        self._selected.symmetric_difference_update({ip})
        self.cancel()

    @Slot()
    def selectVisible(self):
        if self._data["active"] and self._available():
            self._selected = set() if self._visible() <= self._selected else self._visible()
            self.cancel()

    @Slot()
    def openEditor(self):
        try:
            if not self._available() or not self._selected or not self._selected <= self._visible():
                raise ValueError("Selecione equipamentos observados no inventário atual e aguarde as operações terminarem.")
            c = self.scanner
            devices = [deepcopy(row) for row in c.devices if row["ip"] in self._selected]
            needs_environment = not c.recognition._scope_matches(c.recognition._environment)
            updates = category_batch(devices, [] if needs_environment else c.recognition._labels)
            self._review = dict(devices=devices, updates=updates, scope=deepcopy(self._scope),
                                environment=c.recognition._environment, needsEnvironment=needs_environment)
            shown = {row["ip"]: row for row in c.recognition.records(devices)}
            count = len(updates)
            unconfirmed = sum(not row["mac"] for row in updates)
            association_note = (f"{unconfirmed} " + ("associação por IP" if unconfirmed == 1 else "associações por IP")
                                + ", sem MAC atual; revise se o endereço mudar de equipamento." if unconfirmed
                                else "Os cadastros usarão o MAC atual para conferência nas próximas coletas.")
            self._data.update(editorOpen=True, rows=[dict(ip=row["ip"], name=shown[row["ip"]].get("nome", "")) for row in updates],
                environmentName=(c._inventory_context or {}).get("environment_label") or c.recognition._environment,
                needsEnvironment=needs_environment,
                note=f"{count} " + ("equipamento." if count == 1 else "equipamentos.")
                     + " Apelidos e resultados automáticos serão preservados. " + association_note)
            c.recognition.discard()
            self._publish()
        except ValueError as exc:
            self.scanner.notice.emit("Categoria em lote", str(exc))

    @Slot(int, str)
    def save(self, index, environment):
        try:
            c = self.scanner
            review = self._review
            if (not self._available() or not review or self._scope != review["scope"]
                    or set(row["ip"] for row in review["devices"]) != self._selected
                    or [row for row in c.devices if row["ip"] in self._selected] != review["devices"]):
                raise ValueError("A seleção ou a coleta mudou. Revise o lote novamente.")
            if not isinstance(index, int) or not 0 <= index < len(CATEGORIES):
                raise ValueError("Escolha uma categoria válida.")
            environment = environment.strip() if review["needsEnvironment"] else review["environment"]
            environment_key(environment)
            if c.environments.is_archived(environment):
                raise ValueError("Restaure o ambiente arquivado antes de alterar categorias.")
            self._data["busy"] = True
            c.recognition._data["busy"] = True
            c.recognition._publish()
            c.scheduler.pause("Categorias alteradas. Revise e ative a agenda novamente quando desejar.")

            def completed(rows, error):
                self._data["busy"] = False
                c.recognition._data["busy"] = False
                if error:
                    self._data.update(editorOpen=False, status="O lote não foi salvo. Atualize as identificações e revise novamente.")
                    self._review = None
                    c.recognition._data["busy"] = True
                    c.recognition._load()
                    c.notice.emit("Categoria em lote", self._data["status"])
                else:
                    if review["needsEnvironment"]:
                        c.recognition._association = dict(environment=environment, context=deepcopy(c._inventory_context), session=c._session)
                        c.setEnvironmentName(environment)
                        c.recognition._timer.stop()
                    count = len(review["updates"])
                    self._data.update(editorOpen=False, active=False, status=f"Categoria atualizada em {count} "
                                      + ("equipamento." if count == 1 else "equipamentos."))
                    self._review = None
                    self._selected.clear()
                    c.recognition._received(rows, None)
                self._publish()

            def update():
                updates = (category_batch(review["devices"], self.repository.list_device_labels(environment))
                           if review["needsEnvironment"] else review["updates"])
                return self.repository.set_device_categories(environment, updates, CATEGORIES[index])

            c._async("bulk-categories", update, completed)
            self._publish()
        except ValueError as exc:
            self.scanner.notice.emit("Categoria em lote", str(exc))

    @Slot()
    def cancel(self):
        if not self.busy:
            self._review = None
            self._data["editorOpen"] = False
        self._publish()
