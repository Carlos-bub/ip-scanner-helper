# Validação da versão 2.5.0 — 09/12/2026

**Estado: validação local concluída; conferência em rede real permanece pendente.**

Ambiente: Windows x64, Python 3.14.6, PySide6 Essentials 6.12.0 e
PyInstaller 6.22.2. A versão 2.4.0 permanece preservada.

## Escopo

- Navegação com destaque da página ativa, identidade do aplicativo e títulos consistentes.
- Resumo de equipamentos observados, com categoria e sem categoria, independente dos filtros da tabela.
- Controles da próxima coleta agrupados em um painel próprio.
- Distribuição do espaço entre as colunas descritivas, preservando larguras ajustadas manualmente.
- Busca com ícone, estados da coleta acompanhados de texto e cor e orientação para o inventário vazio.
- Temas claro e escuro e composição compacta para janelas baixas.
- Capturas atualizadas com equipamentos fictícios e documentação da aparência.

## Verificação

Os testes usam serviços simulados, dados fictícios e bancos temporários.
Não representam validação de precisão ou desempenho em uma rede real.

```powershell
.venv\Scripts\python.exe -B scripts/run_smoke.py
.venv\Scripts\python.exe -B scripts/dev/check_docs.py
.venv\Scripts\python.exe -B scripts/build/build_windows.py
.venv\Scripts\python.exe -B scripts/build/package_release.py
```

Os **16 itens do runner passaram**: 544 testes, com 543 aprovados e um
ignorado, inicialização e 14 cenários funcionais. O teste ignorado exige
criar um link simbólico, operação não permitida no ambiente local.

Os cenários exercitam cliques, teclado, menus, identificação, operações,
preferências, navegação, cofre, agenda, topologia, L2, histórico, banco,
ambientes e categorias em lote. A interface foi verificada em 960 × 640,
1100 × 720 e 1440 × 900, com temas claro, escuro e conforme o sistema.
O exemplo HTML de topologia foi validado no navegador com até 4.096 registros.

A conferência da documentação verificou 217 links locais, sem links quebrados.
As capturas foram regeneradas a partir dos cenários com dados fictícios.

O build passou na autoverificação Qt Quick, nos recursos e no protocolo do
auxiliar Windows. O auxiliar recusou a operação fictícia sem criar arquivos
pessoais. FileVersion é `2.5.0.0` e ProductVersion é `2.5.0`.

O manifesto de validação em formato 2 cobre **522 arquivos do aplicativo**,
incluindo DLLs, QML, recursos e licenças. O ZIP de fontes contém **319 arquivos
públicos**. O empacotamento confere SHA-256 por arquivo e dos pacotes; a
conferência final também verifica CRC e caminhos dos ZIPs.

Logs e resultados locais ficam em `build/functionality/`; o manifesto fica em
`build/windows/2.5.0/validated-build.json`. Esses artefatos permanecem fora do Git.

## Acompanhamento do CI

A primeira conferência no GitHub Actions expôs duas diferenças do runner:
o arquivo `DevToolsActivePort` do Edge podia existir ainda bloqueado para
leitura, e o botão L2 podia estar fora da área visível da rolagem do inspetor.
O teste do navegador aguarda conteúdo legível e uma porta válida dentro do
prazo de inicialização; erros de arquivo inesperados continuam interrompendo
a validação. O cenário L2 revela o controle e confere seus limites antes
de enviar o clique real. Esses ajustes alteram apenas os testes.

## Distribuição

O executável fica em
`dist/portfolio/2.5.0/IP_Scanner_Helper/IP_Scanner_Helper.exe`.
Extraia e distribua a pasta completa, incluindo `_internal/`.

Os anexos da release são `IP_Scanner_Helper-2.5.0-windows.zip`,
`IP_Scanner_Helper-2.5.0-source.zip` e `SHA256SUMS.txt`.
Os pacotes e logs locais permanecem fora do Git.

As versões anteriores permanecem preservadas. A release não altera o esquema
dos bancos ou as regras de descoberta. O aplicativo não possui assinatura digital.
