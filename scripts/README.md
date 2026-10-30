# Automação do repositório

Execute os comandos abaixo na raiz do repositório, com o pacote instalado no
ambiente virtual conforme o [guia de desenvolvimento](../CONTRIBUTING.md).

| Pasta | Responsabilidade | Comando de exemplo |
| --- | --- | --- |
| `dev/` | Execução local e diagnóstico de loopback | `scripts\dev\executar.cmd --demo` |
| `build/` | Recursos gráficos, executável e distribuição | `.venv\Scripts\python.exe scripts/build/build_windows.py` |
| `docs/` | Geração de exemplos e capturas | `.venv\Scripts\python.exe scripts/docs/export_demo.py` |
| `benchmarks/` | Medições do motor com transportes simulados | `.venv\Scripts\python.exe scripts/benchmarks/benchmark_tcp.py --help` |

O build e o empacotamento são comandos separados e explícitos. Eles não são
executados pelo runner de testes.
O [contrato de distribuição](../docs/guides/distribution.md) explica a seleção
de arquivos, o manifesto completo e a recuperação de falhas. Os testes desse
contrato usam somente arquivos temporários e não geram a distribuição real.

## Testes

Os testes gráficos ficam em `tests/smoke/` e usam serviços simulados, arquivos
temporários e, no teste dos exemplos HTML, um navegador local. A execução
completa inclui testes de lógica, inicialização e os cenários gráficos:

```powershell
.venv\Scripts\python.exe -B scripts/run_smoke.py
```

Para executar somente os cenários desejados:

```powershell
.venv\Scripts\python.exe -B scripts/run_smoke.py ui menus recognition
.venv\Scripts\python.exe -B -m tests.smoke.smoke_history
```

Os resultados ficam em `build/functionality/`; essa pasta contém logs e
capturas de teste, não um executável. `--capture` nos módulos que oferecem
essa opção atualiza as imagens de demonstração públicas.

`dev/validate_loopback.py` é um diagnóstico separado que abre sockets somente
em `127.0.0.1`. Os benchmarks simulados não medem a precisão da descoberta
nem o desempenho de uma rede corporativa real.

## Capturas de demonstração

```powershell
.venv\Scripts\python.exe -B scripts/docs/capture_desktop.py
.venv\Scripts\python.exe -B scripts/docs/capture_desktop.py inventory navigation
```

O primeiro comando atualiza 23 imagens em dez cenários Qt com dados fictícios;
o segundo limita a atualização aos cenários indicados. Os serviços de rede e
ações Windows são simulados; bancos e credenciais de teste são temporários.
Uma sessão gráfica é necessária. Veja a [galeria e os cenários disponíveis](../docs/guides/screenshots.md).
