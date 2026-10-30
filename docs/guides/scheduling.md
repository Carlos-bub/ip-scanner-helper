# Agenda local de varreduras

A [manutenção manual do banco](database-maintenance.md) pausa a agenda.
O expurgo automático preserva sua ativação e impede novos inícios enquanto ocupa
o banco; um horário coincidente pode ser adiado. O schema atual de preferências
é 9; a seção de migração registra a inclusão da agenda no schema 6.

Disponível a partir da 2.1.1, em **Configurações → Agenda**. A agenda funciona
enquanto o aplicativo está aberto e utiliza o motor de coleta e o histórico
existentes. Não é um serviço do Windows nem uma tarefa do Agendador de Tarefas.

## Como usar

1. Em **Dispositivos**, selecione a interface e a faixa. Informe um **Ambiente**
   exclusivo na barra de coleta e escolha a credencial SNMP em **Parâmetros**.
2. Revise modo, portas, concorrência, tempos e limite de sondas.
3. Em **Configurações → Agenda**, escolha 15 minutos, 30 minutos, 1 hora,
   6 horas ou diário (24 horas). O padrão é **Desativado**.
4. Salve as preferências e clique em **Ativar nesta sessão**. Nessa seção,
   salvar mantém a página aberta. Alterações ainda não salvas impedem a ativação.

A primeira coleta aguarda o intervalo inteiro. A próxima é contada a partir
do **término** da anterior: uma coleta de 4 minutos com intervalo de 15 minutos
leva a próxima a começar aproximadamente 19 minutos após o início anterior.
Diário significa intervalo de 24 horas, sem horário fixo de calendário.
O rodapé mostra o estado da agenda e abre sua seção com um clique.

![Agenda com uma faixa fictícia](../assets/screenshots/desktop-schedule.png)

## Regras de execução

| Situação | Comportamento |
| --- | --- |
| Outra varredura, consulta de switch/L2, descoberta de interfaces ou restauração ativa | Adia por um intervalo completo; não cria fila |
| Interface sem o mesmo identificador, nome, endereço, prefixo ou gateway | Pausa e solicita revisão |
| Falha ou mais de 15 segundos na verificação da interface | Pausa; descarta a resposta atrasada |
| Mudança de faixa, ambiente, interface, credencial ou parâmetros de coleta | Pausa; reativar captura a configuração atual |
| Mudança apenas de tema, colunas, filtros ou janela | Preserva a agenda |
| Varredura manual ou carregamento de uma coleta histórica no Inventário | Pausa a agenda |
| Pausar agenda | Descarta o próximo horário; permite concluir a coleta já iniciada |
| Interromper no Inventário | Cancela a coleta e pausa a agenda |
| Fechar e reabrir o aplicativo | Mantém o intervalo preferido e exige nova ativação |

Cada início confere novamente as interfaces locais, sem sondar os alvos nessa
verificação. Também confere os parâmetros e resolve novamente a credencial
selecionada no cofre. Se ela estiver indisponível ou pertencer a outro ambiente,
a agenda pausa; não tenta comunidades alternativas.

Sessões não se sobrepõem. Eventos de conclusão de outras sessões são ignorados.
Resultados usam a mesma persistência SQLite, cobertura e estados conservadores
das coletas manuais. O disparo agendado aparece no estado da execução; o histórico
mantém seu formato atual, sem um novo campo persistido de origem do disparo.

## Suspensão, retomada e contexto

O prazo usa relógio monotônico, observado a cada segundo. Uma pausa do loop
superior a cinco segundos ou divergência superior a cinco segundos entre relógio
civil e monotônico reinicia a espera por um intervalo completo. Isso cobre
suspensão e ajustes de relógio, de maneira conservadora, sem executar horários
perdidos. Uma verificação de interface anterior à retomada é descartada. Se a
coleta já estava em execução, ela continua sujeita ao cancelamento e aos prazos
existentes; sua conclusão inicia o próximo intervalo.

O ambiente é uma declaração do usuário. Conferir adaptador/IP/gateway não prova
identidade física da rede nem fixa a interface de saída: as rotas do Windows
continuam determinando o tráfego. Redes diferentes podem ter dados locais iguais.
Confira o ambiente ao mudar de rede; a homologação com suspensão real e switches
físicos permanece pendente. Os testes locais usam relógio e interfaces simulados.

## Preferências e credenciais

O schema **6** acrescenta apenas `schedule_interval_minutes` às preferências.
Schemas 1–5 continuam legíveis e recebem backup exato antes da primeira gravação
no novo formato. O JSON não armazena ativação, próximo horário, plano de alvos ou
comunidade. A última faixa e a referência de credencial já existentes permanecem
nos campos anteriores. O nome do ambiente continua vazio a cada abertura.

O plano fica somente em memória. Pausar ou fechar libera sua referência; não há
promessa de apagamento criptográfico da memória do processo. Demonstração e
autoverificação não ativam agenda nem acessam configurações pessoais.

Bandeja, inicialização com Windows, alertas de queda e relatórios são próximas
etapas. A agenda não transforma ausência de resposta em dispositivo desligado.
