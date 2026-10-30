# Validação local — 2.1.2 — 28/10/2026

Ambiente: Windows 10 x64, Python 3.14.6, PySide6 Essentials 6.12.0 e SQLite
da biblioteca padrão. Dados fictícios em `192.0.2.0/24`, bancos e preferências
temporários. Nenhuma limpeza ou varredura foi executada no ambiente pessoal.

| Verificação | Resultado |
| --- | --- |
| Suíte completa do workspace | 356 testes aprovados, incluindo regressões de rede Windows/ARP |
| Retenção | Padrão desativado, execução ociosa e no máximo diária por processo, sessão em andamento protegida, comparação por data com fuso e limite estrito |
| Prévia | Cancelar preserva dados; mudança do banco ou cruzamento do prazo antes de confirmar rejeita o lote |
| Recuperação | Backup completo antes do DELETE; falha de backup, falta de espaço e bloqueio por outra conexão preservam as coletas; falha no lote reverte a transação |
| VACUUM | Backup antes da otimização, redução de arquivo com páginas livres e preservação lógica de sessões/reservas |
| Reset | Confirmação obrigatória, limpeza do banco e tabela em memória; reservas/tags preservadas; sessão sem encerramento impede a ação |
| Aging | Isolamento por ambiente, limite pela data da coleta, exclusão de observações futuras, silêncio permanece sem resposta e reservas permanecem manuais |
| Preferências | Migração 6→7 com backup exato, agenda/tema preservados; validação estrita dos intervalos e cobertura das migrações anteriores |
| GUI | Oito scripts Qt aprovados: banco, histórico, agenda, preferências, navegação, inventário, cofre e L2; sem avisos QML; manutenção em três tamanhos de janela |
| IPAM | Corrigida área de mapa com tamanho zero ao alternar a lista; layout dimensionado e regressão com geometria real, inclusive em 960×640 |
| Build | Executável 2.1.2 gerado e autoverificado com dados fictícios |
| Conteúdo do build | Módulos de manutenção presentes; quatro arquivos QML idênticos às fontes finais; nove testes SQLite aprovados contra o adaptador extraído do executável |

O smoke test de manutenção aciona os botões reais de prévia/cancelar/confirmar,
VACUUM e reset contra um banco temporário. A retenção automática usa relógio de
teste para tornar as datas determinísticas. Outros testes exercitam o worker
SQLite real e o cancelamento de confirmações por mudanças concorrentes.
O loop QtTest libera execução para a thread de armazenamento entre verificações.

```powershell
.venv\Scripts\python.exe -B -m unittest discover -s tests
.venv\Scripts\python.exe -B -m tests.smoke.smoke_database --capture
.venv\Scripts\python.exe -B -m tests.smoke.smoke_history
.venv\Scripts\python.exe -B -m tests.smoke.smoke_schedule
.venv\Scripts\python.exe -B -m tests.smoke.smoke_preferences
.venv\Scripts\python.exe -B -m tests.smoke.smoke_navigation
.venv\Scripts\python.exe -B -m tests.smoke.smoke_ui
.venv\Scripts\python.exe -B -m tests.smoke.smoke_vault
.venv\Scripts\python.exe -B -m tests.smoke.smoke_l2
.venv\Scripts\python.exe -B scripts/build/build_windows.py
.venv\Scripts\python.exe -B scripts/build/package_release.py
```

Sem alteração das regras de classificação ou homologação física da rede.
Logs avançados e reconhecimento personalizado ficaram fora deste incremento,
conforme o escopo escolhido. A CI recebeu o smoke test do banco; a execução
remota não foi acompanhada. Consulte [uso e limitações](../guides/database-maintenance.md).
