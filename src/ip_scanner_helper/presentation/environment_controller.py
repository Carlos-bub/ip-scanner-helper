"""Environment settings, using the history worker for serialized storage work."""

from PySide6.QtCore import QObject, Property, Signal, Slot

from ip_scanner_helper.domain.operations import environment_key


class EnvironmentController(QObject):
    stateChanged = Signal()
    confirmationRequested = Signal()

    def __init__(self, scanner):
        super().__init__(scanner)
        self.scanner, self.history = scanner, scanner.history
        if self.history.service and getattr(self.history.service, "environments", None):
            scanner._jobs.pop("favorite_environments", None)
        self._data = dict(rows=[], preview={}, status="", selectedId="")
        self.history.stateChanged.connect(self._publish)
        self.scanner.stateChanged.connect(self._publish)
        self.scanner.operations.stateChanged.connect(self._publish)
        self.scanner.recognition.stateChanged.connect(self._publish)
        self.history.operationCompleted.connect(self._history_changed)

    def _history_changed(self, action):
        if action in ("initialize", "restore", "maintain") or (action == "save_session" and not self.scanner.state["scanning"]):
            self.refresh()

    @Property("QVariantMap", notify=stateChanged)
    def state(self):
        enabled = bool(self.history.service and getattr(self.history.service, "environments", None))
        busy = any(item[0].startswith("environment_") for item in self.history._pending.values())
        c = self.scanner
        can_modify = (enabled and self.history.state["canMaintain"] and not c.operations.state["favoritesBusy"]
                      and not c.operations.state["windowsBusy"] and not c.recognition.state["busy"])
        selected = next((row for row in self._data["rows"] if row["id"] == self._data["selectedId"]), {})
        return dict(self._data, enabled=enabled, busy=busy, canModify=can_modify, selected=selected)

    def _publish(self):
        if not self.scanner._closed:
            self.stateChanged.emit()

    def _failed(self, error):
        self._data.update(preview={}, status="Operação não concluída. Atualize a lista e revise a prévia; confira se há coletas sem encerramento ou outra instância aberta.")
        self._publish()

    def _request(self, action, *args, callback):
        accepted = self.history._request(action, *args, callback=callback, error_callback=self._failed)
        if not accepted:
            self._failed(None)
        return accepted

    @Slot()
    def refresh(self):
        if not self.state["enabled"] or not self.history._ready or self.state["busy"]:
            return
        self._request("environment_list", callback=self._received)

    def _received(self, rows):
        self._data["rows"] = rows
        if not any(row["id"] == self._data["selectedId"] for row in rows):
            self._data["selectedId"] = ""
        c = self.scanner
        c.operations._data["environmentOptions"] = ["Ambientes salvos", *sorted({row["label"] for row in rows if not row["archived"]})]
        c.operations._publish()
        self._publish()

    @Slot(str)
    def select(self, identifier):
        self._data.update(selectedId=identifier, preview={})
        self._publish()

    def is_archived(self, label):
        return bool(label) and any(row["id"] == environment_key(label) and row["archived"] for row in self._data["rows"])

    @Slot(bool)
    def setArchived(self, archived):
        state = self.state
        if not state["canModify"] or not state["selected"]:
            return
        identifier = state["selected"]["id"]
        self.scanner.scheduler.pause("Ambiente alterado. Revise e ative a agenda novamente quando desejar.")

        def completed(_):
            self._data.update(preview={}, status="Ambiente arquivado. Os dados foram preservados." if archived else "Ambiente restaurado na lista de seleção.")
            if archived and self.scanner.state["environmentName"] and environment_key(self.scanner.state["environmentName"]) == identifier:
                self.scanner.setEnvironmentName("")
            self.refresh()

        self._request("environment_archive", identifier, archived, callback=completed)

    @Slot()
    def previewDeletion(self):
        state = self.state
        if not state["canModify"] or not state["selected"]:
            return
        self._data["preview"] = {}

        def received(plan):
            if plan["runningCount"]:
                self._data["status"] = "Este ambiente possui coletas sem encerramento registrado. A exclusão foi bloqueada."
            else:
                self._data["preview"] = plan
                self._publish()
                self.confirmationRequested.emit()

        self._request("environment_preview", state["selected"]["id"], callback=received)

    @Slot()
    def cancelDeletion(self):
        self._data["preview"] = {}
        self._publish()

    @Slot(str)
    def confirmDeletion(self, name):
        plan = dict(self._data["preview"])
        if not self.state["canModify"] or not plan or plan["id"] != self._data["selectedId"] or name != plan["label"]:
            self._data["status"] = "Aguarde as operações e confirme o nome exato do ambiente na prévia."
            self._publish()
            return
        self._data["preview"] = {}
        self.scanner.scheduler.pause("Exclusão de ambiente solicitada. A agenda foi pausada.")

        def completed(result):
            c = self.scanner
            identifier = result["id"]
            selected_removed = bool(self.history._selected and self.history._selected["network_context"].get("environment_id") == identifier)
            for attribute in ("_loaded", "_selected"):
                value = getattr(self.history, attribute)
                if value and value["network_context"].get("environment_id") == identifier:
                    setattr(self.history, attribute, None)
            self.history._data["diffRows"] = []
            if self.history._data["view"] == "diff":
                self.history._data["view"] = "sessions"
            if selected_removed:
                self.history._data.update(selectedId="", selectedTitle="", sessionDetails="", diffRows=[], addressRows=[], reservations=[], view="sessions")
            if (c._inventory_context or {}).get("environment_id") == identifier:
                c._maintenance_completed("reset")
                c._data["status"] = "Ambiente excluído · pronto para nova coleta"
                c._publish()
            if c.state["environmentName"] and environment_key(c.state["environmentName"]) == identifier:
                c.setEnvironmentName("")
            self._data.update(selectedId="", status="Ambiente excluído. Backups dos dois bancos: " + result["backup"])
            self.history.refresh()
            self.history.refreshDatabaseInfo()
            self.refresh()

        self._request("environment_delete", plan["id"], plan["revision"], callback=completed)
