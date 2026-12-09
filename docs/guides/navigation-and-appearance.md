# Navegação e configurações

A aplicação abre em **Dispositivos**, com a tabela ocupando a área principal e o painel de detalhes fechado. Trocar de página preserva a coleta e a seleção; não inicia uma varredura.

| Página | Finalidade |
| --- | --- |
| Dispositivos | Coletar, filtrar e consultar o inventário atual |
| Topologia | Explorar grupos e relações observadas no mapa nativo |
| Endereços IP | Consultar os estados da faixa, reservas e tags |
| Histórico | Reabrir e comparar coletas compatíveis |
| Configurações | Ajustar coleta, credenciais, agenda, dados e aparência |

![Inventário em tema claro](../assets/screenshots/desktop-demo.png)

## Dispositivos

A abertura reúne um resumo compacto de equipamentos observados, com categoria
e sem categoria. Esses totais representam o inventário atual, independentemente
dos filtros da tabela. A navegação destaca a página selecionada, e os controles
da próxima coleta ficam agrupados em um painel próprio.

A tabela distribui o espaço disponível entre as colunas descritivas e preserva
as larguras ajustadas manualmente. O estado da coleta combina texto, ponto e
fundo discreto; confirmações e coletas incompletas continuam identificáveis
sem depender apenas da cor. A mesma linguagem de controles e superfícies é
aplicada aos temas claro e escuro.

A barra de coleta reúne interface, faixa, **Ambiente**, modo e **Parâmetros**. O ambiente identifica a rede para favoritos, apelidos e histórico. Duas redes com o mesmo CIDR não são associadas automaticamente.

A busca encontra IP, nome, usuário Windows ou serviço. Os filtros separam categorias e registros sem nome, sem MAC ou sem categoria identificada. **Colunas** configura os campos visíveis; **Usar colunas essenciais** restaura IP, nome, categoria e estado da coleta. Arraste a borda dos cabeçalhos para ajustar larguras.

**Sem categoria** oferece acesso direto aos equipamentos ainda não classificados.
Use **Selecionar**, marque os IPs ou **Selecionar visíveis**, e abra **Definir
categoria…** para revisar o ambiente e aplicar a categoria em lote. Os apelidos
são preservados; a categoria definida pelo usuário recebe o indicador **Manual**.
Mudar os filtros retira os itens ocultos da seleção. **Automática**, na revisão,
restaura somente a categoria automática e mantém os apelidos.

Selecionar uma linha preserva a largura da tabela. **Detalhes**, duplo clique ou `Enter` abrem o painel com **Identidade**, **Serviços**, **Evidências** e **Ações**. Nome alternativo e categoria podem ser cadastrados por ambiente. Se a coleta ainda não tiver ambiente, o formulário permite informar um e associar os resultados atuais, sem repetir a varredura. O contexto original do histórico permanece preservado.

![Painel de equipamento sob demanda](../assets/screenshots/desktop-details.png)

O botão direito abre **Ferramentas**, **Copiar**, **Salvar inventário** e **Avançado**, além de favoritos e identificação. Clientes externos dependem dos programas disponíveis no Windows. As ações usam o IP selecionado; desligamento e reinício exigem revisão e confirmação.

Atalhos: `Ctrl+F` direciona a busca, setas navegam na tabela, `Enter` abre detalhes e `Esc` limpa filtros ou fecha o controle aberto.

### Exportação da planilha

Em **Exportar → Planilha CSV · todos os IPs**, a planilha contém uma linha por
endereço da coleta, em ordem numérica. Os equipamentos encontrados mantêm suas
informações; os demais endereços têm apenas `ip` preenchido, com todas as outras
células vazias. A exportação também funciona quando nenhum equipamento respondeu.

