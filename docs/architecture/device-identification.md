# Identificação de equipamentos e validação em rede

## Quando aparece “Dispositivo ativo”

O endereço respondeu por ARP, ICMP, TCP ou SNMP, mas as consultas realizadas
não forneceram um nome. Durante a identificação essa linha é provisória; ao
final, confira o estado e as evidências nos detalhes. Uma categoria desconhecida
não significa que o equipamento esteja com defeito.

Firewalls, roteadores e impressoras nem sempre possuem um registro DNS reverso
ou respondem a NetBIOS/LLMNR. O modo Completo acrescenta consultas Web,
certificados e protocolos específicos nos serviços encontrados. Uma impressora
com PJL disponível pode ser reconhecida mesmo sem hostname; a comunidade SNMP
correta pode fornecer `sysName` e `sysDescr` quando o equipamento permite leitura.
Não é possível garantir nome e categoria de todos os equipamentos somente pelo IP.

O proxy HTTP configurado no Windows é ignorado pelas sondas Web para o alvo.
Isso não evita bloqueios de firewall, problemas de rota ou serviços desativados.
DNS usa as configurações do Windows. A interface escolhida descreve o contexto
e sugere a faixa; as rotas do sistema determinam o caminho efetivo das sondas.

Desde a 2.2.1, as respostas PTR locais são conferidas contra o IPv4 solicitado,
LLMNR unicast usa TCP e a origem registra o protocolo que respondeu. O nome não
é completado artificialmente com `.local`. Esse é um caminho de consulta
direcionado ao IP, não uma descoberta multicast completa de toda a rede.
O TCP LLMNR usa TTL IPv4 1 desde a abertura da conexão. TTL de cache zero
continua sendo aceito em uma resposta LLMNR atual; não é tratado como retirada
de nome, como ocorre nos anúncios mDNS de despedida.
Referências: [mDNS, respostas unicast](https://www.rfc-editor.org/rfc/rfc6762.html#section-6.7)
e [LLMNR, consultas unicast](https://www.rfc-editor.org/rfc/rfc4795.html#section-2.4).

## Informar um nome e uma categoria conhecidos

1. Execute uma coleta e selecione o equipamento observado. Informar o ambiente
   na barra de coleta antes da varredura continua sendo o caminho recomendado.
2. Abra **Detalhes → Editar nome e categoria** ou **Renomear / classificar…**
   pelo clique direito. Se a coleta não possui o ambiente selecionado, informe
   **Ambiente dos resultados atuais** no próprio editor e use **Salvar e associar**.
   Isso confirma a rede desses resultados para os apelidos, sem exigir outra
   varredura. Use um nome exclusivo, como `Matriz` ou `Casa`.
3. Informe um nome de exibição e escolha a categoria: Firewall, Roteador,
   Switch, Access Point, Servidor, Estação, Impressora, CFTV, Telefonia IP,
   IoT ou Outro. Deixe o nome vazio ou a categoria em Automática para manter
   o respectivo resultado da coleta.
4. Salve. A tabela, os filtros, a topologia e as exportações passam a usar
   essa identificação, sinalizada como definida pelo usuário. Não é uma
   confirmação automática do hostname ou da função física.
5. **Restaurar automático** remove o cadastro desse IP e volta aos resultados
   observados. As evidências ficam disponíveis na aba Evidências.

![Edição de identificação com dados fictícios](../assets/screenshots/desktop-identification.png)

Os cadastros ficam em `%LOCALAPPDATA%\IPScannerHelper\operations.db`, separados
das coletas históricas. A tabela opcional `device_labels` estende o schema 1
de operações sem alterar Favoritos. Limites: 4.096 cadastros por ambiente,
16.384 no total e banco de até 32 MiB. Retenção, VACUUM e reset do histórico
não removem esses cadastros. O backup de `inventory.db` não os inclui: para
copiá-los, feche o aplicativo e copie também `operations.db`.

O cadastro combina ambiente e IP. Se havia MAC de ARP atual ao salvar, ele
precisa ser reconfirmado nas próximas coletas; mudança de MAC ou somente cache
ARP impede a aplicação do cadastro. Sem MAC atual, a associação é por IP e
precisa ser revisada em caso de DHCP ou troca de equipamento. Nenhuma associação
comprova identidade física. Cadastros não criam dispositivos ativos, não mudam
os snapshots antigos e não criam cabos ou ligações físicas na topologia.

A associação confirmada no editor vale para os apelidos da coleta atual; ela
não reescreve o ambiente capturado ou o histórico. Outra coleta sem ambiente
não herda essa associação automaticamente. Para reutilizar os cadastros nas
próximas varreduras, selecione o mesmo ambiente antes de iniciar. Histórico
continua mostrando as observações originais. Falha ao salvar não muda o ambiente
ativo; trocar seleção/coleta durante o salvamento não associa resultados novos.

## Definir categoria em lote

1. Em Dispositivos, use **Sem categoria** ou os filtros/busca para localizar os
   equipamentos conhecidos. Em painéis estreitos, o mesmo filtro continua no
   menu **Identificação → Categoria não identificada**.
2. Clique em **Selecionar** e marque as caixas dos IPs, ou use **Selecionar
   visíveis**. A ação também está em **Ferramentas da lista → Selecionar para
   definir categoria…**. Somente equipamentos observados podem entrar no lote;
   cadastros de favoritos sem resposta não podem ser selecionados.
3. Clique em **Definir categoria…**. Revise os nomes, os IPs e o ambiente, escolha
   a categoria e aplique. Se a coleta não tinha ambiente confirmado, o formulário
   permite associar explicitamente esses resultados sem uma nova varredura.
4. A tabela indica **Manual** junto à categoria. Nos detalhes, **Evidências →
   Origem da categoria** distingue Manual/Automática e preserva a categoria
   automática para consulta. Tabela, topologia e exportações usam o cadastro
   aplicável; as observações originais e os históricos não são reescritos.

Alterar filtros retira da seleção os itens que ficam ocultos. Trocar ambiente,
coleta ou abrir histórico encerra a seleção e invalida revisões anteriores. A
gravação aguarda o fim da coleta e bloqueia nova coleta, troca de ambiente e
manutenção enquanto está em andamento. O lote é salvo em uma transação: falha
de validação, mudança concorrente do cadastro ou erro de gravação não aplica
somente parte dos selecionados.

O lote altera apenas a categoria e a associação atual; apelidos existentes
permanecem. Se o MAC previamente cadastrado não corresponder ao MAC atual de
ARP, revise o equipamento individualmente. Associações sem MAC atual são por IP
e aparecem no aviso de revisão. **Automática** remove somente a categoria
manual dos selecionados, preservando seus apelidos; o botão individual
**Restaurar automático** continua removendo nome e categoria daquele cadastro.

Este recurso não cria regras de hostname nem aprende padrões de uma empresa.
Todos os equipamentos incluídos são escolhidos explicitamente pelo usuário.

## Conferir o resultado de uma coleta

O botão **Resumo** no rodapé mostra endereços processados, equipamentos que
responderam, nomes ausentes, identificações por título/modelo/certificado e
limitações da execução. A contagem usa o inventário observado completo,
independentemente da busca e dos Favoritos. Equipamentos com coleta limitada
podem também estar entre os que responderam; as contagens não são subtraídas
como se fossem grupos exclusivos. O resumo descreve a coleta automática,
antes dos nomes e categorias cadastrados pelo usuário.

Uma consulta que chegou a 100% não prova cobertura completa da rede. O resumo
não verifica acesso à internet, autenticação do proxy, impressão funcional ou
que um IP sem resposta esteja livre.

## Validação no ambiente de uso

Escolha alguns aparelhos conhecidos: firewall, roteador, impressora e estação.
Registre IP, nome real, categoria esperada, perfil/modo e duração da coleta.
Compare a coleta com esses dados; se existir outra ferramenta de referência,
use a mesma faixa, máquina, horário e condições de acesso. Compare nomes reais
com nomes reais, separando títulos Web, fabricante da placa e modelos.

Para um aparelho sem nome, examine nos detalhes DNS reverso, nome local,
protocolo do nome local e descrição SNMP. Com autorização para consultar esse
alvo, `nslookup <IP>` permite comparar o DNS reverso com o Windows; a linha
“Servidor” identifica o servidor DNS, não o equipamento consultado.
Em Windows com NetBIOS habilitado, `nbtstat -A <IP>` permite uma comparação
adicional. Ausência de resposta não identifica sozinha qual política bloqueou
a consulta. Não é necessário desativar firewall ou proxy para usar o inventário.

Em uma impressora com Web disponível, confira o nome/modelo na página do
próprio equipamento. Para SNMP, use somente a comunidade de leitura fornecida
pelo administrador. Essa comparação ainda precisa ser executada em aparelhos
reais; testes simulados não demonstram precisão nem ganho de velocidade na rede.

O cancelamento de `SendARP` continua cooperativo: a chamada nativa pode
ultrapassar o prazo por IP. Essa limitação e as falhas reais de detecção devem
ser medidas antes de anunciar melhoria de desempenho.
