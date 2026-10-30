# Topologia e diagramas

A página **Topologia** apresenta o mapa integrado ao aplicativo. Ela usa o inventário atual e mantém seleção, navegação e consultas no mesmo ambiente Qt Quick.

![Topologia nativa com inventário fictício](../assets/screenshots/desktop-topology-native.png)

## Explorar o mapa

- Use **Por categoria** ou **Por switch** para organizar os equipamentos. As disposições radial e malha permitem outras leituras do mesmo inventário.
- Clique em grupos para expandir ou recolher seus dispositivos. Não há paginação.
- A busca e o filtro de categoria ajudam a localizar equipamentos sem percorrer toda a rede.
- Arraste a área do mapa para mover a visualização; use a roda do mouse ou os botões de zoom para aproximar e afastar.
- **Enquadrar** ajusta a geometria visível ao espaço disponível.
- Selecione um equipamento para consultar seus dados; **Ver nos dispositivos** abre seus detalhes na tabela.

Grupos começam recolhidos para reduzir a quantidade de cartões. A busca revela correspondências e preserva o contexto dos grupos. Ao enquadrar muitos dispositivos, o texto fica menor; aproxime o grupo desejado para ler os rótulos. O canvas acompanha o tamanho da janela e só desenha cartões visíveis. Não incorpora navegador nem depende de WebEngine.

## Interpretar as relações

| Representação | Significado |
| --- | --- |
| Agrupamento lógico | Organização por categoria ou observador; não confirma ligação física |
| Verde tracejado | Caminho em tabela FDB: o switch aprendeu um MAC naquela porta |
| Azul pontilhado | Vizinho reportado por LLDP/CDP, com origem e situação da correlação |
| Gateway | Referência capturada da interface; não cria ligações automáticas |

Uma entrada FDB pode apontar para equipamentos atrás de outros switches. Múltiplos caminhos para o mesmo IP são preservados, sem escolher um pai físico. Observadores fora do inventário aparecem como referências explícitas. Equipamentos sem associação registrada não recebem cabos inventados.

Relatos LLDP/CDP e informações de VLAN são obtidos sob demanda; veja [vizinhos e VLANs](l2-discovery.md). Categoria, endereço IP e fabricante não comprovam a topologia física. Latência ausente permanece não medida e não recebe indicação de serviço saudável.

Os estados representam a coleta selecionada, não monitoramento contínuo. Silêncio, cancelamento e tempo esgotado não comprovam estado offline. A origem, a data e a parcialidade das observações permanecem nos detalhes e nas exportações.

## Exportação editável

O menu **Exportar** oferece:

- **Draw.io / Diagrams.net (`.drawio` ou `.xml`):** XML não comprimido, agrupamentos recolhíveis e páginas de categorias e caminhos/vizinhos. Um IP pode ter referências em mais de um grupo para preservar múltiplos caminhos.
- **Graphviz (`.dot`):** nós únicos por IP, clusters de categoria e relações FDB/LLDP/CDP, incluindo observadores externos e caminhos paralelos.

Os diagramas usam o inventário completo, independentemente dos filtros da tabela ou do zoom. Origem, instante, portas e tipo de relação acompanham as evidências; `direct_link_confirmed=false` evita apresentar um caminho como cabo certificado. A posição visual do aplicativo não é transportada para o editor de diagramas.

Exemplos fictícios: [Draw.io](../demos/demo-topology.drawio), [XML](../demos/demo-topology.xml) e [DOT](../demos/demo-topology.dot). A validação automatizada verifica estrutura, referências, escape e cobertura; importação manual nos editores e renderização pelo executável Graphviz ainda não foram homologadas neste ambiente.

## Exemplos offline da documentação

Os arquivos [mapa HTML](../demos/demo-topology.html) e [árvore HTML](../demos/demo-topology-tree.html) são demonstrações autocontidas para abrir localmente no navegador. Eles não consultam a rede e não são páginas do aplicativo atual.

A árvore de exemplo usa 129 equipamentos fictícios, com relações e estados declarados em `resources/demo_topology.json`: gateway, dois servidores, seis switches e 120 dispositivos finais. Essa hierarquia é exclusiva do exemplo; não ensina o coletor a presumir conexões em redes reais. O exemplo oferece foco no switch, próximo/anterior, visão geral e dispositivos em lista com rolagem.

As imagens de [visão geral](../assets/topology/topology-overview.png) e [foco em switch](../assets/topology/topology-switch-focus.png) registram esses exemplos HTML. Para regenerar os arquivos, use `python scripts/docs/export_demo.py`.

## Implementação e validação

`domain/topology.py` define nós, grupos e relações sem posições. `topology-layout.js` calcula a geometria compartilhada; a interface nativa desenha o mapa em QML. Exportações ficam na infraestrutura e não dependem da janela aberta.

O HTML usa recursos locais, JSON escapado e inserção de texto por `textContent`. XML e DOT escapam os dados coletados; segredos não fazem parte do modelo exportado.

Os testes incluem inventários vazios, grupos desiguais e até 4.096 dispositivos. Isso verifica os cenários automatizados, sem estabelecer uma meta de desempenho para todas as máquinas. Veja a [validação atual](../releases/validation-interface.md) e a [validação dos exemplos de topologia](../releases/validation-2.0.9.md).
