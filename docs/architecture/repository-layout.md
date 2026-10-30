# Estrutura do repositório

O código do aplicativo, os testes, as automações e a documentação possuem diretórios próprios.

```text
src/ip_scanner_helper/
├── domain/              # Regras e valores sem I/O
├── application/         # Casos de uso, sessões e contratos
├── infrastructure/      # Rede, Windows, persistência e exportação
├── presentation/        # Controladores Qt, modelos, QML e assets
├── resources/           # Dados fictícios e templates instaláveis
├── bootstrap.py         # Composição das dependências
└── cli.py               # Argumentos e inicialização

tests/
├── domain/
├── application/
├── infrastructure/
├── presentation/
└── smoke/               # Interface real com serviços simulados

scripts/
├── dev/                 # Execução local e verificação de documentação
├── build/               # Ícones, executável e distribuição
├── docs/                # Exemplos exportados e capturas
├── benchmarks/          # Medições com transportes simulados
└── run_smoke.py          # Runner de testes

docs/
├── assets/screenshots/  # Capturas da interface
├── assets/topology/     # Capturas dos exemplos offline
├── demos/               # Dados e diagramas fictícios exportados
├── guides/              # Uso do aplicativo
├── architecture/        # Contratos e decisions/ (ADRs)
├── releases/            # Registros de validação por versão
├── benchmarks/          # Medições e limites
└── licenses/            # Textos de terceiros

packaging/windows/       # Configuração PyInstaller e hooks Qt
```

## Convenções

Regras de negócio ficam no domínio; acesso a rede e disco fica na infraestrutura. A apresentação recebe serviços por contrato, e `bootstrap.py` conecta as implementações. Veja a [arquitetura](architecture.md).

Os testes gráficos são executados como módulos de `tests.smoke`, sem modificar `sys.path`. Scripts de build localizam a raiz a partir de seu próprio arquivo e aceitam execução fora do diretório atual do repositório. Os comandos estão no [guia de automações](../../scripts/README.md).

Capturas reproduzíveis usam dados fictícios. Guias descrevem o comportamento atual; relatórios em `releases/` registram validações de cada entrega. Templates HTML ficam disponíveis para exemplos offline e exportação técnica, enquanto a interface do aplicativo usa a topologia nativa.

## Arquivos locais

`docs/internal/` guarda planejamento local e fica fora do Git e do pacote público. Ambientes virtuais, backups, logs, inventários privados e saídas de build também são ignorados. Recursos necessários ao aplicativo permanecem em `src/`; licenças de terceiros acompanham a distribuição.

A verificação de links é executada por `python scripts/dev/check_docs.py`. Testes em `tests/test_repository_layout.py` verificam links públicos, filtros do pacote e ajuda dos comandos de build fora da raiz.

## Versionamento e distribuição

| Conteúdo | Commit e pacote de fontes | Pacote Windows |
| --- | --- | --- |
| Código em `src/` | Sim | Aplicação e dependências empacotadas |
| QML, ícones, base OUI e dados de demonstração | Sim | Recursos necessários em `_internal/` |
| Testes, scripts, configuração de build e CI | Sim | Não |
| Guias, capturas, exemplos e `docs/releases/` | Sim | Não |
| Licenças e avisos de terceiros | Sim | Sim |
| Ambiente virtual, cache e saídas de build | Não | Somente a distribuição validada |
| Planejamento interno, bancos pessoais, logs e segredos | Não | Não |

`docs/releases/` contém relatórios Markdown de validação, não executáveis.
Os ZIPs de distribuição e checksums ficam em `dist/portfolio/` e são artefatos
para anexar à publicação de uma versão. O pacote Windows contém
`IP_Scanner_Helper.exe`, `_internal/` e instruções para o usuário final.

As regras `/build/` e `/dist/` do `.gitignore` se aplicam à raiz. A pasta
`scripts/build/` contém código versionável e não pode ser ignorada junto com
os artefatos gerados. O teste de regras do Git verifica essa separação.

Antes de publicar uma versão, confira a versão em `pyproject.toml`, gere uma
distribuição a partir das fontes finais e valide o executável e suas ferramentas
Windows. A validação de uma distribuição antiga não cobre alterações posteriores.

O [contrato de distribuição](../guides/distribution.md) descreve os filtros,
manifestos, conferência dos recursos, geração dos ZIPs e recuperação de falhas.
