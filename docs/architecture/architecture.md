# Arquitetura e decisões

A apresentação usa componentes QML por responsabilidade: `ScanToolbar` coordena controles de coleta;
`DeviceInspector` é compartilhado entre tabela e mapa; `WindowsToolsPane`
embute consultas e `RemotePowerDialog` preserva a revisão de energia.
`AppMenu`, `AppMenuItem` e `AppMenuSeparator` isolam o estilo de menus do
destaque padrão do Qt, com cores dos temas e submenus nativos do controle.
`HistoryPage` reutiliza o serviço em modos Endereços IP/Histórico, e o estado
de exibição da coleta fica no domínio. O schema 9 de preferências acrescenta
a coluna de estado. O [guia de navegação](../guides/navigation-and-appearance.md) descreve as telas,
e a [validação funcional](../releases/validation-interface.md) registra sua cobertura.

Apelidos cadastrados após a coleta usam uma associação explícita por ambiente,
sessão e cópia do contexto no `RecognitionController`. A associação não modifica
o contexto capturado ou os snapshots históricos. A persistência continua em
`operations.db`, sem migração adicional. O aplicativo apresenta apenas a
topologia nativa; exemplos HTML permanecem como artefatos da documentação.

O aplicativo usa um único pacote em `src/ip_scanner_helper/`, organizado por responsabilidade. A decisão e seus limites estão em [0001 — Pacote src e separação de responsabilidades](decisions/0001-modular-desktop-architecture.md).

## Camadas e dependências

Veja a [estrutura de pastas](repository-layout.md) para documentação,
automação e testes.

| Parte | Responsabilidade | Pode importar do projeto |
| --- | --- | --- |
| `domain/` | Classificação, inventário, alvos, interfaces e evidências de topologia | Domínio |
| `application/` | Varredura, sessões, observações e contratos | Aplicação e domínio |
| `infrastructure/` | Coleta de rede, APIs Windows, arquivos e logs | Infraestrutura, contratos da aplicação, domínio e recursos |
| `presentation/` | Estado Qt, modelo visual, QML e interação | Apresentação, aplicação, domínio e recursos |
| `resources/` | Dados fictícios e template HTML instaláveis | Biblioteca padrão |
| `bootstrap.py` | Construção das implementações e serviços | Aplicação e infraestrutura |
| `cli.py` | Argumentos, logs e inicialização da janela | Composição e apresentação |

```mermaid
flowchart LR
    CLI[CLI] --> Bootstrap[bootstrap.py]
    CLI --> Qt[Apresentação Qt / QML]
    Bootstrap --> Service[ScanService]
    Bootstrap --> Adapters[Implementações de rede e exportação]
    Qt --> Service
    Service --> Scanner[scan_device]
    Scanner --> Port[NetworkProbe]
    Adapters -. implementam .-> Port
    Scanner --> Domain[Regras de domínio]
```

`NetworkProbe` define as operações utilizadas pelo scanner. O coletor concreto é recebido por parâmetro, e `ScanService` recebe essa implementação por construtor. Os testes podem substituir o coletor sem importar Windows ou Qt na aplicação.

`DesktopServices` explicita descoberta de interfaces, exportações, mapa e coleta de switches. O controlador Qt recebe essas capacidades e um serviço de varredura; não importa coletores concretos nem os constrói. A fábrica em `bootstrap.py` apenas conecta os objetos, sem abrir sockets ou iniciar threads de rede.

`Preferences` e `WindowPreferences` são valores imutáveis e validados no domínio. O contrato `PreferencesStore` fica na aplicação; `JsonPreferencesStore`, na infraestrutura. A composição fornece o armazenamento ao ciclo de vida Qt, e o controlador recebe apenas o contrato. Demonstração e autoverificação dispensam esse armazenamento. A geometria e os monitores pertencem à apresentação. Consulte [preferências e contexto](preferences-and-context.md).

`tests/test_architecture.py` verifica limites de importação, ciclos e execução do pacote instalado fora da raiz. Não é necessário criar uma classe para cada função; regras puras permanecem funções, e os contratos existem nos pontos onde há uma implementação externa.

## Separação entre coleta e interface

`ScanOptions` é uma configuração imutável capturada antes da execução. Nenhuma tarefa de rede lê widgets ou propriedades Qt. `scan_device` recebe um endereço, opções, evento de cancelamento e um snapshot do cache ARP; retorna um registro ou `None`. Recebe o coletor por `resolver` e pode publicar presença parcial por `on_discovery`, antes do enriquecimento completo.

