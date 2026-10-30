# Validação local — 2.2.0 — 29/10/2026

Windows 10 x64, Python 3.14.6 e PySide6 Essentials 6.12.0. Banco e preferências
temporários, contas e equipamentos fictícios em `192.0.2.0/24`. Nenhuma chamada
de desligamento, reboot ou enumeração foi enviada a um equipamento real.

| Verificação | Resultado |
| --- | --- |
| Suíte completa | 406 testes aprovados; 15 regressões de lote/Favoritos/controlador repetidas após fechar o limite de admissão |
| Favoritos | Persistência entre reaberturas, lista de ambientes salvos, isolamento por ambiente/IP, remoção, recusa de banco desconhecido e alvos exatos no serviço de coleta |
| Evidências | Favoritos sem observação não entram na lista de presenças; dados de outra rede não são associados ao IP da lista atual |
| Usuários | WTS ativo/desconectado com buffers e handles liberados; fallback NetWkstaUserEnum identificado; busca por conta sem alterar categoria |
| Lote Windows | No máximo dois auxiliares, prazo global, parada de admissões, cancelamento e resultados associados aos IPs corretos |
| SMB | Nomes/tipos/comentários de nível 1, flags especiais, filtro IPC/impressoras, UNC validado e abertura restrita a nomes enumerados |
| Energia | Confirmação obrigatória, destino/contexto fixados, cancelamento de revisão sem chamada, mudança de seleção/ambiente bloqueada, sem force e erro de privilégio sem repetição |
| Auxiliar | JSON sem shell, prazo/cancelamento encerrando processo, resultado de energia indeterminado explicitado; chamada CLI inválida não cria arquivos em LOCALAPPDATA temporário |
| Persistência | Schema 8 com backup exato de 1–7; tema, agenda e retenção preservados. Contas/compartilhamentos/comandos fora dos snapshots históricos |
| GUI de operações | Cliques reais em Favoritar, filtro, consultar favoritos, usuários, listar pastas, cancelar consulta lenta, cancelar revisão, confirmar reboot/shutdown e abortar pedido; todos os remotos simulados |
| Regressões gráficas | Nove scripts Qt aprovados, incluindo operações e as oito telas/fluxos anteriores; zero avisos QML. Operações e demais fluxos relevantes exercitados em 960×640, 1100×720 e 1440×900 |
| Capturas | Quatro imagens com dados fictícios geradas por `smoke_operations.py --capture`; sessões e confirmação de energia inspecionadas visualmente |
| Build | Executável 2.2.0 gerado e autoverificado; dependência QtQuick.Shapes incluída para os ícones e fingerprint final conferido |
| Auxiliar empacotado | Troca JSON real por pipes no executável sem console; operação inválida recusada sem chamadas remotas ou arquivos pessoais. Verificação incorporada ao build e exigida no empacotamento |
| Módulos e recursos finais | 28 testes aprovados contra os módulos extraídos do executável; todos os QML idênticos às fontes, módulo Shapes e licença dos ícones presentes |

```powershell
.venv\Scripts\python.exe -B -m unittest discover -s tests
.venv\Scripts\python.exe -B -m tests.smoke.smoke_operations --capture
.venv\Scripts\python.exe -B -m tests.smoke.smoke_ui
.venv\Scripts\python.exe -B -m tests.smoke.smoke_navigation
.venv\Scripts\python.exe -B -m tests.smoke.smoke_schedule
.venv\Scripts\python.exe -B -m tests.smoke.smoke_preferences
.venv\Scripts\python.exe -B -m tests.smoke.smoke_history
.venv\Scripts\python.exe -B -m tests.smoke.smoke_database
.venv\Scripts\python.exe -B -m tests.smoke.smoke_vault
.venv\Scripts\python.exe -B -m tests.smoke.smoke_l2
.venv\Scripts\python.exe -B scripts/build/build_windows.py
.venv\Scripts\python.exe -B scripts/build/package_release.py
```

O teste de operações entra pela interface renderizada e usa SQLite real, mas
substitui o serviço Windows inteiro. Os testes dos adaptadores usam DLLs
simuladas; o teste CLI do auxiliar recebe uma operação inválida e não chama API
remota. As imagens são exemplos, não evidência de consulta a estações reais.

Homologação física de WTS/NetAPI/energia, autenticação de domínio/workgroup,
políticas, firewall e destinos indisponíveis permanece pendente. O app informa
observações e aceitação de solicitações, sem garantir pessoa ativa, acesso
anônimo, identidade física ou execução final do comando. CI remota não acompanhada.
Consulte [uso e limites](../guides/windows-operations.md).
