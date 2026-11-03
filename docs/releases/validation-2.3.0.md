# Validação da versão 2.3.0 — 03/11/2026

**Estado: executável e pacotes validados localmente; publicação no GitHub Releases pendente.**

Este registro corresponde aos artefatos 2.3.0 conferidos antes das correções
de consultas sem resposta e dos recursos de ambientes, planilha completa e
categorias em lote. Essas alterações pertencem à versão 2.4.0 e não estão
nos artefatos 2.3.0 preservados.

Ambiente local: Windows, Python 3.14.6 e PySide6 Essentials 6.12.
A validação das fontes em 30/10/2026 executou **486 testes de lógica:
485 aprovados e 1 ignorado**. A inicialização Qt passou. Em 03/11/2026,
a distribuição Windows e os dois ZIPs foram conferidos por manifesto e hashes.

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
ZIPs de teste em pastas temporárias são gerados.

## Executável e pacotes Windows

A distribuição 2.3.0 está em
`dist/portfolio/2.3.0/IP_Scanner_Helper/IP_Scanner_Helper.exe`.
O relatório formato 2 registra autoverificação e auxiliar Windows aprovados.
A conferência independente confirmou:

- 519 arquivos do aplicativo com os mesmos caminhos e hashes do manifesto.
- QML, ícones, base OUI, dados fictícios, templates, licença MIT e avisos/textos
  de terceiros idênticos às fontes utilizadas no build.
- ZIP Windows com CRC válido e todos os arquivos iguais ao aplicativo validado.
- ZIP de fontes com CRC válido e todos os arquivos públicos iguais às fontes.
- Os dois SHA-256 correspondem a `dist/portfolio/SHA256SUMS.txt`.

O executável, `_internal/` e `LEIA-ME.txt` devem permanecer juntos. Nenhum
binário ou ZIP foi adicionado ao Git. As versões anteriores foram preservadas.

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

Publicar os dois ZIPs e `SHA256SUMS.txt` no GitHub Releases após verificar
acesso ao repositório. A validação automatizada do executável não substitui
uma revisão manual completa dos fluxos no pacote distribuído. Testes com
fixtures não homologam precisão em redes reais, integração com equipamentos
ou escalas de DPI do Windows. Hashes não são assinaturas digitais.