`NetworkContext` captura interface, endereço/prefixo, gateway, alvos e um ambiente opcional explicitamente informado. `ScanService.context` e o evento de conclusão expõem cópias defensivas dos metadados. Sem confirmação de ambiente, o escopo de comparação é exclusivo da sessão; com confirmação, inclui o identificador do ambiente e o hash dos alvos efetivos. Interface/CIDR isolados não autorizam reunir redes. O mapa dos resultados usa o gateway capturado, independente das escolhas feitas para a próxima coleta.

`ScanService` agenda até duas vezes o número de workers em tarefas pendentes. A lista de endereços é validada antes da alocação e possui limite de 4.096 destinos. Assim, a aplicação não materializa uma rede `/8` e não cria uma fila ilimitada de futures.

`ScanTimeouts`, em `domain/scan_policy.py`, centraliza os limites de coleta e é parte das opções imutáveis. A importação anterior por `application.timing` continua disponível. `ProbeContext`, na aplicação, transporta prazos monotônicos e cancelamento até os adaptadores. O orçamento começa no worker do IP; fila e preparação da sessão ficam fora dele. Consulte [prazos e DNS reverso](scan-timeouts.md) para os limites cooperativos, resultados inconclusivos e liberação de callbacks tardias.

`ServicePort` e `PortProfile`, no domínio, validam protocolo, número, descrição, identidade e limites dos perfis. A infraestrutura TCP recebe somente o mapa de portas da sessão; consultas UDP continuam em coletores específicos. As preferências persistem os perfis personalizados e o perfil escolhido, mas os workers recebem uma configuração imutável antes da execução. O diálogo QML mantém rascunhos de coleta, perfis e tempos e os envia para validação conjunta; o cofre possui operações próprias. A migração de schema pertence ao armazenamento JSON, com backup anterior à substituição. Ver [perfis e tempos](../guides/port-profiles.md).

Cada execução recebe um identificador próprio e seu próprio evento de cancelamento. O serviço não aceita sobreposição. O consumidor descarta eventos de outras sessões. A parada cancela tarefas pendentes e solicita cancelamento às demais entre as operações de rede. Ela não interrompe uma função nativa no meio da chamada.

Todas as exceções das futures são lidas e transformadas em eventos de erro. A conclusão informa endereços analisados, total, erros, coletas incompletas e estado de cancelamento. Um esgotamento de tempo sem presença confirmada produz um evento `incomplete`, separado de um dispositivo confirmado ou erro. Nenhuma parada é promovida artificialmente a 100%.

Um `QTimer` do `ScannerController` consome até 200 eventos de varredura e 20 conclusões auxiliares por ciclo. Apenas a thread principal altera o estado Qt e o modelo da tabela. Tarefas auxiliares entregam dados por fila, com tokens que descartam resultados substituídos. A interface declara seus vínculos em QML e não executa sondas de rede.

## Evidências e identificação

`presentation/qml/Main.qml` compõe a navegação, `ScanToolbar.qml` reúne a coleta e `DeviceInspector.qml` apresenta os detalhes; tema e controles reutilizáveis ficam em arquivos separados. `InventoryModel`, derivado de `QAbstractTableModel`, fornece as células para o `TableView`, que reutiliza os delegados visíveis. O controlador mantém a seleção por IP, por isso ordenar ou configurar colunas não altera o equipamento associado às ações. `domain/inventory.py` implementa busca, filtros e ordenação sem depender de Qt. Latências ausentes ficam ao final nas duas direções.

O painel lateral usa abas roláveis e começa fechado em qualquer largura de janela. A seleção simples não o abre; o usuário escolhe abrir pelo botão, duplo clique ou Enter. A tabela de IPs ocupa a largura disponível, e o painel só divide esse espaço enquanto estiver aberto. As opções de sondagem são capturadas no início da sessão, e seus controles ficam desativados durante a execução.

Uma entrada no cache ARP fornece somente um MAC anterior. O equipamento precisa responder agora a ARP, ICMP, TCP ou SNMP antes de entrar no inventário. Um MAC aproveitado do cache recebe essa origem explicitamente.

O nome prioriza `sysName`, DNS reverso, NetBIOS e certificado RDP, seguido das assinaturas de aplicação. Títulos de páginas e modelos não são tratados como comprovação de hostname. A origem permanece disponível no registro.

As regras de categoria são conservadoras e separadas do nome: assinaturas explícitas e convenções delimitadas têm origem e confiança; conflitos do mesmo nível são inconclusivos. Portas, fabricante e TTL não determinam função sozinhos ou combinados. Não existe confirmação de Active Directory apenas pelo hostname ou RDP. Consulte os [critérios de classificação](classification.md).

A confiança é qualitativa. Não é uma avaliação de autenticidade criptográfica nem uma probabilidade calibrada. `visto_em` é registrado em UTC em formato ISO 8601.

## Protocolos

