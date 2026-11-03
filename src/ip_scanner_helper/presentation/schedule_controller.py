"""Qt orchestration of an explicitly armed, session-local recurring scan."""

from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta

from PySide6.QtCore import QObject, Property, QTimer, Signal, Slot

from ip_scanner_helper.application.scheduling import RecurringSchedule
from ip_scanner_helper.application.scanner import ScanOptions
from ip_scanner_helper.domain.credentials import CredentialError
from ip_scanner_helper.domain.interfaces import LocalInterface


@dataclass(frozen=True)
class SchedulePlan:
    targets: tuple[str, ...]
    interface: LocalInterface
    options: ScanOptions = field(repr=False)
    signature: tuple = field(repr=False)


class ScheduleController(QObject):
    stateChanged = Signal()

    def __init__(self, scanner, *, policy=None):
        super().__init__(scanner)
        self.scanner = scanner
        self.policy = policy or RecurringSchedule()
        self._plan = None
        self._generation = 0
        self._verification_started = None
        self._closed = False
        self._message = "Escolha um intervalo e ative para esta sessão."
        self._summary = ""
        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.poll)
        self.timer.start()

    @Property("QVariantMap", notify=stateChanged)
    def state(self):
        remaining = self.policy.remaining
        next_run = ((datetime.now().astimezone() + timedelta(seconds=remaining)).strftime("%d/%m %H:%M:%S")
                    if remaining is not None else "")
        labels = {"off": "Inativa", "paused": "Pausada", "armed": "Aguardando", "checking": "Verificando rede", "running": "Em execução"}
        return {"phase": self.policy.phase, "active": self.policy.active,
                "label": labels[self.policy.phase], "nextRun": next_run,
                "message": self._message, "summary": self._summary,
                "intervalMinutes": self.scanner._preferences.schedule_interval_minutes}

    def _signature(self):
        c = self.scanner
        prefs = c.preferences_snapshot()
        index = c._data["interfaceIndex"]
        interface = c._interfaces[index] if 0 <= index < len(c._interfaces) else None
        return (c._data["target"], c._data["environmentName"].strip(), interface, prefs.credential_id,
                prefs.mode, prefs.workers, prefs.target_timeout, prefs.port_profile, prefs.probe_timeouts,
                prefs.probe_rate_limit, prefs.schedule_interval_minutes)

    def _busy(self):
        c = self.scanner
        return (c._closed or c._data["scanning"] or c._data["stopping"] or bool(getattr(c.service, "running", False))
                or c._data["interfacesBusy"] or c._data["switchBusy"] or c._data["l2Busy"] or c._data["wolBusy"]
                or c._history.state["blocking"] or c.operations.state["windowsBusy"] or c.bulkCategories.busy)

    @Slot(str, result=bool)
    def activate(self, community):
        if self._closed or self.scanner.demo:
            self._message = "A agenda está disponível somente na execução normal do aplicativo."
            self.stateChanged.emit()
            return False
        if self.policy.active:
            return True
        if self._busy():
            self._message = "Aguarde o término das operações antes de ativar a agenda."
            self.stateChanged.emit()
            return False
        try:
            c = self.scanner
            targets, options = c._prepare_scan(community, c._data["workers"], c._data["targetTimeout"])
            index = c._data["interfaceIndex"]
            if not 0 <= index < len(c._interfaces) or not c._data["environmentName"].strip():
                raise ValueError("Selecione uma interface e informe o ambiente no Inventário antes de ativar.")
            self.policy.arm(c._preferences.schedule_interval_minutes)
            self._plan = SchedulePlan(tuple(targets), c._interfaces[index], options, self._signature())
        except (ValueError, RuntimeError, CredentialError) as exc:
            self._message = str(exc)
            self.stateChanged.emit()
            return False
        self._generation += 1
        self._summary = f"{c._data['target']} · {c._data['environmentName'].strip()} · {self._plan.interface.label} · {options.port_profile.name}"
        self._message = "Ativa nesta sessão. A primeira varredura ocorrerá após o intervalo."
        self.stateChanged.emit()
        return True

    @Slot()
    @Slot(str)
    def pause(self, reason="Pausada pelo usuário. Ative novamente para usar a configuração atual."):
        if not self.policy.active:
            return
        self.policy.stop(paused=True)
        self._generation += 1
        self._plan = None  # Forget manual secrets and invalidate in-flight interface checks.
        self._message = reason
        self.stateChanged.emit()

    def configuration_changed(self):
        if self._plan is not None and self._signature() != self._plan.signature:
            self.pause("Configuração alterada. Revise o ambiente e ative a agenda novamente.")

    @Slot()
    def poll(self):
        if self._closed:
            return
        self.configuration_changed()
        outcome = self.policy.tick(busy=self._busy())
        if (outcome != "due" and self.policy.phase == "checking" and self._verification_started is not None
                and self.policy.monotonic() - self._verification_started > 15):
            self.pause("A verificação da interface excedeu o prazo. Confira a rede e ative a agenda novamente.")
            return
        if outcome == "rebase":
            self._generation += 1
            self._message = "Retomada ou alteração de relógio detectada. Aguardando um intervalo completo."
        elif outcome == "busy":
            self._message = "Horário adiado: há uma operação em andamento. Nenhuma varredura foi enfileirada."
        elif outcome == "due":
            token = self._generation
            self._verification_started = self.policy.monotonic()
            self._message = "Conferindo a interface antes de iniciar."
            self.scanner._async("schedule-network", self.scanner.desktop.discover_interfaces,
                                lambda result, error: self._verified(token, result, error))
        if self.policy.active or outcome:
            self.stateChanged.emit()

    def _verified(self, token, result, error):
        # A queued completion may run before the one-second timer on resume.
        self.poll()
        if self._closed or token != self._generation or self.policy.phase != "checking":
            return
        self.configuration_changed()
        plan = self._plan
        if plan is None:
            return
        if error or plan.interface not in (result or []):
            self.pause("Interface indisponível ou alterada. Confira a rede e ative a agenda novamente.")
            return
        if self._busy():
            self.policy.rearm()
            self._message = "Horário adiado: há uma operação em andamento."
            self.stateChanged.emit()
            return
        try:
            # Resolve vault credentials anew. Manual input exists only in this plan.
            community = self.scanner._community(plan.options.community)
            options = replace(plan.options, community=community)
            session = self.scanner._launch_scan(plan.targets, options, trigger="scheduled")
            self.policy.started(session)
            self._message = "Varredura agendada em andamento. Pausar a agenda preserva esta coleta."
        except (ValueError, RuntimeError, CredentialError):
            self.pause("Não foi possível iniciar. Confira a rede, os parâmetros e a credencial selecionada.")
        self.stateChanged.emit()

    def finished(self, session, *, cancelled=False):
        if cancelled and self.policy.session == session:
            self.pause("Varredura interrompida. Ative a agenda novamente quando desejar.")
        elif self.policy.finished(session):
            self._message = "Coleta encerrada. A próxima varredura aguardará um intervalo completo."
            self.stateChanged.emit()

    def close(self):
        self.timer.stop()
        self._closed = True
        self._generation += 1
        self._plan = None
        self.policy.stop()
