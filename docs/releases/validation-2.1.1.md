# Validação local — 2.1.1 — 28/10/2026

Ambiente: Windows 10 x64, Python 3.14.6, PySide6 Essentials 6.12.0.
Testes da agenda com relógio controlado, interfaces fictícias em `192.0.2.0/24`
e arquivos temporários. Não foram executadas varreduras da LAN.

| Verificação | Resultado |
| --- | --- |
| Suíte completa | 334 testes aprovados |
| Recorrência | Primeira coleta após o intervalo; execução única por horário; espera após conclusão; evento de sessão antiga ignorado |
| Ocupação | Varredura, thread em encerramento, descoberta de interfaces e consultas de switch/L2 impedem um novo início; adiamento sem fila |
| Contexto | Ambiente/interface obrigatórios; mudança ou desaparecimento de interface pausa; callback após pausa, suspensão ou fechamento descartado |
| Relógios | Suspensão simulada com relógio monotônico contínuo ou parado, retrocesso e ajuste civil; nenhum horário acumulado é executado |
| Cancelamento | Pausar preserva coleta ativa; Interromper cancela e pausa; início manual invalida verificação pendente |
| Credenciais | Resolução renovada por início, erro sem fallback manual, segredo ausente do estado, rascunho e representação do plano |
| Preferências | Schema 5→6 com backup exato, intervalos validados, tema/cofre preservados; schemas anteriores cobertos pelas regressões existentes |
| Agenda QML | Seleção real do intervalo, bloqueio de rascunho não salvo, salvar sem fechar, ativar/pausar, próxima coleta, duas coletas sequenciais e reabertura inativa |
| Interface | Sete scripts Qt aprovados: agenda, preferências, navegação, inventário, cofre, L2 e histórico; sem avisos QML; agenda em 960×640, 1100×720 e 1440×900 |
| Build Windows | Executável 2.1.1 gerado e autoverificado com dados de demonstração, sem sondagens |
| Conteúdo do build | Três módulos novos presentes no arquivo Python do executável; seis testes da política aprovados usando o código extraído desse arquivo; QML final idêntico às fontes |

O smoke test da agenda usa o caminho assíncrono real do controlador para
descoberta, com um adaptador fictício; apenas o relógio e o serviço de coleta
são substituídos. A captura [da agenda](../assets/screenshots/desktop-schedule.png) usa esses dados.
A CI recebeu o novo smoke test; sua execução remota não foi acompanhada.

```powershell
.venv\Scripts\python.exe -B -m unittest discover -s tests
.venv\Scripts\python.exe -B -m tests.smoke.smoke_schedule --capture
.venv\Scripts\python.exe -B -m tests.smoke.smoke_preferences
.venv\Scripts\python.exe -B -m tests.smoke.smoke_navigation
.venv\Scripts\python.exe -B -m tests.smoke.smoke_ui
.venv\Scripts\python.exe -B -m tests.smoke.smoke_history
.venv\Scripts\python.exe -B -m tests.smoke.smoke_vault
.venv\Scripts\python.exe -B -m tests.smoke.smoke_l2
.venv\Scripts\python.exe -B scripts/build/build_windows.py
.venv\Scripts\python.exe -B scripts/build/package_release.py
```

As verificações simuladas não homologam suspensão física do Windows, identidade
da rede ou switches reais. LLDP/CDP/VLANs ainda dependem dessa homologação.
O [guia da agenda](../guides/scheduling.md) descreve os limites do contexto declarado,
o funcionamento com o aplicativo aberto e os recursos ainda pendentes.