O codec SNMP compartilhado suporta comprimentos BER curtos e longos, OIDs com componentes em base 128, inteiros e os valores necessários às MIBs consultadas. Ele rejeita mensagens truncadas, comprimento indefinido, tags inesperadas e erros do agente.

As requisições usam IDs aleatórios e sockets UDP conectados ao destino. Uma resposta precisa ter o ID, versão e comunidade esperados. `sysName` e `sysDescr` são independentes: timeout de um não elimina o outro. Somente a comunidade configurada é consultada.

O walk compara componentes numéricos de OID, exige avanço estrito e verifica o limite da subárvore. Limites: 4.096 interfaces, 10.000 entradas de FDB e orçamento de 15 segundos por árvore. Resultados interrompidos são sinalizados como parciais. GETBULK adaptativo e fallback GETNEXT estão implementados; a cobertura continua limitada pelo agente, resposta e orçamento.

Certificados são lidos pela estrutura do subject ASN.1, sem confundir o CN do emissor com o nome do equipamento. A coleta TLS permite certificados locais não confiáveis; ela não autentica o equipamento.

## Operações de suporte

As operações de suporte ficam em `OperationsController`, com a interface em
`WindowsToolsPane.qml` e `RemotePowerDialog.qml`, sem acrescentar sondas ao ciclo padrão do scanner.
`OperationsRepository` abstrai o cadastro manual de Favoritos em SQLite separado
do histórico; `WindowsAdministration` abstrai os pedidos Win32. O lote opcional
de usuários fica na aplicação, com duas chamadas simultâneas e orçamento próprio.
O adaptador inicia um processo auxiliar oculto por pipes para tornar RPCs
canceláveis por término do processo, sem consumir os workers do inventário.
Mensagens de energia distinguem pedido aceito e execução confirmada. Dados de
contas permanecem em memória; snapshots usam a lista de campos permitidos do
histórico. Veja [operações Windows](../guides/windows-operations.md).

## Mapas e exportações

`domain/topology.py` modela agrupamentos lógicos e caminhos FDB sem posições. Tipos de relação distinguem agrupamento, FDB e vizinhança reportada por LLDP/CDP. Não cria switches fictícios nem escolhe um pai entre vários observadores. Gateway é contexto; FDB não prova adjacência física direta. Estados fictícios e hierarquia explícita pertencem a `demo_topology.json`, separado dos dados coletados.

O HTML incorpora o template instalado de `resources/templates/topology.html`, compartilhado sem depender de Qt, e JSON escapado contra fechamento de `script`. O JavaScript usa `textContent` e elementos SVG criados pela API do DOM, sem inserir dados coletados em `innerHTML`. Não há recursos de CDN. `topology-layout.js` calcula a geometria de grupos, árvore e malha; `topology-map.js` mantém seleção, ramos recolhíveis, painel e câmera dos exemplos offline. O mapa permite busca, filtro, pan, foco animado e teclado; mudanças de posição não alteram as relações. Grupos começam recolhidos; não há paginação. O exemplo e as exportações permanecem autocontidos. `diagram_export.py` gera XML Draw.io e DOT a partir do mesmo modelo, sem depender do estado visual do navegador. Ver [contratos e limites](../guides/topology.md).

CSV neutraliza células que poderiam ser interpretadas como fórmulas. Listas e dicionários são serializados como JSON nas células. A exportação JSON mantém os tipos e campos de evidência.

## Validação e fronteiras

Os testes de regressão exercitam pacotes e falhas simuladas, concorrência, cancelamento, coleta parcial, entradas hostis e contratos do controlador Qt. O smoke test carrega QML real e usa `QTest` para cliques e teclas, com fixtures no lugar dos coletores. Também verifica a tela de switches e três tamanhos de janela. Não representa uma homologação de fabricantes.

## Distribuição

`presentation/qt_app.py` resolve recursos a partir do próprio módulo, tanto no código quanto no diretório `_internal` do PyInstaller. O hook de `packaging/windows/hooks/` para QtQml inclui os módulos de QML, modelos, controles Basic, templates e layouts usados pela tela. Navegador embutido, multimídia, 3D e Tkinter ficam fora do executável. Exemplos HTML ficam na documentação; a página Topologia do aplicativo usa renderização nativa em QML. PySide6 Essentials é a única dependência de execução declarada; Shiboken é instalado por ela.

A interface e o ponto de entrada utilizam Qt Quick. Os módulos da antiga interface Tkinter foram removidos, junto com seus scripts e testes exclusivos.

A interface local informa faixa e gateway, mas as sondas seguem o roteamento do sistema operacional. A base OUI é curada e incompleta. SNMP v1/v2c e Telnet são protocolos legados; SNMP v3 e um coletor SSH são evoluções previstas, sem prometer suporte existente.

## Execução e manutenção

