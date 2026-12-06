![Frases Secretas](assets/branding/banner.png)

# Frases Secretas

Aplicação nativa e multiplataforma de cifras de substituição personalizadas e criptoanálise de mensagens, desenvolvida em **Python + Kivy**. A mesma interface e lógica são suportadas nativamente no **Windows**, **Linux** e **Android**.

---

## ✦ Funcionalidades e UI/UX Modernizada

- **Design System Obsidian & Emerald**: Interface escura ergonômica (`#0D1117`), camadas de superfície elevadas, realce em verde esmeralda (`#10B981`) e tipografia hierárquica.
- **Navegação com `ScreenManager`**: Transições fluidas e estado de interface preservado entre separadores (sem recriações destrutivas de widgets).
- **Editor de Alfabeto com Filtro de Busca & Símbolos Personalizados**:
  - Busca instantânea para localizar caracteres rapidamente (ex: `A`, `9`, `@`, `ESPAÇO`).
  - **Adicionar Símbolos Personalizados**: Botão `Adicionar` para incluir caracteres ou sequências extras ao alfabeto (ex: `#`, `$`, `%`, `ß`), preservando Unicode e escolhendo tokens seguros, com opção de remoção individual.
  - Geração aleatória com pool variado de símbolos, inversão de mapeamento e restauração normal (A→A).
  - Feedback visual dinâmico com realce em vermelho suave em caso de conflitos ou duplicatas.
- **Cifragem Inteligente com Normalização de Português**:
  - Cifragem reativa com *debounce*, sem recalcular em excesso a cada tecla; ações de copiar/enviar concluem imediatamente qualquer cálculo pendente.
  - **Escrita preservada**: maiúsculas, minúsculas e formas Unicode NFC/NFD sobrevivem ao ciclo cifrar → decifrar, com leitura compatível dos textos no formato antigo.
  - **Unicode consistente**: validação e correspondência usam `casefold`, equivalência canónica e uma *trie*, evitando ambiguidades e melhorando o desempenho com alfabetos complexos.
  - **Normalização de Acentos**: opção `[X] Remover acentos (Á→A, Ç→C)` para converter diacríticos em letras base sem decompor caracteres não acentuados, como sílabas coreanas.
  - Transferência direta para Decifrar, contadores de caracteres/tokens e ações imediatas de `Colar` e `Limpar` com feedback seguro.
- **Decifragem & Análise de Frequência (Criptoanálise)**:
  - **Modo A (Automático)**: Usa o alfabeto ativo ou guardado.
  - **Modo B (Palpites & Frequências)**: deteta e ordena todos os tokens únicos; a apresentação é paginada (40 por página) para não congelar com mensagens grandes.
  - **Dica de Frequências em Português**: Guia integrado das letras mais comuns na língua portuguesa (`A ~14.6%`, `E ~12.6%`, `O ~10.7%`, `S ~7.8%`, `R ~6.5%`) para auxiliar a quebra de códigos e resolução de enigmas.
  - **Criptoanálise Assistida**: `Sugerir por Frequência` cria um ponto de partida para todos os tokens, inclusive em outras páginas, sem substituir escolhas manuais nem repetir letras já usadas. As sugestões são heurísticas, devem ser revistas e são guardadas num único autosave.
- **Cofre de Alfabetos Seguro & Backup Geral**:
  - Guardar, renomear, carregar e exportar/importar alfabetos individuais via JSON.
  - **Backup Completo (`Backup Geral`)**: Exporta e restaura toda a coleção de alfabetos de uma só vez num único ficheiro.
  - **Diálogo modal de confirmação** antes de apagar; backup geral preserva também rascunhos vazios ou temporariamente inválidos.
  - **Persistência transacional**: escrita atômica, bloqueio entre processos, deteção de alterações de outra instância, rejeição de chaves JSON duplicadas e rollback integral se uma operação falhar.
  - **Autosave em segundo plano**: a digitação não espera pelo disco; falhas transitórias têm retry com espera progressiva, e o encerramento sincroniza a última edição.
  - **Backups validados**: a exportação geral só produz conteúdo que o próprio importador consegue restaurar.
