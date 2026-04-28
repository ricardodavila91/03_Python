# Manual de Uso do VS Code — Ricardo (DARC / Auditoria ATEM)

Manual prático baseado no **seu setup real**: scripts Python de auditoria, dashboards Streamlit, ML e integração com Claude Code.

---

## 1. O que é o VS Code (em uma frase)

É um **editor de código** que vira uma "central de trabalho" — você escreve código, roda scripts, abre o terminal, controla o Git e instala ferramentas (extensões), tudo em uma única tela.

---

## 2. A tela do VS Code — entenda as 5 áreas

```
┌──────────────────────────────────────────────────────────────┐
│ [1] BARRA DE ATIVIDADES (esquerda)  - ícones verticais        │
├──────┬───────────────────────────────────────────────────────┤
│      │                                                       │
│ [2]  │   [3] EDITOR (centro) - onde você escreve código      │
│ EXPL │                                                       │
│ ORER │                                                       │
│      ├───────────────────────────────────────────────────────┤
│      │   [4] PAINEL (terminal, problemas, output)            │
├──────┴───────────────────────────────────────────────────────┤
│ [5] BARRA DE STATUS (em baixo) - branch git, Python, erros   │
└──────────────────────────────────────────────────────────────┘
```

| Área | Para que serve |
|------|----------------|
| **1 — Barra de atividades** | Trocar entre Explorer, Busca, Git, Debug, Extensões |
| **2 — Explorer** | Lista de arquivos do projeto |
| **3 — Editor** | Onde você lê/escreve código |
| **4 — Painel** | Terminal integrado, mensagens de erro, saída do programa |
| **5 — Status bar** | Mostra branch Git, versão do Python, erros, linha/coluna |

---

## 3. Os 12 atalhos que resolvem 90% do seu dia

| Atalho | O que faz |
|--------|-----------|
| `Ctrl + P` | Abrir qualquer arquivo pelo nome (digite parte do nome) |
| `Ctrl + Shift + P` | **Paleta de comandos** — faz tudo (renomear, formatar, configurar) |
| `Ctrl + ,` | Abrir Configurações |
| `` Ctrl + ` `` | Abrir/fechar **terminal** integrado |
| `Ctrl + B` | Esconder/mostrar barra lateral (mais espaço pro código) |
| `Ctrl + F` | Buscar dentro do arquivo |
| `Ctrl + Shift + F` | Buscar em **todos** os arquivos do projeto |
| `Ctrl + D` | Selecionar próxima ocorrência da palavra (renomear rápido) |
| `Alt + ↑ / ↓` | Mover linha pra cima/baixo |
| `Ctrl + /` | Comentar/descomentar linha |
| `F5` | Rodar com debug |
| `Ctrl + S` | Salvar |

> **Dica de ouro:** Decore só o `Ctrl + Shift + P`. Por ele você acha qualquer comando digitando o nome.

---

## 4. Sua configuração atual (já está ativa)

Seu arquivo `.vscode/settings.json`:

```json
{
    "python.testing.unittestArgs": ["-v", "-s", ".", "-p", "*test.py"],
    "python.testing.pytestEnabled": false,
    "python.testing.unittestEnabled": true
}
```

**Tradução:** o VS Code está configurado para rodar testes com **unittest** (não pytest), procurando arquivos terminados em `*test.py` na pasta atual.

---

## 5. Trabalhando com Python (seu fluxo principal)

### 5.1 Selecionar o interpretador Python (faça **uma vez** por projeto)

1. `Ctrl + Shift + P`
2. Digite: `Python: Select Interpreter`
3. Escolha o Python que tem suas bibliotecas (pandas, streamlit, sklearn etc.)

> Aparece na **status bar** (canto inferior direito). Se mostrar a versão errada, todos os `import` quebram.

### 5.2 Rodar um script

Três jeitos, do mais rápido ao mais controlado:

| Jeito | Como | Quando usar |
|-------|------|-------------|
| **Botão ▶ (Run)** | Canto superior direito | Rápido, sem debug |
| **Terminal** | `` Ctrl + ` `` e `python 02_SCRIPT_TESTES_AUDITORIA.py` | Quando precisa passar argumentos |
| **F5 (Debug)** | Tecla F5 | Quando precisa parar em pontos do código |

### 5.3 Debug (achar bugs sem `print`)

1. Clique na **margem esquerda** ao lado do número da linha → aparece bolinha vermelha (breakpoint)
2. Pressione `F5`
3. O código para naquela linha. Você vê o valor de **todas as variáveis** no painel da esquerda
4. Use:
   - `F10` → executa próxima linha
   - `F11` → entra dentro de uma função
   - `F5` → continua até o próximo breakpoint

> Vale ouro nos seus scripts de auditoria, onde você precisa inspecionar DataFrames passo a passo.

---

## 6. Terminal integrado

