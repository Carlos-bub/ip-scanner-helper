# Favoritos e ferramentas Windows

Favoritos e ferramentas de suporte ficam no inventário e no painel opcional de detalhes. As consultas e ações Windows são iniciadas explicitamente pelo usuário.
Não são executadas durante a demonstração nem automaticamente ao descobrir um IP.

## Favoritos

1. No campo **Ambiente** da barra de coleta, informe um nome exclusivo para a rede. Os ambientes
   que já possuem favoritos ficam disponíveis no seletor **Ambientes salvos**.
   A escolha é explícita em cada sessão; não identifica fisicamente a rede.
2. Selecione uma linha e use **Favoritar** nos detalhes ou **Adicionar aos
   favoritos** no menu do botão direito.
3. **Favoritos** filtra a tabela; **Varrer favoritos** inicia uma coleta somente
   para os IPs cadastrados naquele ambiente, com os parâmetros atuais do scanner.

![Favoritos com coluna de usuários](../assets/screenshots/desktop-favorites.png)

IP, nome cadastrado e data ficam em `%LOCALAPPDATA%\IPScannerHelper\operations.db`.
A chave combina ambiente e IPv4: o mesmo IP pode ser cadastrado em redes
distintas. A coleta grava seus alvos exatos no histórico, sem expandir a sub-rede.
Menos alvos reduzem trabalho; não há promessa de conclusão em menos de um segundo.

Favoritos sem observação continuam visíveis nessa visão. Não são contados como
presença confirmada e não recebem um estado de offline comprovado. Observações
de outro ambiente não são reutilizadas. Mudança de IP ou equipamento pode tornar
um cadastro desatualizado; o favorito não comprova identidade física.

Limites: 4.096 favoritos por ambiente, 16.384 no total e arquivo de até 32 MiB.
Gravações transacionais, prazo curto de lock e recusa de bancos desconhecidos.
Retenção, VACUUM e reset do histórico não removem favoritos. O backup/restauro de
`inventory.db` não inclui `operations.db`: feche o aplicativo e copie também esse
arquivo para guardar o cadastro manual.

## Usuários e sessões

No menu **…** da tabela, **Consultar usuários dos resultados filtrados** usa dois
auxiliares simultâneos e orçamento de 60 segundos para o lote. Alvos ainda não
consultados e falhas ficam inconclusivos. A coluna **Usuários observados** é
habilitada e participa da busca: procure, por exemplo, `EXEMPLO\ana.silva`.
Também é possível consultar um equipamento em **Detalhes → Ações → Consultar usuários**.

![Sessões Windows](../assets/screenshots/desktop-windows-sessions.png)

WTS distingue sessões ativas e desconectadas, quando o destino permite consulta.
Se WTS falhar, `NetWkstaUserEnum` é usado como fallback e identificado na origem:
ele também inclui logons de serviço e lote. Esses resultados não comprovam a
pessoa diante do teclado; podem existir várias contas. Falha de autenticação,
firewall ou serviço não é apresentada como ausência de usuário.
[Microsoft: WTS](https://learn.microsoft.com/en-us/windows/win32/api/wtsapi32/nf-wtsapi32-wtsenumeratesessionsw),
[NetWkstaUserEnum](https://learn.microsoft.com/en-us/windows/win32/api/lmwksta/nf-lmwksta-netwkstauserenum).

A consulta usa a autenticação disponível na sessão Windows do aplicativo;
conexões e credenciais já estabelecidas pelo Windows podem influenciar o acesso.
O cofre SNMP não fornece credenciais Windows. O programa não tenta senhas nem
altera as permissões do destino.

Contas, origem e horário ficam na memória da sessão. Uma nova coleta/contexto
invalida o resultado. Esses campos não são salvos nos snapshots SQLite; CSV/JSON
exportados explicitamente incluem as informações presentes no inventário atual.

## Compartilhamentos SMB

Em **Detalhes → Ações → Listar compartilhamentos**, `NetShareEnum`
nível 1 retorna nome, tipo e comentário. O painel mostra pastas de disco, incluindo
administrativos/ocultos identificados; ignora IPC e impressoras. **Abrir pasta** envia
somente um caminho UNC validado, do equipamento consultado, ao Explorer.

![Compartilhamentos](../assets/screenshots/desktop-windows-shares.png)

Enumerar um recurso não demonstra acesso anônimo, leitura ou escrita. Não há
gravação de arquivos nem auditoria de ACL nessa etapa. Listagens sujeitas aos
limites são identificadas como parciais; acesso negado é uma falha de consulta.
[Microsoft: NetShareEnum](https://learn.microsoft.com/en-us/windows/win32/api/lmshare/nf-lmshare-netshareenum).

## Desligamento e reinicialização

Em **Detalhes → Ações → Ações de energia…**, escolha **Desligar…** ou **Reiniciar…**. A confirmação mostra
nome, IP e ambiente, além de mensagem e contagem de 30–600 segundos (padrão 60).
Mudança do destino/contexto invalida a revisão. A ação exige um equipamento
observado na coleta atual e o ambiente correspondente; histórico e interfaces
locais conhecidas não são aceitos como destino de energia remota.

![Confirmação de energia remota](../assets/screenshots/desktop-remote-power.png)

O adaptador chama `InitiateSystemShutdownExW` com motivo planejado e
`bForceAppsClosed=False`. O Windows verifica o direito de desligamento remoto.
Uma resposta positiva significa solicitação aceita, sem confirmar que o destino
desligou/reiniciou. Um Windows que não responde à rede/RPC pode impedir a ação.
[Microsoft: InitiateSystemShutdownExW](https://learn.microsoft.com/en-us/windows/win32/api/winreg/nf-winreg-initiatesystemshutdownexw).

Uma solicitação por vez fica em acompanhamento. **Cancelar se pendente** usa
`AbortSystemShutdownW` no destino capturado, durante a contagem e no mesmo
contexto. Fechar a tela/aplicativo não desfaz uma solicitação já recebida.
Timeout ou interrupção podem deixar o resultado indeterminado; não há repetição
automática de comandos de energia.

## Execução e validação

Cada chamada nativa roda em um auxiliar isolado e oculto, com protocolo JSON por
pipes, limite de resposta e prazo: cinco segundos para consultas, dez para
energia. Cancelamento encerra o auxiliar; o Windows remoto pode já ter recebido
um comando. O auxiliar do build sem console recupera os handles dos pipes, sem
abrir terminal e sem usar comandos de shell montados com dados da rede.

Testes usam interfaces, contas, compartilhamentos e ações fictícios. Homologação
real exige máquinas autorizadas, políticas e firewall conhecidos, variações de
privilégio, múltiplas sessões e comparação com o estado local. Consulte o registro
de [validação 2.2.0](../releases/validation-2.2.0.md). Os testes automatizados não enviam comandos de energia a máquinas reais.
