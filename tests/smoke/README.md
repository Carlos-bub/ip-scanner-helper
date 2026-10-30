# Testes gráficos e exemplos offline

Os módulos desta pasta usam Qt real com inventário e serviços simulados.
Execute-os a partir da raiz com `python -m tests.smoke.<módulo>`, para manter
os imports de testes explícitos e sem modificar `sys.path`.

```powershell
.venv\Scripts\python.exe -B scripts/run_smoke.py
.venv\Scripts\python.exe -B -m tests.smoke.smoke_menus
```

`smoke_topology` verifica os exemplos HTML da documentação com Node.js 24 e
Edge/Chrome locais. A página Topologia do aplicativo é nativa e é exercitada
por `smoke_navigation` e pelas verificações de identificação.

Os módulos são independentes e fecham suas janelas e repositórios temporários.
Eles não são importados automaticamente pelos testes de lógica: o comando
`python -m unittest discover -s tests` coleta somente os arquivos `test_*.py`.
