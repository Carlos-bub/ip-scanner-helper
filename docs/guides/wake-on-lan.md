# Wake-on-LAN

Selecione a interface em Inventário, escolha o equipamento e abra seus detalhes.
O botão Wake-on-LAN aparece para estações/servidores com MAC e também para
equipamentos com SMB/RDP observado, mesmo quando a categoria é inconclusiva.
Essa disponibilidade é uma opção de operação; não comprova suporte a WoL.

A ação confere novamente as interfaces locais antes de enviar. Mudanças de
adaptador, endereço, prefixo ou seleção durante essa conferência interrompem a
ação. A conferência e o envio executam fora da thread gráfica; cliques repetidos
ficam bloqueados durante a operação.

O socket usa o endereço IPv4 de origem da interface selecionada, porta de origem
automática, e o broadcast calculado pelo prefixo real. Envia o pacote mágico
de 102 bytes nas portas UDP 9 e 7. Exemplos:

| Interface | Destino | Broadcast usado |
| --- | --- | --- |
| `10.12.4.7/16` | `10.12.9.10` | `10.12.255.255` |
| `192.0.2.10/23` | `192.0.3.22` | `192.0.3.255` |
| `192.0.2.10/25` | `192.0.2.22` | `192.0.2.127` |

Não há fallback para broadcast global ou cálculo presumindo `/24`. Endereços
fora da sub-rede, de rede/broadcast, multicast, loopback, o próprio endereço de
origem e interfaces sem broadcast (`/31`, `/32`) são recusados antes do socket.
MAC nulo, broadcast ou multicast também é recusado. Falha de bind não tenta
outra origem. Ao menos uma das portas precisa aceitar o envio local para haver
mensagem de sucesso; isso não confirma entrega nem que o equipamento ligou.

O destino precisa estar na rede local selecionada. Esta implementação não
configura roteadores, encaminhamento entre VLANs ou WoL pela internet. BIOS/UEFI,
adaptador do destino, estado de energia, drivers e políticas de rede precisam
permitir WoL. A escolha do caminho físico continua sujeita ao roteamento do
Windows; a vinculação usa o endereço local, não uma captura de pacotes por NIC.

Histórico antigo pode conter um IP/MAC que já mudou de proprietário. Confira a
identidade e o ambiente antes de acionar o equipamento. A conferência da interface
não identifica fisicamente a LAN nem reconfirma o MAC remoto.

Os testes automatizados substituem os sockets e usam interfaces fictícias.
Homologação real ainda requer verificar o endereço de origem e o broadcast em
um laboratório com dois adaptadores e ao menos uma máscara diferente de `/24`.
Confira também destino desligado, mudança de adaptador e bloqueio de broadcast.

Referências da implementação: [socket.bind](https://docs.python.org/3/library/socket.html#socket.socket.bind)
e [cálculo de broadcast IPv4](https://docs.python.org/3/library/ipaddress.html#ipaddress.IPv4Network.broadcast_address).
