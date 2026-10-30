# Validação local — 2.2.1 — 30/10/2026

Esta entrega trata a confiabilidade dos nomes e permite organizar equipamentos
conhecidos sem apresentar o cadastro manual como descoberta automática.
Nenhum aparelho da rede do usuário foi consultado ou alterado nesta validação.

| Verificação | Resultado |
| --- | --- |
| Suíte completa | 439 testes aprovados |
| Regressão de nome incorreto | Antes da correção, uma consulta mDNS a 192.0.2.10 aceitou PTR de 192.0.2.99 em resposta simulada; após a correção o caso é recusado |
| Respostas locais | IP e transação conferidos; retirada mDNS, classe incorreta, registro adicional, instância de serviço, truncamento e RDATA inválido recusados |
| LLMNR | Unicast TCP com prefixo de tamanho, leitura fragmentada e encerramento prematuro testados com transporte simulado; TTL IPv4 1 configurado antes de conectar, TTL de cache zero válido aceito; não utiliza UDP unicast |
| Prazos locais | NetBIOS/mDNS silenciosos consomem somente a parcela reservada; LLMNR ainda é executado com tempo disponível. Cancelamento impede iniciar o próximo fallback |
| Origem do nome | LLMNR em nome terminado em .local permanece LLMNR; fonte real preservada no inventário e histórico |
| Identificação manual | Persistência em SQLite temporário, ambientes distintos, restauração automática, validação de nomes/categorias e limites de associação |
| Evidência | Observações originais não são alteradas; cadastro não cria dispositivos e não é reaplicado quando o MAC atual diverge ou só existe cache |
| Tabela, mapa e exportação | Firewall/Roteador recebem ícone de rede, Impressora entra no grupo de impressão; JSON inclui categoria manual e resultado observado original |
| Resumo | Contagem usa inventário completo, mesmo com filtro; não confunde processamento completo, resposta, coleta limitada e diagnóstico de internet/impressão |
| Interface | Cinco scripts Qt aprovados: interface principal, identificação, operações, navegação e histórico; sem avisos QML |
| Identificação renderizada | Edição por controles Qt, categorias Firewall/Roteador/Impressora, gravação, reabertura e restauração em 960×640, 1100×720 e 1440×900 |
| Captura | `desktop-identification.png` contém somente ambiente, nomes e endereços fictícios |
| Build | Executável Windows 2.2.1.0 gerado; autoverificação gráfica e protocolo JSON do auxiliar aprovados, sem chamadas remotas |
| Conteúdo empacotado | 51 testes aprovados usando 11 módulos extraídos do executável; 17 arquivos QML/qmldir idênticos às fontes |
| Proveniência | Hash do executável e fingerprint das fontes conferidos com `build/windows/2.2.1/validated-build.json` |

```powershell
.venv\Scripts\python.exe -B -m unittest discover -s tests
.venv\Scripts\python.exe -B -m tests.smoke.smoke_ui
.venv\Scripts\python.exe -B -m tests.smoke.smoke_recognition --capture
.venv\Scripts\python.exe -B -m tests.smoke.smoke_operations
.venv\Scripts\python.exe -B -m tests.smoke.smoke_navigation
.venv\Scripts\python.exe -B -m tests.smoke.smoke_history
.venv\Scripts\python.exe -B scripts/build/build_windows.py
.venv\Scripts\python.exe -B scripts/build/package_release.py
```

As respostas de rede e DLLs são simuladas. SQLite, controles renderizados e
exportações usam implementações reais em arquivos temporários. Não foi
realizado benchmark em LAN corporativa, consulta a firewall/proxy, teste em
impressora física ou confirmação de todas as categorias automáticas.
CI remota não acompanhada nesta entrega.

Continuam pendentes a homologação em aparelhos conhecidos, a medição do tempo
por sonda nesse ambiente e o isolamento da chamada nativa `SendARP`, que ainda
pode atrasar cancelamento e exceder o prazo cooperativo por IP. As sondas
continuam seguindo as rotas do Windows. Não se anuncia correção de todas as
falhas relatadas nem melhoria percentual de velocidade sem essa medição.

Consulte [identificação e validação em rede](../architecture/device-identification.md).
