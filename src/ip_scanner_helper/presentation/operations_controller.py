"""Explicit operational actions; discovery history never owns manual watchlists."""

from threading import Event
from datetime import datetime, timezone
from copy import deepcopy
import subprocess
import time

from PySide6.QtCore import QObject, Property, QTimer, Signal, Slot

from ip_scanner_helper.domain.operations import environment_key, remote_address, share_path, power_request
from ip_scanner_helper.application.windows_inventory import query_users
from ip_scanner_helper.application.ports import OperationsRepository, WindowsAdministration


class OperationsController(QObject):
    stateChanged = Signal()

    def __init__(self, scanner, repository: OperationsRepository | None = None, windows: WindowsAdministration | None = None):
        super().__init__(scanner)
        self.scanner, self.repository, self.windows = scanner, repository, windows
        self._favorites = []
        self._environment = ""
        self._only_favorites = False
        self._favorite_scan = set()
        self._cancelled = Event()
        self._pending_power = None
        self._last_power = None
        self._power_deadline = 0
        self._power_context = None
        self._user_observations = {}
        self._data = {"favoritesBusy": False, "environmentOptions": ["Ambientes salvos"], "favoritesStatus": "Informe o ambiente na barra de coleta para usar Favoritos.",
                      "windowsBusy": False, "powerInFlight": False, "windowsStatus": "Consultas usam a identidade Windows atual.",
                      "adminIp": "", "adminName": "", "users": [], "shares": [], "usersNote": "", "sharesNote": "",
                      "powerPending": {}, "powerStatus": "", "canAbortPower": False}
        self._power_timer = QTimer(self)
        self._power_timer.setSingleShot(True)
        self._power_timer.timeout.connect(self._expire_power)
        self._environment_timer = QTimer(self)
        self._environment_timer.setSingleShot(True)
        self._environment_timer.setInterval(250)
        self._environment_timer.timeout.connect(self._load_favorites)
        self._refresh_environments()

    def _refresh_environments(self):
        if self.repository is None or self.scanner.demo:
            return
        manager = getattr(self.scanner, "_environments", None)
        if manager is not None and manager.state["enabled"]:
            manager.refresh()
            return
        def received(labels, error):
            if not error:
                self._data["environmentOptions"] = ["Ambientes salvos", *labels]
                self._publish()
        self.scanner._async("favorite_environments", self.repository.list_environments, received)

    @Property("QVariantMap", notify=stateChanged)
    def state(self):
        return dict(self._data, onlyFavorites=self._only_favorites, favorites=list(self._favorites),
                    favoriteIps=[item["ip"] for item in self._favorites], favoriteCount=len(self._favorites))

    def _publish(self):
        if not self.scanner._closed:
            self.stateChanged.emit()

    def environment_changed(self):
        self._environment_timer.stop()
        self.invalidate()
        self._environment = self.scanner._data["environmentName"].strip()
        self._favorites = []
        self._favorite_scan.clear()
        self._data.update(favoritesBusy=False, favoritesStatus="Informe o ambiente na barra de coleta para usar Favoritos.")
        self.scanner._jobs.pop("favorites", None)
        if self._environment and self.repository is not None and not self.scanner.demo:
            self._data.update(favoritesBusy=True, favoritesStatus="Carregando favoritos…")
            self._environment_timer.start()
        self.scanner._refresh()
        self._publish()

    def _load_favorites(self):
        if self.scanner._closed:
            return
        environment = self._environment
        self.scanner._async("favorites", lambda: self.repository.list_favorites(environment), self._received_favorites)

    def _received_favorites(self, rows, error):
        self._data["favoritesBusy"] = False
        if error:
            self._data["favoritesStatus"] = "Favoritos indisponíveis. O cadastro foi preservado."
        else:
            self._favorites = rows
            self._data["favoritesStatus"] = f"{len(rows)} favoritos · {self._environment}"
            self._refresh_environments()
        self.scanner._refresh()
        self._publish()

    @Slot()
    def toggleFavorite(self):
        c = self.scanner
        if c._closed or self._data["favoritesBusy"] or c.history.state["blocking"]:
            return
        try:
            environment_key(self._environment)
            device = c._data["selected"]
            if not device:
                raise ValueError("Selecione um equipamento.")
            context = c._inventory_context or {}
            if context and context.get("environment_id") != environment_key(self._environment):
                raise ValueError("O ambiente selecionado difere do inventário. Selecione o ambiente da coleta.")
            if c.demo:
                existing = next((r for r in self._favorites if r["ip"] == device["ip"]), None)
                rows = [r for r in self._favorites if r is not existing] if existing else [*self._favorites, {"ip": device["ip"], "nome": device["nome"]}]
                self._received_favorites(rows, None)
                return
            if self.repository is None:
                raise ValueError("Armazenamento de favoritos indisponível.")
            environment, ip, label = self._environment, device["ip"], str(device.get("nome") or "")[:253]
            self._data["favoritesBusy"] = True
            c._async("favorites", lambda: self.repository.toggle_favorite(environment, ip, label), self._received_favorites)
            self._publish()
        except ValueError as exc:
            c.notice.emit("Favoritos", str(exc))

    @Slot(bool)
    def showFavorites(self, enabled):
        self._only_favorites = enabled
        self.scanner._refresh()
        self._publish()

    def records(self, devices):
        if not self._only_favorites:
            return devices
        context = self.scanner._inventory_context or {}
        compatible = bool(self._environment) and context.get("environment_id") == environment_key(self._environment)
        observed = {d["ip"]: d for d in devices} if compatible or self.scanner.demo else {}
        rows = []
        for item in self._favorites:
            if item["ip"] in observed:
                rows.append(observed[item["ip"]])
            else:
                status = "Sem resposta confirmada nesta coleta" if item["ip"] in self._favorite_scan and not self.scanner._data["scanning"] else "Sem observação nesta coleta"
                rows.append(dict(item, tipo="Dispositivo não identificado", status=status, coleta_completa=False,
                                 origem="Cadastro manual de favorito", confianca="Não disponível"))
        return rows

    @Slot(str, int, float)
    def scanFavorites(self, community, workers, timeout):
        c = self.scanner
        if c.demo or c._closed or c._data["scanning"] or c.history.state["blocking"] or self._data["favoritesBusy"]:
            return
        try:
            environment_key(self._environment)
            if not self._favorites:
                raise ValueError("Adicione ao menos um favorito neste ambiente.")
            c.scheduler.pause("Varredura de favoritos solicitada. Ative a agenda novamente quando desejar.")
            targets, options = c._prepare_scan(community, workers, timeout, targets_override=[item["ip"] for item in self._favorites])
            self._favorite_scan = set(targets)
            self._only_favorites = True
            c._launch_scan(targets, options, trigger="favorites")
            self._publish()
        except (ValueError, RuntimeError) as exc:
            c.notice.emit("Não foi possível iniciar favoritos", str(exc))

    def close(self):
        self._cancelled.set()
        self._power_timer.stop()
        self._environment_timer.stop()

    def _expire_power(self):
        self._data["canAbortPower"] = False
        self._publish()

    def invalidate(self):
        self._cancelled.set()
        self._power_timer.stop()
        self.scanner._jobs.pop("windows", None)
        self._pending_power = None
        self._last_power = None
        self._user_observations.clear()
        self._data.update(windowsBusy=False, powerInFlight=False, adminIp="", adminName="", users=[], shares=[],
                          usersNote="", sharesNote="", powerPending={}, canAbortPower=False)
        self._publish()

    @Slot()
    def cancelWindows(self):
        self._cancelled.set()

    @Slot(result=bool)
    def openWindows(self):
        device = self.scanner._data["selected"]
        if not device or self._data["windowsBusy"]:
            return False
        self._data.update(adminIp=device["ip"], adminName=str(device.get("nome") or device["ip"]),
                          users=self._user_rows(self._user_observations.get(device["ip"], {})), shares=[],
                          usersNote=self._user_observations.get(device["ip"], {}).get("note", ""), sharesNote="")
        self._publish()
        return True

    def _run_windows(self, operation, received, *, power=False):
        c = self.scanner
        if c.demo or c._closed or self._data["windowsBusy"] or c._data["scanning"]:
            return
        if self.windows is None:
            c.notice.emit("Windows", "Serviço Windows indisponível.")
            return
        self._cancelled = Event()
        self._data.update(windowsBusy=True, powerInFlight=power, windowsStatus="Aguardando resposta do Windows…")
        session, context = c._session, deepcopy(c._inventory_context)
        def completed(result, error):
            if c._closed:
                return
            self._data["windowsBusy"] = False
            self._data["powerInFlight"] = False
            if session != c._session or context != c._inventory_context:
                self._data["windowsStatus"] = "Resultado descartado: o inventário mudou."
            elif error:
                self._data["windowsStatus"] = "A consulta falhou. Consulte o log."
            elif result.get("error"):
                self._data["windowsStatus"] = result["error"]
            else:
                received(result)
            if power and (error or result.get("error")):
                self._data["powerStatus"] = self._data["windowsStatus"]
            self._publish()
        cancelled = self._cancelled
        def run():
            try:
                return operation(cancelled)
            except (OSError, ValueError) as exc:
                return {"error": str(exc)}
        c._async("windows", run, completed)
        self._publish()

    @Slot()
    def queryUsers(self):
        ip = self._data["adminIp"]
        if not ip:
            return
        def received(result):
            self._apply_users(ip, result)
            self._data.update(users=self._user_rows(result), usersNote=result.get("note", ""),
                              windowsStatus="Sessões/contas consultadas" + (" · resultado parcial" if result.get("partial") else ""))
        self._run_windows(lambda cancel: self.windows.request({"action": "users", "ip": ip}, cancel), received)

    def _user_rows(self, result):
        rows = []
        for user in result.get("users", [])[:1024]:
            account = (str(user.get("domain") or "") + "\\" if user.get("domain") else "") + str(user.get("username") or "")
            if account:
                rows.append({"account": account, "state": str(user.get("state") or "Não distinguido"),
                             "source": str(result.get("source") or "Windows")})
        return rows

    def _apply_users(self, ip, result, *, refresh=True):
        self._user_observations[ip] = deepcopy(result)
        rows = self._user_rows(result)
        for device in self.scanner.devices:
            if device["ip"] == ip:
                device.update(usuarios_windows=" · ".join(dict.fromkeys(row["account"] for row in rows)) or ("Nenhuma conta retornada · parcial" if result.get("partial") else "Nenhuma conta retornada"),
                              usuarios_origem=str(result.get("source") or "Windows"),
                              usuarios_consultados_em=datetime.now(timezone.utc).isoformat())
        if refresh:
            self.scanner._refresh()

    @Slot()
    def queryInventoryUsers(self):
        targets = [d["ip"] for d in self.scanner.table.records if d in self.scanner.devices]
        if not targets:
            self.scanner.notice.emit("Windows", "Não há equipamentos observados na tabela para consultar.")
            return
        def received(result):
            for ip, observation in result["results"].items():
                self._apply_users(ip, observation, refresh=False)
            for device in self.scanner.devices:
                if device["ip"] in result["errors"]:
                    device["usuarios_windows"] = "Consulta indisponível"
                    device.pop("usuarios_origem", None)
                    device.pop("usuarios_consultados_em", None)
                    self._user_observations.pop(device["ip"], None)
            self.scanner.setColumn("usuarios_windows", True)
            self.scanner._refresh()
            self._data["windowsStatus"] = (f"Usuários: {len(result['results'])} consultas concluídas, {len(result['errors'])} indisponíveis"
                                            + (" · cancelado/limitado; pode haver alvos não consultados" if result["limited"] or result["submitted"] < len(targets) else ""))
        self._run_windows(lambda cancel: query_users(self.windows, targets, cancel), received)

    @Slot()
    def queryShares(self):
        ip = self._data["adminIp"]
        if not ip:
            return
        def received(result):
            rows = []
            for item in result.get("shares", [])[:1024]:
                name, kind = str(item.get("name") or ""), int(item.get("type", 0))
                if kind & 0xFFFF != 0:  # Only disk shares, not printers or IPC$.
                    continue
                try:
                    path = share_path(ip, name)
                except ValueError:
                    continue
                rows.append({"name": name, "path": path, "remark": str(item.get("remark") or ""),
                             "kind": "Administrativo/oculto" if kind & 0x80000000 or name.endswith("$") else "Pasta"})
            self._data.update(shares=rows, sharesNote=result.get("note", ""),
                              windowsStatus="Compartilhamentos consultados" + (" · resultado parcial" if result.get("partial") else ""))
        self._run_windows(lambda cancel: self.windows.request({"action": "shares", "ip": ip}, cancel), received)

    @Slot(str)
    def openShare(self, name):
        if self.scanner.demo or name not in {r["name"] for r in self._data["shares"]}:
            return
        try:
            subprocess.Popen(["explorer.exe", share_path(self._data["adminIp"], name)])
        except (OSError, ValueError) as exc:
            self.scanner.notice.emit("Compartilhamentos", str(exc))

    @Slot(str, result=bool)
    def preparePower(self, action):
        c = self.scanner
        if c.demo or c._closed or self._data["windowsBusy"] or c._data["scanning"]:
            return False
        try:
            device = c._data["selected"]
            if self.windows is None:
                raise ValueError("Serviço Windows indisponível.")
            if self._data["canAbortPower"] and time.monotonic() < self._power_deadline:
                raise ValueError("Há uma solicitação de energia em acompanhamento. Aguarde o prazo ou cancele se estiver pendente.")
            if not device or not any(d["ip"] == device["ip"] for d in c.devices) or c._data["viewMode"] != "inventory":
                raise ValueError("Selecione um equipamento observado no inventário atual.")
            if device["ip"] in {interface.address for interface in c._interfaces}:
                raise ValueError("O destino é uma interface deste computador. Selecione um equipamento remoto.")
            if self._data["adminIp"] and self._data["adminIp"] != device["ip"]:
                raise ValueError("O equipamento selecionado mudou. Reabra as ferramentas Windows.")
            if not c._inventory_context or c._inventory_context.get("environment_id") != environment_key(c._data["environmentName"].strip()):
                raise ValueError("Informe o ambiente da coleta atual antes de executar uma ação de energia.")
            power_request(device["ip"], action, 60, "Manutenção de TI")
            self._pending_power = (deepcopy(device), deepcopy(c._inventory_context), action)
            c.scheduler.pause("Ação de energia em revisão. Ative a agenda novamente quando desejar.")
            self._data["powerPending"] = {"ip": device["ip"], "name": device.get("nome", ""),
                                          "environment": c._data["environmentName"], "action": action}
            self._publish()
            return True
        except ValueError as exc:
            c.notice.emit("Energia remota", str(exc))
            return False

    @Slot()
    def discardPower(self):
        self._pending_power = None
        self._data["powerPending"] = {}
        self._publish()

    @Slot(int, str)
    def confirmPower(self, delay, message):
        if self._pending_power is None:
            return
        device, context, action = self._pending_power
        self.discardPower()
        c = self.scanner
        try:
            if c._closed or c.demo or c._data["scanning"] or self._data["windowsBusy"]:
                raise ValueError("O estado do aplicativo mudou. Revise a ação novamente.")
            if (device != c._data["selected"] or context != c._inventory_context
                    or context.get("environment_id") != environment_key(c._data["environmentName"].strip())):
                raise ValueError("O destino ou ambiente mudou. Revise a ação novamente.")
            request = power_request(device["ip"], action, delay, message)
            self._last_power, self._power_context = request, context
            self._power_deadline = time.monotonic() + delay
            self._power_timer.start(delay * 1000)
            self._data["canAbortPower"] = True
            self._data["powerStatus"] = f"Aguardando resposta de {device['ip']}; resultado não confirmado."
            def received(result):
                self._data.update(powerStatus=result.get("note", ""), windowsStatus=result.get("note", ""), canAbortPower=bool(result.get("accepted")))
            self._run_windows(lambda cancel: self.windows.request(request, cancel), received, power=True)
        except ValueError as exc:
            c.notice.emit("Energia remota", str(exc))

    @Slot()
    def abortPower(self):
        if not self._last_power or not self._data["canAbortPower"]:
            return
        c = self.scanner
        if (time.monotonic() >= self._power_deadline or self._power_context != c._inventory_context
                or self._power_context.get("environment_id") != environment_key(c._data["environmentName"].strip())):
            self._data["canAbortPower"] = False
            self._publish()
            c.notice.emit("Energia remota", "O prazo ou contexto mudou. Não foi enviado cancelamento remoto.")
            return
        request = {"ip": self._last_power["ip"], "action": "abort"}
        def received(result):
            self._data.update(powerStatus=result.get("note", ""), windowsStatus=result.get("note", ""), canAbortPower=False)
        self._run_windows(lambda cancel: self.windows.request(request, cancel), received, power=True)
