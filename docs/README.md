# Documentação

O aplicativo usa a tabela de dispositivos e a topologia nativa. Exemplos e
capturas nesta documentação contêm dados fictícios. A galeria acompanha as
fontes atuais; relatórios de versões anteriores registram os cenários e
resultados de cada entrega.

| Área | Conteúdo |
| --- | --- |
| [Guias](guides/navigation-and-appearance.md) | Navegação, configurações e uso dos recursos |
| [Arquitetura](architecture/architecture.md) | Camadas, classificação, sondas e contratos |
| [Decisões](architecture/decisions/0001-modular-desktop-architecture.md) | Registros das decisões de arquitetura |
| [Validações](releases/README.md) | Resultados de testes e histórico por versão |
| [Benchmarks](benchmarks/README.md) | Medições simuladas e seus limites |
| [Demonstrações](demos/README.md) | Inventário e diagramas gerados com dados fictícios |
| [Galeria da interface](guides/screenshots.md) | Evidências visuais das telas |
| [Capturas de topologia](assets/topology/) | Evidências visuais dos exemplos de mapa |
| [Licenças](../THIRD_PARTY_NOTICES.md) | Avisos e textos de terceiros em `licenses/` |

## Guias de uso

- [Navegação e aparência](guides/navigation-and-appearance.md)
- [Identificação, nomes e apelidos](architecture/device-identification.md)
- [Topologia e diagramas](guides/topology.md)
- [Histórico e IPAM](guides/history.md)
- [Banco e retenção](guides/database-maintenance.md)
- [Agenda](guides/scheduling.md)
- [Credenciais SNMP](guides/credential-vault.md)
- [LLDP, CDP e VLANs](guides/l2-discovery.md)
- [Perfis TCP](guides/port-profiles.md)
- [Wake-on-LAN](guides/wake-on-lan.md)
- [Favoritos e ferramentas Windows](guides/windows-operations.md)

## Engenharia e desenvolvimento

- [Arquitetura do aplicativo](architecture/architecture.md)
- [Estrutura do repositório](architecture/repository-layout.md)
- [Classificação de equipamentos](architecture/classification.md)
- [Preferências e contexto de rede](architecture/preferences-and-context.md)
- [Prazos das sondas](architecture/scan-timeouts.md)
- [Limitação de sondas por segundo](architecture/probe-rate-limit.md)
- [Validação das fontes em desenvolvimento](releases/validation-interface.md)
- [Contribuição e execução dos testes](../CONTRIBUTING.md)
- [Automações do repositório](../scripts/README.md)
- [Distribuição e integridade dos pacotes](guides/distribution.md)