Por exemplo, uma coleta de `192.0.2.0/24` gera 254 linhas, de `192.0.2.1` a
`192.0.2.254`, além do cabeçalho. A lista vem da coleta original: filtros, busca,
visualização de favoritos e uma faixa digitada posteriormente não a alteram.
Ao exportar um histórico, são usados os alvos daquela sessão; na varredura de
favoritos, somente os IPs efetivamente incluídos na varredura.

Células vazias significam ausência de informações observadas nessa coleta,
incluindo consultas inconclusivas ou interrompidas; não garantem endereço livre
ou equipamento desligado. JSON e diagramas continuam representando apenas os
equipamentos observados. O CSV usa ponto e vírgula e UTF-8 com BOM para leitura
em planilhas, mantendo a neutralização de fórmulas em textos recebidos da rede.

## Topologia

O mapa é integrado ao aplicativo. Use busca, organização por categoria ou switch, disposição radial/malha, zoom, arraste e **Enquadrar** para explorar o inventário. Grupos recolhíveis reduzem a quantidade de cartões visíveis. Não há paginação.

Selecionar um equipamento permite consultar seus dados e usar **Ver nos dispositivos**. O mapa distingue organização lógica, caminhos FDB e relatos LLDP/CDP; a categoria não cria uma conexão física. A [documentação de topologia](topology.md) explica vínculos e exportações.

![Mapa nativo](../assets/screenshots/desktop-topology-native.png)

## Endereços IP e histórico

Selecione uma coleta salva para consultar endereços em lista ou mapa e editar reservas/tags. Os estados distinguem observado, parcial, sem resposta, não consultado e reservado manualmente. O envelhecimento é informativo; silêncio não libera um IP.

Em **Histórico**, reabra um inventário offline ou compare duas coletas compatíveis. Nome do ambiente e conjunto de alvos limitam as comparações. Veja [histórico e IPAM](history.md).

## Configurações

| Seção | Opções |
| --- | --- |
| Coleta | Parâmetros, portas TCP e tempos por sonda |
| Credenciais | Cadastro e seleção de comunidades SNMP protegidas por DPAPI |
| Agenda | Intervalo e ativação explícita nesta sessão |
| Ambientes | Arquivar, restaurar ou revisar a exclusão de uma rede e seus dados |
| Dados e arquivos | Caminhos locais, backup/restauração, retenção e manutenção |
| Aparência | Tema claro, escuro ou conforme o sistema |

Os parâmetros se aplicam à próxima coleta; a sessão em andamento usa sua configuração capturada no início. **Salvar** valida o rascunho e mantém a página aberta. **Descartar** cancela a edição. Navegar ou fechar com alterações pendentes abre uma confirmação. O cofre possui botões próprios para salvar e excluir credenciais.

**Ambientes** tem ações próprias, aplicadas imediatamente. **Arquivar** retira a
rede da seleção da barra de coleta; **Restaurar** a disponibiliza novamente.
Os registros continuam acessíveis no Histórico, sujeitos à política de retenção
configurada. **Excluir…** apresenta as quantidades de coletas, reservas/tags,
favoritos e identificações; exige digitar o nome exato e mantém backups dos dois
bancos antes de excluir. Os demais ambientes e as credenciais SNMP são preservados.

![Central de configurações](../assets/screenshots/desktop-settings-central.png)

O tema é aplicado ao salvar. Janela, tabela e parâmetros persistem no arquivo de preferências; credenciais e resultados possuem armazenamentos separados. Consulte [preferências e contexto](../architecture/preferences-and-context.md).

![Inventário em tema escuro](../assets/screenshots/desktop-navigation-dark.png)

## Janelas menores

A tabela mantém rolagem e os painéis ajustam a área disponível. Menus extensos permitem rolar; **Colunas** mantém a restauração acessível no rodapé. O painel de equipamento continua opcional.

![Inventário em janela compacta](../assets/screenshots/desktop-compact.png)

Todas as capturas usam dados fictícios. A [galeria](screenshots.md) reúne os demais fluxos e o comando para reproduzi-las.
