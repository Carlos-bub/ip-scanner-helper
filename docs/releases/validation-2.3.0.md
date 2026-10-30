# Preparação da versão 2.3.0 — 30/10/2026

**Estado: fontes preparadas; build e distribuição Windows pendentes.**

Ambiente local: Windows, Python 3.14.6 e PySide6 Essentials 6.12.
A suíte executou **486 testes de lógica: 485 aprovados e 1 ignorado**.
A inicialização e autoverificação da interface Qt também passaram, sem gerar
uma distribuição do aplicativo.

## Distribuição

O [contrato de distribuição](../guides/distribution.md) define os conteúdos
públicos, os filtros e a validação dos pacotes. A preparação inclui:

- Licença MIT autoral, metadados SPDX e inclusão do texto no pacote Windows.
- Filtros comuns para configurações pessoais, bancos/cofres, logs, capturas de
  rede, arquivos temporários, caches e conteúdo local de desenvolvimento.
- Lista explícita de raízes e formatos do ZIP de fontes, preservando
  `scripts/build/`, documentação, exemplos e relatórios de versões.
- Manifesto formato 2, com SHA-256 de todos os arquivos do aplicativo e
  recusa de alterações, adições ou remoções após a validação.
- Conferência dos recursos externos contra as fontes: QML, ícones, JSONs,
  templates, licença autoral e avisos/licenças de terceiros.
- Hashes de todas as fontes selecionadas e dos bytes escritos nos ZIPs,
  incluindo documentação, testes e CI.
- Geração temporária, restauração dos pacotes anteriores em falhas de
  substituição e preservação das cópias se a recuperação também falhar.

## Testes do empacotamento

[31 testes específicos](../../tests/test_release_packaging.py) exercitam o
contrato com executáveis e arquivos fictícios. Foram 30 aprovados e 1 ignorado:
o Windows não permitiu criar o link simbólico usado nesse cenário. O código
recusa links/junctions, mas esse teste de criação de link não foi executado.

Os cenários cobrem mutações no executável, DLLs, QML, licenças e instruções;
inclusão/remoção de arquivos; relatórios antigos, inválidos ou excessivamente
aninhados; alteração transitória de fontes durante a escrita; falha de gravação
no ZIP; falha de publicação; restauração incompleta com cópias preservadas.

Os testes não chamam PyInstaller ou executam os binários fictícios. Somente
ZIPs de teste em pastas temporárias são gerados. Os pacotes Windows antigos
em `dist/portfolio/` não foram substituídos.

## Reproduzir

```powershell
.venv\Scripts\python.exe -B scripts/run_smoke.py unit startup
.venv\Scripts\python.exe -B -m unittest tests.test_release_packaging tests.test_repository_layout -v
.venv\Scripts\python.exe scripts/dev/check_docs.py
```

Logs ficam em `build/functionality/`. Os testes de organização também conferem
que `/build/` e `/dist/` estão ignorados, enquanto `scripts/build/` permanece
versionável.

## Pendências da entrega

Gerar a distribuição 2.3.0 a partir das fontes finais, executar a autoverificação
do executável e revisar os fluxos no pacote gerado antes da publicação.
Os testes com fixtures não homologam precisão em redes reais, integração com
equipamentos ou escalas de DPI do Windows. Hashes não são assinaturas digitais.
