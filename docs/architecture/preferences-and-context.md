# Preferências e contexto de rede

O schema atual é **9**, com IP, nome, categoria e estado da coleta como colunas
padrão. Layouts existentes são preservados; **Colunas → Usar colunas essenciais**
restaura essa seleção. A migração cria backup do arquivo anterior. Veja a
[validação funcional](../releases/validation-interface.md).

As preferências ficam em `%LOCALAPPDATA%\IPScannerHelper\settings.json`. Desde a versão 2.0.6, além da base entregue na 2.0.5, incluem perfil TCP, perfis personalizados e tempos por sonda/lote. O aplicativo lembra tamanho/posição e maximização da janela, colunas visíveis e larguras, ordenação, última faixa, referência da interface, modo de consulta, concorrência e limite por IP. IP e nome permanecem visíveis. As larguras pertencem às chaves das colunas e sobrevivem à ocultação dos campos.

## Persistência

O arquivo das fontes atuais possui `schema_version: 9` e um objeto `preferences` com campos permitidos explicitamente. Schemas 1–8 são carregados com os novos campos nos valores padrão e recebem backup exato antes da migração na gravação. A 2.1.1 acrescenta `schedule_interval_minutes`, padrão 0, sem persistir ativação ou próximo horário. A 2.1.2 acrescenta `history_retention_days` (0, desativada) e `observation_aging_days` (15, informativo); veja [retenção e manutenção](../guides/database-maintenance.md). O campo `credential_id` referencia uma comunidade no [cofre protegido](../guides/credential-vault.md); o segredo permanece separado. Credenciais SNMP/Telnet, resultados, nomes de dispositivos e ambiente não são persistidos no JSON de preferências. O caminho é resolvido na composição; o armazenamento recebe um caminho explícito e não faz I/O no construtor. `--demo` e `--self-check` não carregam nem gravam preferências/cofre pessoais.

As escritas usam arquivo temporário no mesmo diretório, `flush`, `fsync` e substituição atômica. A leitura tem limite de 512 KiB e valida tipos, limites, valores finitos e colunas conhecidas. Campos desconhecidos da versão atual são ignorados; campos reconhecidos ausentes usam padrões. Um arquivo inválido é preservado como `settings.invalid-<data>-<identificador>.json` antes de retornar aos padrões. Se não for possível preservá-lo, o aplicativo não o sobrescreve.

Uma versão de schema desconhecida permanece intacta e o armazenamento fica somente para leitura. Antes de salvar, o schema em disco é conferido novamente. Falhas são registradas e apresentadas na interface, sem impedir a varredura. Não há sincronização de preferências entre instâncias: quando duas instâncias gravam um schema compatível, prevalece a última gravação.

Para restaurar os padrões manualmente, feche o aplicativo e renomeie o `settings.json`; a próxima abertura usa os valores padrão. Mantenha o arquivo anterior para recuperação. Builds anteriores que não suportem o schema devem preservá-lo; as versões anteriores à implementação não o utilizam.

## Interface e sessão ativa

A central em **Configurações** trabalha com rascunho: Descartar cancela a edição e Salvar valida os campos. Os controles de coleta também atualizam os valores para a próxima execução. Uma sessão já iniciada conserva seu `ScanOptions`, seus prazos e seu contexto, mesmo que o usuário salve novas preferências durante a coleta.

O adaptador lembrado é procurado por identificador; quando não existe identificador, usa-se o nome. Se o adaptador não estiver disponível, a seleção fica vazia. A descoberta não substitui a faixa manual/restaurada por uma rede arbitrária. Selecionar explicitamente uma interface continua sugerindo sua rede. A posição da janela é ajustada à área útil dos monitores presentes; coordenadas negativas válidas são mantidas. Maximizar conserva o último retângulo normal.

## Identidade da rede

Cada coleta recebe um `NetworkContext` imutável. Os metadados incluem expressão e hash dos alvos efetivos, contagem, interface/endereço/prefixo/gateway conhecidos, identificador de sessão e ambiente opcional. Uma interface escolhida descreve o contexto declarado: as sondas continuam usando as rotas do Windows, sem fixar o tráfego àquele adaptador.

Sem ambiente explícito, `comparison_scope` é exclusivo da sessão. A mesma faixa ou o mesmo adaptador não estabelece que duas coletas ocorreram na mesma rede física. Para declarar o ambiente, informe um nome exclusivo no campo Ambiente da barra de coleta, como `Matriz — escritório`. O nome é normalizado em Unicode NFC e convertido em identificador estável; maiúsculas/minúsculas e espaços internos são significativos. Reutilize exatamente o nome apenas quando quiser declarar o mesmo ambiente. O campo começa vazio a cada abertura.

Quando o ambiente foi informado, o escopo combina seu identificador com o hash dos alvos. Dois ambientes com o mesmo CIDR permanecem distintos. Esses metadados isolam as sessões no [histórico SQLite](../guides/history.md) e permitem comparar coletas compatíveis. `ScanService.context` e o evento `finished` devolvem cópias defensivas. Alterar a interface após a coleta não reclassifica os resultados ou o gateway usado no mapa. CSV e JSON continuam no formato existente de lista de dispositivos, sem introduzir metadados de sessão no nível de cada equipamento.

## Recursos relacionados

Perfis TCP e tempos por sonda estão entregues na 2.0.6, e o cofre SNMP protegido, na 2.0.7. A 2.0.8 entrega o [controle de sondas iniciadas por segundo](probe-rate-limit.md), com taxa padrão desativada e captura por sessão. Mapa e histórico já estão disponíveis. A 2.1.0 entrega a [central com temas e navegação](../guides/navigation-and-appearance.md), incluindo tema claro/escuro/sistema no campo `theme`. Navegar ou fechar com alterações solicita salvar/descartar. A 2.1.1 acrescenta a [agenda local](../guides/scheduling.md), com confirmação de ambiente e interface e ativação por sessão. Vinculação automática de ambientes, bandeja e notificações continuam pendentes.