Abra com `` Ctrl + ` ``.

| Comando | Para |
|---------|------|
| `python 05_MASTER_AUDITORIA_MENSAL.py` | Rodar a auditoria mensal |
| `streamlit run 03_DASHBOARD_STREAMLIT.py` | Subir o dashboard |
| `pip install pandas openpyxl` | Instalar bibliotecas |
| `pip freeze > requirements.txt` | Salvar lista de dependências |

> Você pode ter **vários terminais** abertos ao mesmo tempo (botão `+` no canto). Útil: um rodando o Streamlit, outro pra rodar testes.

---

## 7. Extensões essenciais para o seu caso

Instale pela aba **Extensions** (`Ctrl + Shift + X`):

| Extensão | Para que serve |
|----------|----------------|
| **Python** (Microsoft) | Suporte oficial — autocompletar, debug, testes |
| **Pylance** | Análise inteligente, mostra tipos e erros antes de rodar |
| **Jupyter** | Rodar células `.ipynb` direto no VS Code |
| **Rainbow CSV** | Abre seus CSVs com colunas coloridas (excelente p/ ver dados ERP) |
| **Excel Viewer** | Abre `.xlsx` sem sair do VS Code |
| **GitLens** | Mostra "quem alterou cada linha e quando" |
| **Ruff** | Formata e arruma o código Python automaticamente |
| **Streamlit Snippets** | Atalhos para componentes Streamlit |
| **Error Lens** | Mostra o erro **na linha** em vez de só sublinhar |

---

## 8. Git no VS Code (sem comando)

A 3ª aba da barra de atividades (`Ctrl + Shift + G`) é o **Source Control**.

Fluxo básico:
1. Faça suas alterações nos arquivos
2. Vá no Source Control — verá uma lista de arquivos modificados (M = modified, U = untracked)
3. Clique no `+` ao lado do arquivo → vai pra área de stage
4. Escreva a mensagem do commit em cima
5. `Ctrl + Enter` → faz o commit

> Para ver o que mudou: clique no nome do arquivo → abre comparação lado a lado (verde = adicionado, vermelho = removido).

---

## 9. Rodar seu dashboard Streamlit

```bash
streamlit run 03_DASHBOARD_STREAMLIT.py
```

- Abre no navegador em `http://localhost:8501`
- Para parar: `Ctrl + C` no terminal
- Cada vez que salva o `.py`, o Streamlit pergunta se quer recarregar (ative "Always rerun" no canto superior direito)

---

## 10. Otimizações específicas para seu trabalho de auditoria

### 10.1 Workspace por projeto
Cada pasta grande (DARC, Templates, Auditoria) deve ser um **workspace separado**. Abra com `Arquivo → Open Folder`. O VS Code lembra das configurações e arquivos abertos por pasta.

### 10.2 Marcar arquivos importantes
Clique com botão direito no arquivo → `Pin Tab`. Ele fica fixo no topo (útil pro `05_MASTER_AUDITORIA_MENSAL.py`).

### 10.3 Visualizar Excel/CSV grande sem travar
Use `Excel Viewer` ou `Rainbow CSV` em vez de abrir no Excel. Carrega mais rápido.

### 10.4 Rodar o mesmo script várias vezes
Crie um arquivo `.vscode/launch.json` com configurações nomeadas (ex: "Auditoria Janeiro", "Auditoria Fevereiro") e rode pelo `F5`.

### 10.5 Snippets pessoais
`Ctrl + Shift + P` → `Snippets: Configure User Snippets` → escolha Python.
Crie atalhos para blocos que você repete (ex: cabeçalho de script, leitura padrão de Excel SAP, função de log).

Exemplo:
```json
"Cabecalho DARC": {
    "prefix": "darccab",
    "body": [
        "#!/usr/bin/env python3",
        "\"\"\"",
        "${1:NOME_SCRIPT} — DARC / Auditoria ATEM",
        "Autor: Ricardo Davila",
        "Data: $CURRENT_YEAR-$CURRENT_MONTH-$CURRENT_DATE",
        "\"\"\"",
        "import pandas as pd",
        "import numpy as np",
        "from pathlib import Path",
        ""
    ]
}
```
Digite `darccab` + `Tab` em qualquer `.py` novo → cola o cabeçalho pronto.

---

## 11. Problemas comuns e soluções rápidas

| Problema | Solução |
|----------|---------|
| `ModuleNotFoundError: No module named 'pandas'` | Você está no Python errado. `Ctrl+Shift+P` → `Python: Select Interpreter` |
| Terminal abre como CMD em vez de PowerShell/Bash | `Ctrl+Shift+P` → `Terminal: Select Default Profile` |
| Código ficou todo riscado em vermelho | Pylance perdeu a referência. Recarregue: `Ctrl+Shift+P` → `Developer: Reload Window` |
| Não acha o arquivo de outra pasta | `Ctrl + P` busca só no workspace aberto. Adicione a outra pasta: `Arquivo → Add Folder to Workspace` |
| Streamlit não atualiza | Salve o arquivo (`Ctrl+S`) e clique em "Rerun" no canto da página |

---

## 12. Para "entender de vez" — ordem de aprendizado sugerida

**Semana 1:** Decore só `Ctrl+Shift+P`, `Ctrl+P` e `` Ctrl+` ``. Já resolve 70%.
**Semana 2:** Aprenda o Source Control (Git visual). Pare de usar terminal pra commit.
**Semana 3:** Use Debug (F5 + breakpoint) em pelo menos 1 script de auditoria.
**Semana 4:** Crie 2 ou 3 snippets dos blocos que você mais repete.

Depois disso você usa o VS Code como uma extensão da sua mão — sem pensar nos comandos.

---

## 13. Onde buscar mais (quando precisar)

- Documentação oficial: https://code.visualstudio.com/docs
- Atalhos completos (PDF): `Ctrl+Shift+P` → `Help: Keyboard Shortcuts Reference`
- Para Python especificamente: https://code.visualstudio.com/docs/python/python-tutorial
