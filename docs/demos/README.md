# Demonstrações com dados fictícios

| Arquivo | Finalidade |
| --- | --- |
| [Inventário CSV](demo-inventory.csv) | Exemplo tabular |
| [Inventário JSON](demo-inventory.json) | Exemplo com os campos da coleta |
| [Diagrama Draw.io](demo-topology.drawio) | Diagrama editável |
| [Diagrama XML](demo-topology.xml) | Alternativa XML para Diagrams.net |
| [Diagrama Graphviz](demo-topology.dot) | Grafo DOT editável |
| [Mapa HTML](demo-topology.html) | Exemplo offline da documentação |
| [Árvore HTML](demo-topology-tree.html) | Exemplo de hierarquia fictícia |

Os arquivos HTML são exemplos da documentação. O aplicativo usa somente a
topologia nativa e não oferece uma segunda página no navegador.

Nomes, funções, medições e relações são fictícios. As categorias declaradas
nos exemplos não são resultados de descoberta em uma rede real. Hipóteses de
sistema operacional por TTL mantêm baixa confiança e não identificam fabricante.

Para regenerar os sete exemplos a partir dos dados embarcados:

```powershell
.venv\Scripts\python.exe scripts/docs/export_demo.py
```

O comando grava nesta pasta e não consulta equipamentos reais. Veja os
[critérios de interpretação dos vínculos](../guides/topology.md).
