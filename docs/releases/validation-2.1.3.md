# Validação local — 2.1.3 — 29/10/2026

Windows x64, Python 3.14.6 e PySide6 Essentials 6.12.0. Fixtures, bancos e
preferências temporários. O envio WoL e as consultas de rede são substituídos
nos testes; nenhuma coleta de inventário pessoal foi executada.

| Verificação | Resultado |
| --- | --- |
| Suíte completa | 376 testes aprovados |
| Classificação | Portas/OUI/TTL isolados ou combinados não determinam função; assinaturas explícitas, prioridades e conflitos preservados |
| Nomes | Prefixos ambíguos, números patrimoniais, títulos Web e CN TLS não viram função por convenção de hostname; produtos específicos continuam reconhecidos |
| TTL | Valor observado preservado; hipótese de SO separada, com baixa confiança, sem atribuir marca Cisco ou papel de roteador |
| WoL | Prefixos /16, /23, /25 e /30; bind de origem antes do envio; somente broadcast dirigido, portas 9/7 e pacote de 102 bytes |
| Falhas WoL | Destino fora da rede, interface ausente ou alterada, /31-/32, MAC inválido, falha de bind/envio e resposta atrasada após fechar não produzem falso sucesso |
| GUI WoL | Sender simulado bloqueado por evento; navegação e detalhes continuam respondendo, botão ocupado bloqueia repetição e resultado distingue envio de acionamento |
| Topologia nativa | Enquadramento de 4.096 dispositivos expandidos e comportamento do botão Reduzir corrigidos; árvore completa cabe na área do canvas |
| Regressões gráficas | Oito scripts Qt aprovados: inventário, navegação, agenda, preferências, histórico, banco, cofre e L2; sem avisos QML |
| Automação de retenção | Aguarda item destacado e navega a partir do início do menu; duas execuções consecutivas aprovadas após falha intermitente de seleção |
| Build Windows | Executável 2.1.3 gerado e autoverificado; fingerprint do runtime coincide com as fontes finais |
| Conteúdo empacotado | 28 testes de classificação, preparação e envio WoL aprovados contra os módulos extraídos do PYZ do executável; Main.qml e TopologyPage.qml idênticos às fontes |

Reprodução:

```powershell
.venv\Scripts\python.exe -B -m unittest discover -s tests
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

Alterações paralelas de identificação e apresentação foram preservadas. Esses
resultados não comprovam precisão de nomes/classificação em uma rede real,
suporte WoL de cada equipamento ou interoperabilidade multifabricante L2.
Histórico antigo conserva a classificação e os textos da época da coleta.
Sem mudança de schema SQLite ou de preferências neste refinamento.

Consulte [critérios de classificação](../architecture/classification.md) e
[operação e homologação WoL](../guides/wake-on-lan.md). CI remota não acompanhada nesta etapa.
