# Validação da versão 2.4.0 — 03/11/2026

**Estado: validação local concluída; conferência na rede de uso pendente.**

Ambiente local: Windows x64, Python 3.14.6, PySide6 Essentials 6.12.0 e
PyInstaller 6.22.2. A versão 2.3.0 permanece preservada e não contém os ajustes
desta entrega.

## Escopo

- Categorias manuais em lote, com revisão dos IPs/ambiente, preservação de
  apelidos, restauração da categoria automática e indicação Manual na tabela.
- Arquivamento/restauração e exclusão de ambientes, com revisão invalidada por
  mudanças, backups dos dois bancos e transação única de exclusão.
- CSV com todos os alvos consultados, em ordem numérica; endereços sem
  observação têm somente o IP preenchido.
- Distinção entre consultas executadas sem resposta e etapas interrompidas por
  cancelamento, admissão ou orçamento insuficiente.
- Preservação do foco de teclado ao redimensionar os exemplos HTML de topologia.

## Verificação funcional

O runner [scripts/run_smoke.py](../../scripts/run_smoke.py) cobre testes de
lógica, inicialização e 14 cenários gráficos. Todos usam dados fictícios,
serviços simulados e bancos temporários. Os cenários de ambientes e categorias
em lote também fazem parte do CI.

A conferência final passou em todos os 16 itens do runner: **544 testes de
lógica, com 543 aprovados e 1 ignorado**, inicialização e 14 cenários gráficos.
O teste ignorado exige criar um link simbólico, operação não permitida pelo
Windows neste ambiente. Os testes de lógica terminaram em 21,89 segundos;
esse tempo não representa uma medição da varredura de rede.

Na primeira conferência, o teste de submenu dependia do estado anterior do
ponteiro e o mapa HTML perdia o foco durante um redesenho por redimensionamento.
O teste de submenu passou a abrir por clique; o mapa restaura o equipamento
com foco. A regressão verifica que esse equipamento continua visível depois
do redimensionamento.

```powershell
.venv\Scripts\python.exe -B scripts/run_smoke.py
.venv\Scripts\python.exe -B scripts/dev/check_docs.py
.venv\Scripts\python.exe -B scripts/build/build_windows.py
.venv\Scripts\python.exe -B scripts/build/package_release.py
```

Logs e capturas de validação ficam em `build/functionality/`; o manifesto do
aplicativo fica em `build/windows/2.4.0/validated-build.json`. Esses arquivos e
os artefatos de distribuição ficam fora do Git.

## Distribuição

Executável: `dist/portfolio/2.4.0/IP_Scanner_Helper/IP_Scanner_Helper.exe`.
Os metadados Windows registram FileVersion `2.4.0.0` e ProductVersion `2.4.0`.
A autoverificação Qt e o protocolo do auxiliar Windows passaram; o auxiliar
recusou a operação fictícia sem criar arquivos pessoais.

O manifesto formato 2 registra **522 arquivos do aplicativo**. A conferência
de integridade cobre os recursos QML, ícones, demonstração, base OUI, templates
e licenças, comparando os bytes distribuídos com as fontes do build.

Os pacotes são `IP_Scanner_Helper-2.4.0-windows.zip` e
`IP_Scanner_Helper-2.4.0-source.zip`, acompanhados de `SHA256SUMS.txt` em
`dist/portfolio/`. O ZIP de fontes contém **318 arquivos públicos**, incluindo
código, testes, CI, guias e relatórios. A verificação dos ZIPs confere CRC,
caminhos, SHA-256 de cada arquivo e os checksums dos dois pacotes.

Extraia o ZIP Windows inteiro e mantenha `_internal` junto ao executável.
Binários, ZIPs, bancos, logs e planejamento interno não fazem parte do commit;
a publicação no GitHub Releases anexa os artefatos separadamente.

## Acompanhamento do CI

A primeira execução no GitHub Actions expôs duas suposições dos testes: a
comparação exata de um intervalo decimal de 10 ms e o uso da largura solicitada
como se fosse a largura efetiva da janela no runner. O acompanhamento na main
usa relógio simulado com comparação aproximada e aguarda a tabela ocupar a
largura real da janela. São ajustes de testes; os arquivos do aplicativo não
foram alterados e a tag/artefatos 2.4.0 permanecem preservados.

O workflow executa a matriz Python 3.11/3.14 sem cancelar um job quando o outro
falha. Pushes de tags deixam de duplicar a execução já iniciada pela branch.
Os cenários gráficos usam o runner compartilhado, que completa a sequência
e registra cada falha. Navegação usa a largura efetiva da janela; submenus
também são exercitados por teclado, sem depender de temporizadores de hover.

## Conferência na rede de uso

Esta etapa depende do ambiente do usuário e permanece pendente:

1. Comparar firewall, roteador, impressora e estação conhecidos, conferindo
   origem do nome, categoria e avisos de coleta nos detalhes.
2. Exportar uma coleta `/24` e conferir os 254 IPs, sem duplicatas, com células
   vazias nos endereços sem observação. Filtros não alteram o escopo exportado.
3. Definir uma categoria em lote e confirmar a preservação dos apelidos.
   Reabrir o aplicativo e consultar os mesmos equipamentos para verificar o
   cadastro no ambiente correto; conferir o aviso quando a associação for por IP.
4. Usar um ambiente de teste para conferir arquivamento/restauração e, se
   necessário, exclusão com nome exato, backups e preservação dos demais ambientes.

O [guia de identificação](../architecture/device-identification.md) descreve
essas comparações. Os testes automatizados não homologam precisão, desempenho
ou DPI em equipamentos reais. Ausência de resposta não comprova IP livre;
categorias inconclusivas permanecem assim até existir evidência ou cadastro
manual. O pacote não possui assinatura digital.
