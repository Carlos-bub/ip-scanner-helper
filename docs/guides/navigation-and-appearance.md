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

A barra de coleta reúne interface, faixa, **Ambiente**, modo e **Parâmetros**. O ambiente identifica a rede para favoritos, apelidos e histórico. Duas redes com o mesmo CIDR não são associadas automaticamente.

A busca encontra IP, nome, usuário Windows ou serviço. Os filtros separam categorias e registros sem nome, sem MAC ou sem categoria identificada. **Colunas** configura os campos visíveis; **Usar colunas essenciais** restaura IP, nome, categoria e estado da coleta. Arraste a borda dos cabeçalhos para ajustar larguras.

Selecionar uma linha preserva a largura da tabela. **Detalhes**, duplo clique ou `Enter` abrem o painel com **Identidade**, **Serviços**, **Evidências** e **Ações**. Nome alternativo e categoria podem ser cadastrados por ambiente. Se a coleta ainda não tiver ambiente, o formulário permite informar um e associar os resultados atuais, sem repetir a varredura. O contexto original do histórico permanece preservado.

![Painel de equipamento sob demanda](../assets/screenshots/desktop-details.png)

O botão direito abre **Ferramentas**, **Copiar**, **Salvar inventário** e **Avançado**, além de favoritos e identificação. Clientes externos dependem dos programas disponíveis no Windows. As ações usam o IP selecionado; desligamento e reinício exigem revisão e confirmação.

Atalhos: `Ctrl+F` direciona a busca, setas navegam na tabela, `Enter` abre detalhes e `Esc` limpa filtros ou fecha o controle aberto.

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
| Dados e arquivos | Caminhos locais, backup/restauração, retenção e manutenção |
| Aparência | Tema claro, escuro ou conforme o sistema |

Os parâmetros se aplicam à próxima coleta; a sessão em andamento usa sua configuração capturada no início. **Salvar** valida o rascunho e mantém a página aberta. **Descartar** cancela a edição. Navegar ou fechar com alterações pendentes abre uma confirmação. O cofre possui botões próprios para salvar e excluir credenciais.

![Central de configurações](../assets/screenshots/desktop-settings-central.png)

O tema é aplicado ao salvar. Janela, tabela e parâmetros persistem no arquivo de preferências; credenciais e resultados possuem armazenamentos separados. Consulte [preferências e contexto](../architecture/preferences-and-context.md).

![Inventário em tema escuro](../assets/screenshots/desktop-navigation-dark.png)

## Janelas menores

A tabela mantém rolagem e os painéis ajustam a área disponível. Menus extensos permitem rolar; **Colunas** mantém a restauração acessível no rodapé. O painel de equipamento continua opcional.

![Inventário em janela compacta](../assets/screenshots/desktop-compact.png)

Todas as capturas usam dados fictícios. A [galeria](screenshots.md) reúne os demais fluxos e o comando para reproduzi-las.