- **Utilização rápida**: feedback não modal, alvos de toque de pelo menos 48 dp, atalhos **Ctrl+1…Ctrl+4** para os separadores e **Ctrl+S** para gravar em segundo plano. Separadores inalterados não repetem cálculos nem reconstróem widgets, e rascunhos de nomes são preservados.
- **Cópia Rápida para a Área de Transferência**: feedback visual sem diálogos adicionais de sucesso.

> **Nota**: Isto é uma cifra de substituição para fins lúdicos, mensagens secretas e jogos de enigmas — não é criptografia simétrica/assimétrica para dados sensíveis.

---

## 🏛 Arquitetura do Projeto

O código segue as boas práticas de separação de responsabilidades (Clean Architecture / SoC):

```text
Secretspeaks/
├── core/                         # Lógica pura de domínio (sem dependência de UI)
│   ├── cipher.py                 # Cifra Unicode, preservação de caixa, inversão e frequências
│   ├── validator.py              # Validação de regras e detecção de conflitos
│   └── constants.py              # Conjunto base de caracteres e pool de símbolos
│
├── storage/                      # Camada de persistência
│   └── alphabet_repository.py    # Escrita atômica, locks/conflitos, backups e JSON I/O
│
├── ui/                           # Camada de apresentação Kivy
│   ├── theme.py                  # Paleta de cores Obsidian/Emerald e utilitários
│   ├── components/               # Widgets reutilizáveis (botões, inputs, diálogos)
│   └── screens/                  # Telas desacopladas (Editor, Cifrar, Decifrar, Cofre)
│
├── tests/                        # Testes unitários, regressões e integração Kivy
│   ├── test_cipher*.py             # Casos base, Unicode avançado e compatibilidade
│   ├── test_validator.py           # Regras de correspondência e conflitos
│   ├── test_storage*.py            # Atomicidade, contratos, locks e backups
│   ├── test_audit_hardening.py     # Regressões desta auditoria de robustez
│   ├── test_innovations.py         # Criptoanálise assistida e novas funcionalidades
│   ├── test_ui_regressions.py      # Integração nativa Kivy e responsividade
│   └── test_app_flow.py            # Fluxo integral de alfabetos
│
├── main.py                       # Ponto de entrada e controlador da aplicação
├── buildozer.spec                # Manifesto de empacotamento otimizado para Android (APK/AAB)
├── requirements.txt              # Dependências de execução (Kivy)
├── requirements-dev.txt          # Dependências de desenvolvimento e testes
└── pyproject.toml                # Configurações do projeto e ferramentas (Ruff, Pytest)
```

---

## Executar no Linux (Ubuntu/Debian)

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip \
  build-essential git pkg-config libgl1-mesa-dev libgles2-mesa-dev \
  libegl1-mesa-dev libmtdev-dev libavcodec-dev libavformat-dev \
  libswscale-dev libjpeg-dev libfreetype6-dev libffi-dev libssl-dev

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

## Executar no Windows

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

---

## Executar os Testes Automatizados

Para rodar todos os testes unitários sem dependências extras:

```bash
python3 -m unittest discover -s tests
```

Ou, utilizando o `pytest`:

```bash
pip install -r requirements-dev.txt
pytest
```

Os testes de integração Kivy exigem um ambiente com Kivy e display. Neste projeto, o ambiente incluído pode ser usado assim (os dados ficam isolados):

```bash
FRASES_TEST_UI=1 KIVY_HOME="$PWD/.runtime-data/test-kivy" \
  .kivyenv/bin/python -m unittest discover -s tests -v
```

Sem `FRASES_TEST_UI=1`, apenas os testes de UI são ignorados; os testes de lógica e persistência continuam a executar normalmente. A validação não cria capturas de tela nem altera os dados reais do utilizador: cada teste usa um diretório temporário isolado.

Para uma verificação rápida com o `pytest` instalado no Python do sistema e a integração Kivy separada:

```bash
python3 -m pytest -q
FRASES_TEST_UI=1 KIVY_HOME="$PWD/.runtime-data/test-kivy" \
  .kivyenv/bin/python -m unittest tests.test_ui_regressions -v
```

---

## Compilar APK Android (Buildozer)

A compilação Android deve ser executada em Linux ou WSL2:

```bash
pip install buildozer cython==0.29.36
buildozer android debug
```

O APK gerado ficará disponível no diretório `bin/`. As pastas de testes, cache e ambientes virtuais são automaticamente excluídas do APK conforme configurado no `buildozer.spec`.