Retenção e aging são validados em `domain/history_maintenance.py`. O worker
serializado de `HistoryService` recebe comandos de prévia/manutenção/contexto;
`HistoryStore` define o contrato. O adaptador SQLite verifica esquema e conteúdo,
obtém acesso exclusivo, publica backup validado e executa DELETE transacional
ou VACUUM fora de transação. A revisão combina conteúdo das sessões e conjunto
elegível, impedindo confirmar um lote diferente do revisado. Reservas ficam em
tabela separada. `HistoryController` coordena confirmação e retenção ociosa;
o controlador principal bloqueia inícios durante manutenção e limpa a memória
após reset. A idade usa registros até a coleta selecionada, no mesmo ambiente,
e não muda os estados de cobertura. Ver [contratos](../guides/database-maintenance.md).

`domain/scheduling.py` valida os intervalos locais. `RecurringSchedule`, na
aplicação, controla prazos monotônicos, ocupação, suspensão e conclusão por sessão,
com relógios injetáveis e sem Qt ou I/O. `ScheduleController`, na apresentação,
liga essa política ao timer, confere interfaces de forma assíncrona e descarta
callbacks anteriores à pausa/retomada. O plano imutável fica em memória; mudanças
nos parâmetros o invalidam. Coletas manuais e agendadas compartilham preparação,
início e persistência, sem outro motor ou threads de varredura paralelas. A UI
edita somente o intervalo; ativar é uma ação explícita. Ver [agenda](../guides/scheduling.md).

O comando instalado `ip-scanner-helper` e `python -m ip_scanner_helper` utilizam `cli.main`. O atalho `scripts/dev/executar.cmd` é exclusivo do ambiente de desenvolvimento e utiliza `.venv`. A instalação editável substitui os antigos ajustes manuais de caminho.

`scripts/build/build_windows.py` constrói a distribuição versionada e executa `--self-check` com dados fictícios, a partir de uma pasta diferente das fontes. A versão do executável vem de `pyproject.toml`. O empacotamento só aceita um build cujo hash do executável e das fontes coincide com o registro de validação.

Novos recursos seguem as mesmas dependências: regras no domínio, coordenação na aplicação, persistência ou coleta na infraestrutura e interação na apresentação. Preferências, perfis TCP, tempos, cofre SNMP e controle de taxa já usam essas fronteiras.

Na 2.2.1, `domain/recognition.py` valida e aplica cadastros de nome/categoria,
e `RecognitionController` coordena a edição e o carregamento assíncrono por
ambiente. `OperationsStore` persiste os cadastros em tabela separada dentro
de `operations.db`, com extensão aditiva do schema 1. `ScannerController.devices`
continua contendo observações originais: a identificação manual é aplicada em
uma cópia para tabela, topologia e exportações. O histórico continua capturando
o resultado observado. Um MAC salvo exige ARP atual correspondente; cadastros
sem MAC são associações explícitas por ambiente/IP, sem prova de identidade.

`domain/names.LocalName` transporta nome e protocolo efetivo da resolução
local; o scanner não deduz a origem dos resultados nativos pelo sufixo do nome.
O parser de mDNS/LLMNR valida o PTR contra o IPv4 consultado. LLMNR unicast
usa TCP limitado por prazo. `domain/scan_summary.py` apresenta cobertura e
verificações sugeridas a partir das observações originais, sem diagnosticar
internet, proxy ou impressão e sem converter silêncio em endereço livre.

`ProbeRateLimiter`, na aplicação, coordena admissões espaçadas e canceláveis de coletores. `ScanService` cria uma instância por sessão, compartilhada pelos workers padrão. A política inteira de taxa pertence às opções imutáveis; domínio valida os limites, preferências persistem o valor e QML edita um rascunho. A admissão usa o prazo do IP e antecede a criação do prazo do coletor. Não recebe dados de inventário nem comunidades. O resumo da sessão contabiliza admissões, e a instrumentação por etapa inclui o tempo de espera. Consulte o [alcance e contrato do limite](probe-rate-limit.md).

`SnmpCredential` valida os dados e fornece metadados sem comunidade; sua representação omite o segredo. Os contratos `CredentialVault` e `SecretProtector` ficam na aplicação. `EncryptedCredentialVault` e `WindowsDPAPI`, na infraestrutura, implementam persistência/proteção separadamente e são conectados em `bootstrap.py`. O controlador resolve a seleção uma vez por operação; o QML recebe somente metadados e nunca preenche o campo com um segredo existente. A comunidade continua em memória durante a coleta e é omitida de `repr(ScanOptions)`. `CredentialVaultPane.qml` gerencia operações explícitas do cofre, separadas dos rascunhos de preferências. Consulte [proteção, limites e recuperação](../guides/credential-vault.md).
