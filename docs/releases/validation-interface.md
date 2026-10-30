# Validação das fontes — 30/10/2026

Ambiente: Windows, Python 3.14 e PySide6 Essentials 6.12. A suíte possui **454 testes de lógica aprovados** e **13 verificações funcionais aprovadas**. As capturas da documentação usam a interface atual com dados fictícios; os cenários são descritos na [galeria](../guides/screenshots.md).

Este registro se refere às fontes. O executável 2.2.1 distribuído anteriormente possui a interface anterior; uma nova distribuição ainda precisa ser gerada e validada.

## Cobertura funcional

| Cenário | Comportamento verificado |
| --- | --- |
| Inicialização | CLI, autoverificação, QML, logo e ícone Windows |
| Dispositivos | Seleção, detalhes opcionais, filtros, teclado, coleta progressiva e cancelamento |
| Menus | Temas claro/escuro, contraste, submenus, destino selecionado e ações simuladas |
| Identificação | Nome/categoria por ambiente, associação após a coleta, SQLite e restauração automática |
| Operações | Favoritos, alvos exatos, sessões Windows, SMB e confirmação/cancelamento de energia |
| Preferências | Rascunhos, validação, perfis TCP, tempos e configuração imutável da coleta ativa |
| Navegação | Cinco páginas, seleção preservada, temas e topologia nativa com até 4.096 nós |
| Cofre | Credenciais sintéticas, edição, seleção e exclusão confirmada |
| Agenda | Intervalo, ativação explícita, execução simulada e pausa |
| Exemplos HTML | Árvore/malha, zoom, busca, teclado e nomes hostis, até 4.096 dispositivos |
| L2 | Resultados LLDP/CDP/VLAN sintéticos, cobertura parcial e cancelamento |
| Histórico/IPAM | Comparação, mapa/lista, reservas, tags, backup/restauração e abertura offline |
| Banco | Retenção, prévia, confirmação, VACUUM e reset com reservas preservadas |

Os fluxos Qt exercitam janelas de 960×640, 1100×720 e 1440×900 conforme o cenário e verificam avisos QML. O menu Colunas é percorrido por inteiro, inclusive durante redimensionamento; lista, restauração e fechamento precisam permanecer acessíveis. Menus são verificados nos dois temas, incluindo contraste mínimo de 4,5:1 nos estados testados.

A topologia permanece sem paginação. Os exemplos HTML são artefatos da documentação, separados do mapa nativo do aplicativo.

## Persistência e isolamento

A migração de preferências 8→9 preserva o backup exato e as escolhas existentes de colunas/larguras. Nome e categoria manuais são associados ao ambiente e à coleta capturada, sem modificar snapshots históricos. Falha de gravação ou troca de coleta durante uma tarefa não associa os resultados novos.

Os testes de estrutura verificam links locais, exclusão de planejamento privado do pacote de fonte, inclusão de documentação pública e execução da ajuda de build fora da raiz.

## Reproduzir

```powershell
.venv\Scripts\python.exe -B scripts/run_smoke.py
.venv\Scripts\python.exe scripts/dev/check_docs.py
```

Logs por cenário e `results.json` ficam em `build/functionality/`. Para um subconjunto, informe os nomes ao runner, por exemplo `operations history menus`. O comando de teste não gera um executável.

As capturas podem ser atualizadas com `python -B scripts/docs/capture_desktop.py`; esse processo repete dez cenários Qt com fixtures e grava as imagens públicas.

## Limites

Equipamentos e serviços Windows são simulados; bancos e credenciais de teste são temporários. Nenhum desligamento, reinício ou varredura é enviado a equipamentos reais. Os resultados validam os cenários automatizados, sem comprovar precisão de nomes/categorias, conectividade ou desempenho em rede corporativa. Homologação em rede autorizada, escala de DPI do Windows e validação do próximo executável permanecem pendentes.
