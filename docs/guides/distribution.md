# Distribuição e integridade dos pacotes

A versão 2.5.0 possui distribuição Windows validada localmente. Os comandos
de teste e documentação não geram executáveis; build, empacotamento e
publicação no GitHub Releases são etapas separadas.

A entrega renova a composição visual, os controles compartilhados e a leitura
do inventário nos temas claro e escuro. Os artefatos 2.4.0 foram preservados e
mantêm a interface anterior. Fontes alteradas exigem novo ciclo de build e
validação antes de gerar uma distribuição correspondente.

## Conteúdo de cada distribuição

| Conteúdo | ZIP de fontes | ZIP Windows |
| --- | --- | --- |
| Código, testes, scripts e configuração de build | Sim | Aplicação empacotada |
| Documentação, capturas e exemplos públicos | Sim | Não |
| QML, ícones, base OUI e demonstração | Sim | Sim, em `_internal/` |
| Licença MIT e avisos/licenças de terceiros | Sim | Sim, em `_internal/` |
| Executável, bibliotecas Python/Qt e instruções de uso | Não | Sim |
| Logs, bancos pessoais, credenciais e temporários | Não | Não |
| Planejamento interno e configuração local de ferramentas | Não | Não |

O ZIP Windows contém `IP_Scanner_Helper.exe`, `LEIA-ME.txt` e a pasta
`_internal/` completa. Extraia a pasta inteira antes de executar. Não mova
somente o executável.

## Seleção dos arquivos

O ZIP de fontes usa uma lista explícita de arquivos da raiz, diretórios e
formatos públicos. `docs/releases/` contém relatórios Markdown e faz parte
desse ZIP. A pasta `scripts/build/` também é código versionado.

Os filtros excluem `.env`, configurações pessoais, bancos SQLite e seus
arquivos auxiliares, cofres, chaves privadas, logs rotacionados, capturas de
rede, backups, temporários, caches, estudos internos e arquivos locais de
ferramentas. Arquivos gerados em `build/` e `dist/` ficam fora das fontes.

No Windows, encontrar conteúdo privado ou arquivos inesperados na raiz do
aplicativo impede validar e empacotar a pasta. Arquivos adicionados, removidos
ou alterados depois da validação também impedem o empacotamento. Links e
junctions não são usados como entradas da distribuição.

Esses filtros reconhecem nomes, diretórios e formatos. Eles não identificam
segredos arbitrários dentro de um arquivo público permitido; revise os dados
de exemplo e as alterações antes de publicar.

## Build e validação

```powershell
.venv\Scripts\python.exe -m pip install -e ".[build]"
.venv\Scripts\python.exe scripts/build/build_windows.py
```

O build lê a versão de `pyproject.toml`, executa a autoverificação com dados
fictícios e verifica o protocolo do auxiliar Windows. Também gera o
`LEIA-ME.txt` antes de registrar o manifesto e confere os recursos copiados
contra as fontes: QML, ícones, JSONs, templates, licença autoral e avisos/textos
de terceiros.

O relatório local `build/windows/<versão>/validated-build.json`, em formato
**2**, registra hashes SHA-256 de todos os arquivos do aplicativo. A impressão
das entradas do build inclui código, recursos, configuração de empacotamento,
scripts de distribuição, avisos e licenças. Assim, mudar somente uma licença
ou o empacotador invalida o registro anterior.

Relatórios antigos em formato 1 não possuem a cobertura completa e são
recusados. É necessário gerar e validar uma nova distribuição; editar o número
do formato manualmente não substitui essa etapa.

## Empacotamento

```powershell
.venv\Scripts\python.exe scripts/build/package_release.py
```

O empacotador não executa PyInstaller e não modifica a pasta validada.
Ele confere o manifesto antes da geração, verifica os bytes escritos nos ZIPs
e repete a conferência ao terminar. A seleção completa das fontes também
recebe hashes, incluindo documentação, testes e CI.

Os dois ZIPs e `SHA256SUMS.txt` são preparados em uma pasta temporária. Falhas
antes da publicação preservam os pacotes existentes. Se uma substituição
falhar, o processo tenta restaurar todos os arquivos anteriores. Caso uma
restauração também falhe, as cópias restantes são preservadas em
`dist/portfolio/.release-recovery-<identificador>/`, e o erro informa esse local.
Confira e recupere os arquivos antes de publicar outra versão.

Os hashes detectam alterações; não constituem assinatura digital. Artefatos
ficam em `dist/portfolio/`, fora do Git, para anexar à publicação de uma versão.

## Verificação sem build

```powershell
.venv\Scripts\python.exe -B -m unittest tests.test_release_packaging tests.test_repository_layout -v
```

Esses testes usam arquivos e executáveis fictícios em diretórios temporários.
Eles exercitam filtros, integridade, relatórios inválidos, escrita dos ZIPs e
recuperação de falhas, sem executar PyInstaller ou o executável real.
