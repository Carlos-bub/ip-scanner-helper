# Banco de dados, retenção e idade das observações

Na versão 2.1.2, **Configurações → Dados e arquivos** reúne caminho do banco,
contagem de coletas/reservas, uso do limite de 256 MiB, abrir pasta,
backup/restauração, retenção, VACUUM e limpeza confirmada do inventário.
O banco permanece em `%LOCALAPPDATA%\IPScannerHelper\inventory.db`.

![Manutenção com um banco temporário fictício](desktop-database.png)

## Retenção das coletas

O padrão é **Sem expurgo automático**. Escolher 30, 60, 90, 180 ou 365 dias e
**Salvar preferências** autoriza a retenção automática com esse prazo. Cancelar
o rascunho não ativa a política. O aplicativo verifica após o primeiro minuto
da execução e depois a cada 24 horas, quando estiver ocioso. O prazo usa a data
de encerramento e o relógio do computador, com fuso horário; uma coleta só é
removida quando está estritamente além do limite.

São protegidas sessões sem encerramento registrado, reservas e tags manuais.
Antes de qualquer exclusão, a aplicação cria e valida um backup completo. Se
não houver espaço, o backup falhar ou o banco estiver bloqueado, a operação
não prossegue. Nenhuma coleta elegível significa nenhuma exclusão ou novo backup.

**Revisar expurgo** apresenta a quantidade antes da confirmação. Alterações no
banco ou na quantidade elegível entre a prévia e a confirmação invalidam essa
prévia. Revise novamente para continuar. A exclusão usa transação SQLite; uma
falha no DELETE reverte o lote.

Os backups `inventory.pre-prune-*.sqlite` ficam na pasta do banco, conservam o
histórico anterior e **não são expurgados automaticamente**. Revise esse espaço
periodicamente e use Backup para guardar cópias em outro local. Excluir coletas
torna suas páginas reutilizáveis; reduzir o arquivo em disco exige VACUUM.

## Idade das observações no IPAM

Escolha destacar registros com 15, 30, 60 ou 90 dias. Em **IPAM e histórico →
Endereços da faixa**, a lista mostra a idade do último registro de presença
conhecido **até a data da coleta selecionada**; o mapa apresenta essa informação
na dica do endereço. O instante de referência é o início da coleta em que o
endereço foi observado, e não uma prova de presença contínua.

A consulta considera somente o mesmo ambiente confirmado e observações de
dispositivos. Reservas não fornecem data de presença, sessões posteriores não
reescrevem a visão passada e ambientes não confirmados não compartilham dados.
A pesquisa está limitada ao histórico ainda retido; após expurgo, um registro
anterior pode deixar de estar disponível.

O indicador **observação antiga** não muda os estados Observado, Parcial,
Sem resposta, Não consultado ou Reservado manualmente. Não libera endereços,
não remove reservas nem confirma disponibilidade em DHCP/IPAM.

## Otimizar e zerar

**Otimizar banco (VACUUM)** cria um backup `inventory.pre-vacuum-*.sqlite` e
compacta o arquivo em um worker, mantendo o conteúdo lógico. Há verificação
conservadora de espaço para backup e arquivos temporários. A operação roda fora
de transação, com acesso exclusivo e prazo cooperativo de execução. O SQLite
descreve a necessidade de espaço temporário e os bloqueios na
[documentação de VACUUM](https://www.sqlite.org/lang_vacuum.html).

**Zerar histórico e reiniciar inventário** exige prévia e confirmação. Cria
`inventory.pre-reset-*.sqlite`, remove as coletas e limpa a tabela em memória.
**Reservas e tags, preferências e cofre são preservados.** Sessões sem
encerramento registrado impedem essa ação, inclusive registros deixados por
encerramento forçado: a aplicação não assume que a sessão de outra instância
terminou. Não há limpeza forçada desses registros nesta versão.

Feche outras instâncias antes da manutenção. Coletas, consultas de switch/L2,
descoberta de interfaces e gravações pendentes impedem o início da manutenção.
Durante a operação, novos inícios manuais/agendados e restauração ficam
bloqueados. Manutenção manual pausa a agenda; o expurgo automático conserva
sua ativação e pode adiar um horário que coincida com a operação.

O fechamento aguarda o worker de persistência; uma operação ativa pode terminar
depois de fechar a janela. Alterar a política não cancela uma transação já aceita.
Para recuperar dados, use **Restaurar backup**, que valida a cópia e mantém um
backup do banco substituído. Backups contêm dados da rede e não são criptografados.

O esquema SQLite permanece 2 e os snapshots, versão 1. O schema de preferências
passa a **7**, com `history_retention_days` e `observation_aging_days`; schemas
1–6 são preservados em backup antes da migração. Demonstração e autoverificação
não executam manutenção no banco pessoal. Regras personalizadas e diagnósticos
avançados pertencem aos próximos incrementos escolhidos pelo usuário.
