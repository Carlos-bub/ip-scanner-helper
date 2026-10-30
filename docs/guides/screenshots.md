# Demonstração da interface

Capturas da interface Qt Quick das fontes atuais, atualizadas em **30/10/2026**. Equipamentos, usuários, ambientes, sessões, compartilhamentos e relações de rede são fictícios. Os cenários usam serviços simulados e bancos temporários, sem consultar a rede ou executar comandos remotos reais.

O modo `--demo` incluído no aplicativo apresenta seis equipamentos em `192.0.2.0/24`. Algumas capturas usam cenários de teste adicionais para demonstrar histórico, permissões e consultas sob demanda. Elas não representam resultados de uma rede real nem uma confirmação de precisão da descoberta.

## Inventário e identificação

A tabela ocupa a área principal. Seleção, busca, filtros e colunas funcionam sem abrir os detalhes.

![Tabela de equipamentos fictícios](../assets/screenshots/desktop-demo.png)

O painel abre por escolha do usuário e separa identidade, serviços, evidências e ações.

![Detalhes de um equipamento](../assets/screenshots/desktop-details.png)

Nome e categoria podem receber um cadastro manual por ambiente, preservando a identificação automática.

![Editor de identificação](../assets/screenshots/desktop-identification.png)

## Topologia integrada

O mapa nativo usa grupos recolhíveis, zoom, arraste e enquadramento. Relações observadas são distintas da organização visual; consulte o [guia da topologia](topology.md).

![Topologia nativa](../assets/screenshots/desktop-topology-native.png)

## Histórico e endereços

Comparações destacam alterações entre coletas compatíveis.

![Comparação de coletas fictícias](../assets/screenshots/desktop-history.png)

O mapa de endereços mostra estados da coleta, sem transformar ausência de resposta em IP livre.

![Mapa de endereços fictícios](../assets/screenshots/desktop-ipam-heatmap.png)

## Configurações

Coleta, credenciais, agenda, dados e aparência ficam na mesma central.

![Central de configurações](../assets/screenshots/desktop-settings-central.png)

Retenção e manutenção possuem ações explícitas. Os caminhos exibidos nesta captura são exemplos; os bancos usados no cenário são temporários.

![Banco e retenção com caminhos de demonstração](../assets/screenshots/desktop-database.png)

## Ferramentas de suporte

Favoritos permitem consultar um conjunto de ativos por ambiente.

![Favoritos fictícios](../assets/screenshots/desktop-favorites.png)

Sessões Windows e compartilhamentos SMB são consultados sob demanda. As contas `EXEMPLO` e a máquina `PC-LAB` abaixo são fictícias.

![Sessões Windows simuladas](../assets/screenshots/desktop-windows-sessions.png)

![Compartilhamentos simulados](../assets/screenshots/desktop-windows-shares.png)

Consulta L2 apresenta vizinhos e informações de portas sem certificar o cabeamento.

![Consulta L2 simulada](../assets/screenshots/desktop-l2.png)

## Aparência e adaptação

Tema escuro e janela compacta usam os mesmos componentes e ações.

![Tema escuro](../assets/screenshots/desktop-navigation-dark.png)

![Janela compacta](../assets/screenshots/desktop-compact.png)

## Outras capturas

- [Perfis TCP](../assets/screenshots/desktop-port-profiles.png), [limite de consultas](../assets/screenshots/desktop-probe-rate.png) e [tempos por sonda](../assets/screenshots/desktop-probe-timeouts.png).
- [Parâmetros de coleta](../assets/screenshots/desktop-preferences.png), [cofre SNMP](../assets/screenshots/desktop-credential-vault.png) e [agenda](../assets/screenshots/desktop-schedule.png).
- [Tabela MAC de switch](../assets/screenshots/desktop-switch.png), [detalhes na janela compacta](../assets/screenshots/desktop-compact-details.png) e [confirmação de energia remota](../assets/screenshots/desktop-remote-power.png).

## Reproduzir

Na raiz do repositório, com o pacote instalado e uma sessão gráfica disponível:

```powershell
.venv\Scripts\python.exe -B scripts/docs/capture_desktop.py
```

O comando executa dez cenários, verifica suas interações e grava 23 imagens em `docs/assets/screenshots/`. Ele não gera um executável. Para atualizar apenas algumas telas:

```powershell
.venv\Scripts\python.exe -B scripts/docs/capture_desktop.py inventory navigation
```

Os cenários disponíveis são `inventory`, `navigation`, `identification`, `windows`, `history`, `database`, `collection`, `credentials`, `schedule` e `l2`. Dados embarcados e arquivos exportados estão em [demonstrações](../demos/README.md).
