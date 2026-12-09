# IP Scanner Helper

Scanner IPv4 para Windows com inventário de equipamentos, topologia interativa e histórico local. Desenvolvido em Python e PySide6 / Qt Quick, com a tabela de IPs como área principal e detalhes sob demanda.

![Inventário com equipamentos fictícios](docs/assets/screenshots/desktop-demo.png)

## Demonstração

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e .
.venv\Scripts\python.exe -m ip_scanner_helper --demo
```

Requisitos: Windows 10/11 x64 e Python 3.11 ou superior. O modo `--demo` usa seis equipamentos fictícios em `192.0.2.0/24`, sem descobrir interfaces, consultar a rede ou acessar preferências pessoais. As ações de rede ficam desabilitadas.

A versão **2.5.0** renova a composição visual do aplicativo, com resumo do inventário, controles de coleta agrupados e estados destacados na tabela. As capturas mostram a interface com dados fictícios. Os pacotes Windows e de fontes ficam em `dist/portfolio/`, fora do Git; veja o [relatório de validação](docs/releases/validation-2.5.0.md).

## Recursos

- **Inventário:** busca por IP, nome, usuário ou serviço; filtros, colunas configuráveis, favoritos e exportação CSV/JSON.
- **Identificação:** nomes e categorias acompanhados de origem e evidências; edição manual por ambiente e categorias em lote, preservando apelidos e observações originais.
- **Topologia nativa:** agrupamentos recolhíveis, busca, zoom, arraste e enquadramento; exportação de diagramas Draw.io e Graphviz.
- **Switches:** tabelas MAC, interfaces, vizinhos LLDP/CDP e evidências de VLAN consultados sob demanda.
- **Histórico e IPAM:** snapshots SQLite, comparação de coletas, mapa de endereços, reservas e tags; arquivamento de ambientes e exclusão com revisão e backups.
- **Operações Windows:** consulta opcional de sessões e compartilhamentos SMB, Wake-on-LAN e revisão/confirmação de desligamento ou reinício remoto.
- **Configurações:** perfis TCP, tempos por sonda, limite de consultas, agenda local, cofre SNMP protegido por DPAPI e manutenção do banco.
- **Coleta progressiva:** publicação de presença antes de terminar a identificação, cancelamento e sinalização explícita de resultados incompletos.

## Interface

A navegação reúne **Dispositivos**, **Topologia**, **Endereços IP**, **Histórico** e **Configurações**. Selecionar uma linha mantém a tabela aberta; **Detalhes**, duplo clique ou `Enter` abrem o painel do equipamento.

![Topologia nativa com dados fictícios](docs/assets/screenshots/desktop-topology-native.png)

Veja a [galeria de demonstração](docs/guides/screenshots.md), o [guia de navegação](docs/guides/navigation-and-appearance.md) e os [critérios de leitura da topologia](docs/guides/topology.md).

## Executar uma coleta

```powershell
.venv\Scripts\python.exe -m ip_scanner_helper
```

1. Selecione a interface ou informe um IP, faixa ou CIDR, com até 4.096 alvos.
2. Informe um **Ambiente** para associar cadastros e comparar coletas dessa rede.
3. Escolha **Rápido** ou **Completo** e revise **Parâmetros** quando necessário.
4. Clique em **Varrer rede**. Nome, serviços e categoria são atualizados na própria linha conforme a identificação avança.

O clique direito reúne ferramentas de acesso, cópia, favoritos, identificação e consultas avançadas. As configurações de coleta ficam em **Configurações → Coleta**. A agenda funciona com o aplicativo aberto e exige ativação por sessão; consulte o [guia da agenda](docs/guides/scheduling.md).

## Como interpretar os resultados

O inventário confirma respostas observadas durante a coleta. Um registro no cache ARP, uma porta aberta ou o fabricante da placa de rede não bastam para identificar a função do equipamento. Firewall, proxy, permissões e protocolos desativados podem limitar nomes e categorias.

A origem do nome e a evidência da categoria ficam nos detalhes. Um apelido manual é identificado como cadastro do ambiente. Ausência de resposta não confirma equipamento offline nem IP livre. Caminhos FDB e relatos LLDP/CDP preservam suas origens e não certificam cabeamento direto.

A interface selecionada sugere a faixa e o gateway; as rotas do Windows determinam o caminho efetivo das sondas. Chamadas nativas como `SendARP` podem ultrapassar o orçamento cooperativo antes de retornar. SNMPv3, inventário IPv6 e regras personalizadas de reconhecimento ainda não estão disponíveis. Veja [identificação e validação em rede](docs/architecture/device-identification.md).

## Desenvolvimento

```powershell
.venv\Scripts\python.exe -B scripts/run_smoke.py
.venv\Scripts\python.exe scripts/dev/check_docs.py
```

Os testes usam serviços simulados e bancos temporários. Os cenários gráficos exercitam a interface Qt real; os resultados não comprovam precisão ou desempenho em uma rede corporativa. O runner não gera executáveis. Veja [contribuição](CONTRIBUTING.md), [arquitetura](docs/architecture/architecture.md) e [estrutura do repositório](docs/architecture/repository-layout.md).

Para regenerar as capturas com dados fictícios:

```powershell
.venv\Scripts\python.exe -B scripts/docs/capture_desktop.py
```

## Distribuição Windows

```powershell
.venv\Scripts\python.exe -m pip install -e ".[build]"
.venv\Scripts\python.exe scripts/build/build_windows.py
.venv\Scripts\python.exe scripts/build/package_release.py
```

A versão vem de `pyproject.toml`. Distribua a pasta inteira do aplicativo, incluindo `_internal`. Os ZIPs e checksums ficam em `dist/portfolio/`, fora do versionamento. O empacotamento confere todos os arquivos do aplicativo contra o manifesto validado, incluindo DLLs, QML, recursos e licenças. Logs, bancos, credenciais, capturas de rede, temporários e estudos internos ficam fora das distribuições. Veja o [contrato de distribuição](docs/guides/distribution.md).

O CSV inclui todos os IPs consultados, em ordem numérica. Endereços sem observação ficam somente com o IP preenchido; filtros da tabela não reduzem a planilha.

## Dados locais

Preferências, histórico, cadastros e logs ficam em `%LOCALAPPDATA%\IPScannerHelper\`. O histórico usa `inventory.db`; favoritos e identificações manuais usam `operations.db`. Backups do histórico não incluem esses cadastros nem o cofre. Consulte [persistência e contexto](docs/architecture/preferences-and-context.md) e [manutenção do banco](docs/guides/database-maintenance.md).

[Documentação completa](docs/README.md) · [Histórico de alterações](CHANGELOG.md) · [Licença MIT](LICENSE) · [Avisos e licenças de terceiros](THIRD_PARTY_NOTICES.md)
