"""Localização da interface (português/inglês).

As strings da app são escritas em português europeu no código-fonte e
traduzidas aqui por correspondência exata, nos funnels centrais de UI
(`make_label`, `AppButton`, `AppTextInput`, diálogos, toasts). O idioma
é uma preferência persistida (`language`: "pt"|"en") aplicada no
arranque; mudar de idioma guarda a preferência e reinicia a app no
desktop (no Android pede reinício manual), porque todos os ecrãs são
construídos uma única vez.

Frases dinâmicas com valores interpolados são traduzidas por padrões
regex (`PATTERNS`, correspondência total); o que não tiver tradução
exata nem padrão cai para o texto original em `tr`.
"""

import re

# Catálogo completo das strings estáticas visíveis na interface.
CATALOG_EN: dict[str, str] = {
    "0 caracteres": "0 characters",
    "0 mapeados": "0 mapped",
    "0 tokens": "0 tokens",
    "Use uma palavra-passe de pelo menos 8 caracteres.": "Use a passphrase of at least 8 characters.",
    "Palavra-passe com que o backup foi selado:": "Passphrase the backup was sealed with:",
    "nome-do-ficheiro.txt": "file-name.txt",
    "Idioma guardado; reabra a aplicação para aplicar": "Language saved; reopen the app to apply",
    "A guardar edições em segundo plano": "Saving edits in the background",
    "A restauração substituirá toda a coleção atual pela do backup selado. Exporte um backup primeiro se quiser conservar os dados atuais.": "Restoring will replace the entire current collection with the sealed backup's. Export a backup first if you want to keep current data.",
    "A restauração substituirá toda a coleção atual. Exporte um Backup Geral primeiro se quiser conservar os dados atuais.": "Restoring will replace the entire current collection. Export a Full Backup first if you want to keep current data.",
    "A área de transferência está vazia": "The clipboard is empty",
    "A: Alfabeto": "A: Alphabet",
    "ALFABETOS GUARDADOS (0)": "SAVED ALPHABETS (0)",
    "Adicionar": "Add",
    "Adicionar Carácter Personalizado": "Add Custom Character",
    "Aleatório": "Random",
    "Alfabeto aleatório gerado e guardado": "Random alphabet generated and saved",
    "Alfabeto invertido e guardado": "Alphabet inverted and saved",
    "Alfabeto inválido": "Invalid alphabet",
    "Alfabeto normal reposto e guardado": "Normal alphabet restored and saved",
    "Alteração anulada": "Change undone",
    "Alteração refeita": "Change redone",
    "Anterior": "Previous",
    "Anular (Ctrl+Z)": "Undo (Ctrl+Z)",
    "Apagar": "Delete",
    "Aviso sobre os dados locais": "About your local data",
    "Ação Bloqueada": "Action Blocked",
    "B: Palpites": "B: Guesses",
    "Backup Geral": "Full Backup",
    "Backup Selado": "Sealed Backup",
    "Backup geral restaurado com sucesso": "Full backup restored successfully",
    "Backup selado restaurado com sucesso": "Sealed backup restored successfully",
    "C: Palavra-passe": "C: Passphrase",
    "CIFRAS · DADOS LOCAIS": "CIPHERS · LOCAL DATA",
    "Cancelar": "Cancel",
    "Cifrar Texto": "Encrypt Text",
    "Colar": "Paste",
    "Cole o texto cifrado com tokens separados por espaços...": "Paste the cipher text with tokens separated by spaces...",
    "Cole um texto cifrado antes de pedir sugestões": "Paste a cipher text before asking for suggestions",
    "Cole um texto cifrado antes de resolver": "Paste a cipher text before solving",
    "Cole um texto cifrado para analisar frequências e definir palpites.": "Paste a cipher text to analyze frequencies and set guesses.",
    "Confirmar Remoção": "Confirm Removal",
    "Continuar": "Continue",
    "Copiar JSON": "Copy JSON",
    "Copiar Mensagem": "Copy Message",
    "Copiar Resultado Cifrado": "Copy Cipher Result",
    "Ctrl+1–4 abas · Ctrl+S guardar · Ctrl+Z anular": "Ctrl+1–4 tabs · Ctrl+S save · Ctrl+Z undo",
    "Decifrar": "Decrypt",
    "Edições guardadas": "Edits saved",
    "Entendido": "Got it",
    "Enviar para Decifrar": "Send to Decrypt",
    "Erro": "Error",
    "Erro ao Guardar": "Save Error",
    "Erro de Persistência": "Persistence Error",
    "Escreva o novo símbolo ou letra (ex: #, $, %, ç):": "Write the new symbol or letter (e.g. #, $, %, ç):",
    "Escreva ou cole a mensagem a ser cifrada...": "Write or paste the message to encrypt...",
    "Escreva um nome para guardar o alfabeto.": "Write a name to save the alphabet.",
    "Escreva uma mensagem antes de enviar": "Write a message before sending",
    "Escreva uma mensagem antes de selar": "Write a message before sealing",
    "Ex: #, $, %, ç...": "E.g. #, $, %, ç...",
    "Exportar": "Export",
    "Exportar JSON": "Export JSON",
    "Extra": "Extra",
    "Falha ao guardar; haverá uma nova tentativa automática": "Save failed; will retry automatically",
    "Fechar": "Close",
    "Filtrar carácter (ex.: A, 9, @, espaço)...": "Filter character (e.g. A, 9, @, space)...",
    "Frequências em português: A 14,6% · E 12,6% · O 10,7% · S 7,8% · R 6,5% · I 6,2%": "Portuguese frequencies: A 14.6% · E 12.6% · O 10.7% · S 7.8% · R 6.5% · I 6.2%",
    "GUARDAR O ALFABETO ATUAL": "SAVE THE CURRENT ALPHABET",
    "Guardar": "Save",
    "Idioma / Language (reinicia para aplicar)": "Language / Idioma (restart to apply)",
    "Importar Alfabeto via JSON": "Import Alphabet from JSON",
    "Importar JSON": "Import JSON",
    "Importar e Ativar": "Import and Activate",
    "Inverter": "Invert",
    "JSON copiado": "JSON copied",
    "JSON copiado para a área de transferência!": "JSON copied to the clipboard!",
    "Limpar": "Clear",
    "Limpar Palpites": "Clear Guesses",
    "MENSAGEM DECIFRADA": "DECRYPTED MESSAGE",
    "Mensagem decifrada copiada": "Decrypted message copied",
    "Mensagem selada; só abre com esta palavra-passe": "Message sealed; it only opens with this passphrase",
    "Modelo Atbash (A<->Z) aplicado e guardado": "Atbash model (A<->Z) applied and saved",
    "Modelo de Segurança": "Security Model",
    "Modelo de segurança — limitações desta cifra": "Security model — limitations of this cipher",
    "Modelos": "Presets",
    "Nada para anular": "Nothing to undo",
    "Nada para refazer": "Nothing to redo",
    "Nome Obrigatório": "Name Required",
    "Nome para o novo alfabeto...": "Name for the new alphabet...",
    "Não Foi Possível Inverter": "Could Not Invert",
    "Não foi possível anular; nada foi alterado": "Could not undo; nothing was changed",
    "Não foi possível apagar": "Could not delete",
    "Não foi possível ativar": "Could not activate",
    "Não foi possível exportar": "Could not export",
    "Não foi possível guardar a gravação anterior": "Could not save the previous write",
    "Não foi possível guardar antes de anular": "Could not save before undoing",
    "Não foi possível guardar antes de refazer": "Could not save before redoing",
    "Não foi possível guardar as edições": "Could not save edits",
    "Não foi possível guardar; a alteração foi revertida": "Could not save; the change was reverted",
    "Não foi possível refazer; nada foi alterado": "Could not redo; nothing was changed",
    "Não foi possível resolver este texto": "Could not solve this text",
    "Não há mensagem decifrada para copiar": "There is no decrypted message to copy",
    "Não há novos palpites para sugerir": "There are no new guesses to suggest",
    "Não há resultado cifrado para copiar": "There is no cipher result to copy",
    "Não é possível apagar o único alfabeto existente. A aplicação precisa de pelo menos um alfabeto.": "Cannot delete the only existing alphabet. The app needs at least one alphabet.",
    "O texto mudou durante a resolução; resultado ignorado": "The text changed during solving; result ignored",
    "Os palpites já correspondem à resolução automática": "Guesses already match the automatic solution",
    "Os palpites mudaram durante a resolução; resultado ignorado": "Guesses changed during solving; result ignored",
    "Palavra-passe do Backup Selado": "Sealed Backup Passphrase",
    "Palavra-passe do selo (KRYPH1:)...": "Seal passphrase (KRYPH1:)...",
    "RESULTADO CIFRADO": "CIPHER RESULT",
    "Refazer (Ctrl+Y)": "Redo (Ctrl+Y)",
    "Remover acentos (Á→A, Ç→C): ON": "Strip accents (Á→A, Ç→C): ON",
    "Remover acentos: OFF (Manter originais)": "Strip accents: OFF (Keep originals)",
    "Renomear": "Rename",
    "Renomear Alfabeto": "Rename Alphabet",
    "Resolver Automaticamente": "Solve Automatically",
    "A resolver...": "Solving...",
    "Restaurar": "Restore",
    "Restaurar Backup Completo": "Restore Full Backup",
    "Restaurar Backup Selado (KRYPH1:)": "Restore Sealed Backup (KRYPH1:)",
    "Restaurar Geral": "Restore Full",
    "Restaurar Selado": "Restore Sealed",
    "Restaurar backup geral?": "Restore full backup?",
    "Restaurar backup selado?": "Restore sealed backup?",
    "Resultado cifrado copiado": "Cipher result copied",
    "Seguinte": "Next",
    "Selar": "Seal",
    "Selar Mensagem": "Seal Message",
    "Selar com Palavra-passe (cifragem autenticada real)": "Seal with Passphrase (real authenticated encryption)",
    "Selar e Exportar": "Seal and Export",
    "Sim, apagar": "Yes, delete",
    "Sobre o KRYPHRASIS": "About KRYPHRASIS",
    "Sobre, Atalhos e Licenças": "About, Shortcuts and Licenses",
    "Substituir": "Replace",
    "Substituir alfabeto?": "Replace alphabet?",
    "Sugerir por Frequência": "Suggest by Frequency",
    "TEXTO CIFRADO": "CIPHER TEXT",
    "TEXTO ORIGINAL": "ORIGINAL TEXT",
    "Texto cifrado colado": "Cipher text pasted",
    "Texto original colado": "Original text pasted",
    "Um token por símbolo (sem espaços internos). Espaços não mapeados usam escape reservado.": "One token per symbol (no internal spaces). Unmapped spaces use a reserved escape.",
    "[OK] Mapeamento Válido": "[OK] Valid Mapping",
    "frase longa e única...": "long, unique passphrase...",
    "letra...": "letter...",
    "palavra-passe do selo...": "seal passphrase...",
    # Contadores (format_count) e frases de erro atribuídas diretamente.
    "token": "token",
    "tokens": "tokens",
    "carácter": "character",
    "caracteres": "characters",
    "token único": "unique token",
    "tokens únicos": "unique tokens",
    "palpite sugerido": "suggested guess",
    "palpites sugeridos": "suggested guesses",
    "palpite resolvido": "solved guess",
    "palpites resolvidos": "solved guesses",
    "símbolo": "symbol",
    "símbolos": "symbols",
    "problema": "problem",
    "problemas": "problems",
    "mapeado": "mapped",
    "mapeados": "mapped",
    "O Modo C abre mensagens seladas (KRYPH1:) criadas em Cifrar → Selar com Palavra-passe.": "Mode C opens sealed messages (KRYPH1:) created in Encrypt → Seal with Passphrase.",
    "Introduza a palavra-passe do selo e prima Decifrar.": "Enter the seal passphrase and press Decrypt.",
    # Fluxos novos: idioma e ficheiros.
    "Mudar idioma agora?": "Change language now?",
    "Mudar o idioma guarda a preferência e reinicia a aplicação para aplicar. Se tiver edições por guardar, guarde-as antes.": "Changing the language saves the preference and restarts the app to apply it. Save any pending edits first.",
    "Reiniciar agora": "Restart now",
    "Mais tarde": "Later",
    "Importar de Ficheiro": "Import from File",
    "Exportar Selado para Ficheiro": "Export Sealed to File",
    "Selecionar Ficheiro": "Select File",
    "Selecionar Pasta": "Select Folder",
    "Ficheiro importado e ativado": "File imported and activated",
    "Backup selado guardado em ficheiro": "Sealed backup saved to file",
    "Não foi possível ler o ficheiro": "Could not read the file",
    "Não foi possível guardar o ficheiro": "Could not save the file",
    "Escolha um ficheiro .json ou .txt com o alfabeto/backup.": "Choose a .json or .txt file with the alphabet/backup.",
    "No Android, escolha uma pasta acessível à aplicação ou use colar texto.": "On Android, pick a folder accessible to the app or use paste instead.",
    "Isto não é um backup selado (KRYPH1:). Para JSON simples use Restaurar Geral.": "This is not a sealed backup (KRYPH1:). For plain JSON use Restore Full.",
    # Mensagens do validador (ValidationResult.summary).
    "Símbolos de origem repetidos (sem distinguir maiúsculas)": "Repeated source symbols (case-insensitive)",
    "Tokens cifrados repetidos": "Repeated cipher tokens",
    "Tokens cifrados não podem conter espaços internos": "Cipher tokens cannot contain internal spaces",
    "Tokens não podem usar os códigos reservados": "Tokens cannot use the reserved codes",
    "Símbolos de origem inválidos (vazios ou com espaços)": "Invalid source symbols (empty or with spaces)",
    "Tokens cifrados não podem ser apenas espaços": "Cipher tokens cannot be only spaces",
    "O alfabeto contém códigos Unicode inválidos para UTF-8": "The alphabet contains Unicode codes invalid for UTF-8",
    # Títulos de popups e modelos (AppPopup/AppButton).
    "Escolha um Alfabeto Guardado": "Choose a Saved Alphabet",
    "Modelos de Cifra Clássicos": "Classic Cipher Presets",
    "Normal (A -> A)": "Normal (A -> A)",
    "Cifra de César (+3)": "Caesar Cipher (+3)",
    "Atbash (A <-> Z)": "Atbash (A <-> Z)",
    "Cole aqui o conteúdo JSON do alfabeto...": "Paste the alphabet JSON content here...",
    "Confirmar": "Confirm",
    "Salvar": "Save",
    "Escreva aqui...": "Write here...",
}

# Padrões para frases dinâmicas (com valores interpolados): aplicados por
# correspondência total quando não há tradução exata no catálogo.
# Strings exatas fora do catálogo principal (erros de módulos core).
CATALOG_EN.update({
    "Palavra-passe incorreta ou mensagem selada adulterada.": "Incorrect passphrase or tampered sealed message.",
    "Este texto não é uma mensagem selada do KRYPHRASIS (KRYPH1:).": "This text is not a KRYPHRASIS sealed message (KRYPH1:).",
    "A palavra-passe do selo não pode estar vazia.": "The seal passphrase cannot be empty.",
    "ATIVO": "ACTIVE",
})

# Strings das funcionalidades novas (cofre cifrado, clássicas, QR, histórico).
CATALOG_EN.update({
    "HISTÓRICO (desativado)": "HISTORY (disabled)",
    "RESULTADO": "RESULT",
    "Remover cifragem do cofre?": "Remove vault encryption?",
    "QR Indisponível": "QR Unavailable",
    "PALAVRA-CHAVE": "KEYWORD",
    "Abrir Ficheiro de Texto": "Open Text File",
    "Repita a palavra-passe": "Repeat the passphrase",
    "Aplicar tamanho de fonte?": "Apply font size?",
    "Palavra-passe do selo (KRYPH2:)...": "Seal passphrase (KRYPH2:)...",
    "Não foi possível remover a cifragem": "Could not remove encryption",
    "Pesquisar alfabeto guardado...": "Search saved alphabet...",
    "Aplicar tema?": "Apply theme?",
    "Escreva ou cole o texto...": "Write or paste the text...",
    "Mostre este código para importar o alfabeto.": "Show this code to import the alphabet.",
    "Guardar Resultado Cifrado": "Save Cipher Result",
    "Sem entradas ainda.": "No entries yet.",
    "Desbloquear Cofre": "Unlock Vault",
    "Não foi possível duplicar": "Could not duplicate",
    "Palavra-passe Mestra": "Master Passphrase",
    "Remover cifragem": "Remove encryption",
    "TEXTO": "TEXT",
    "palavra-chave (ex.: segredo)": "keyword (e.g. secret)",
    "Ctrl+1–5 abas · Ctrl+S guardar · Ctrl+Z anular": "Ctrl+1–5 tabs · Ctrl+S save · Ctrl+Z undo",
    "Texto Conhecido": "Known Plaintext",
    "Guardar Texto Cifrado": "Save Cipher Text",
    "Guardar Resultado": "Save Result",
    "Não foi possível gerar o QR": "Could not generate the QR",
    "Abrir Texto Cifrado": "Open Cipher Text",
    "Ative para guardar aqui as mensagens copiadas/enviadas.": "Enable it to keep copied/sent messages here.",
    "Não foi possível ler o QR": "Could not read the QR",
    "Ler QR de Imagem": "Read QR from Image",
    "Mostrar": "Show",
    "Ocultar": "Hide",
    "As palavras-passe não coincidem.": "Passphrases do not match.",
    "O Modo C abre mensagens seladas (KRYPH2:) criadas em Cifrar → Selar com Palavra-passe.": "Mode C opens sealed messages (KRYPH2:) created in Encrypt → Seal with Passphrase.",
    "Este texto não é uma mensagem selada do KRYPHRASIS (KRYPH1:/KRYPH2:).": "This text is not a KRYPHRASIS sealed message (KRYPH1:/KRYPH2:).",
    "Backup Geral Selado (KRYPH2:)": "Sealed Full Backup (KRYPH2:)",
    "Restaurar Backup Selado (KRYPH2:)": "Restore Sealed Backup (KRYPH2:)",
})

PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r'Modelo César \(\+3\) aplicado e guardado'), "Caesar (+3) model applied and saved"),
    (re.compile(r'Modelo ROT-13 aplicado e guardado'), "ROT-13 model applied and saved"),
    (re.compile(r'Modelo Atbash \(A<->Z\) aplicado e guardado'), "Atbash (A<->Z) model applied and saved"),
    (re.compile(r'Modelo (.*) aplicado e guardado'), r"\1 model applied and saved"),
    (re.compile(r'Alfabeto "(.*)" guardado e ativo'), r'Alphabet "\1" saved and active'),
    (re.compile(r'Alfabeto "(.*)" apagado'), r'Alphabet "\1" deleted'),
    (re.compile(r'Alfabeto "(.*)" ativado'), r'Alphabet "\1" activated'),
    (re.compile(r'Alfabeto "(.*)" importado e ativado'), r'Alphabet "\1" imported and activated'),
    (re.compile(r'(\d+) solved guesses automaticamente; reveja antes de confiar'), r"\1 solved guesses automatically; review before trusting it"),
    (re.compile(r'(\d+) suggested guesses; reveja e ajuste'), r"\1 suggested guesses; review and adjust"),
    (re.compile(r'Exportar Alfabeto: (.*)'), r"Export Alphabet: \1"),
    (re.compile(r'Alfabeto: "(.*)" — Escolher'), r'Alphabet: "\1" — Choose'),
    (re.compile(r'Escreva o novo nome para "(.*)":'), r'Write the new name for "\1":'),
    (re.compile(r'Tem a certeza de que quer apagar o alfabeto "(.*)"\?\nPoderá anulá-lo depois com Anular \(Ctrl\+Z\)\.'), r'Are you sure you want to delete alphabet "\1"?\nYou can undo it later with Undo (Ctrl+Z).'),
    (re.compile(r"Já existe um alfabeto com o nome \"(.*)\"\."), r'An alphabet named "\1" already exists.'),
    (re.compile(r'Já existe um alfabeto chamado "(.*)"\. O conteúdo guardado desse alfabeto será substituído\.'), r'An alphabet named "\1" already exists. Its saved content will be replaced.'),
    (re.compile(r"Não foi possível (?:aceder|acessar) à área de transferência: (.*)"), r"Could not access the clipboard: \1"),
    (re.compile(r"Não foi possível resolver: (.*)"), r"Could not solve: \1"),
    (re.compile(r"Não foi possível salvar os dados:\n(.*)"), r"Could not save data:\n\1"),
    (re.compile(r"Não é possível salvar um alfabeto com erros:\n(.*)"), r"Cannot save an alphabet with errors:\n\1"),
    (re.compile(r"Corrija o alfabeto ativo no separador 'Alfabeto': (.*)"), r"Fix the active alphabet in the 'Alphabet' tab: \1"),
    (re.compile(r"Corrija o alfabeto antes de o exportar: (.*)"), r"Fix the alphabet before exporting it: \1"),
    (re.compile(r"Ficheiro de persistência local: (.*)"), r"Local persistence file: \1"),
    (re.compile(r"FREQUÊNCIAS: (.*)"), r"FREQUENCIES: \1"),
    (re.compile(r"Página (\d+)/(\d+)"), r"Page \1/\2"),
    (re.compile(r"ALFABETOS GUARDADOS \((\d+)\)"), r"SAVED ALPHABETS (\1)"),
    (re.compile(r"\[OK\] (.*)"), r"[OK] \1"),
    (re.compile(r"\[!\] (\d+): (.*)"), r"[!] \1: \2"),
    (re.compile(r"\[!\] (\d+) erros"), r"[!] \1 errors"),
    (re.compile(r"Mapeamento válido \((\d+) símbolos\)"), r"Valid mapping (\1 symbols)"),
    (re.compile(r"Tokens cifrados repetidos: (.*)"), r"Repeated cipher tokens: \1"),
    (re.compile(r"Tokens não podem usar os códigos reservados (.*) ou (.*)"), r"Tokens cannot use the reserved codes \1 or \2"),
    (re.compile(r'A chave JSON "(.*)" aparece mais de uma vez\.'), r'The JSON key "\1" appears more than once.'),
    (re.compile(r'Há alfabetos com o nome normalizado "(.*)" repetido\.'), r'There are alphabets with the repeated normalized name "\1".'),
    (re.compile(r'Há alfabetos locais com o nome normalizado "(.*)" repetido\.'), r'There are local alphabets with the repeated normalized name "\1".'),
    (re.compile(r'Há mais de um alfabeto com o nome normalizado "(.*)"\.'), r'There is more than one alphabet with the normalized name "\1".'),
    (re.compile(r'Há palpites com o nome normalizado "(.*)" repetido no ficheiro\.'), r'There are guesses with the repeated normalized name "\1" in the file.'),
    (re.compile(r'O alfabeto "(.*)" contém texto inválido para UTF-8\.'), r'Alphabet "\1" contains text invalid for UTF-8.'),
    (re.compile(r'O alfabeto "(.*)" contém texto inválido\.'), r'Alphabet "\1" contains invalid text.'),
    (re.compile(r'Palpite inválido no alfabeto "(.*)"\.'), r'Invalid guess in alphabet "\1".'),
    (re.compile(r'Palpites inválidos ou órfãos no alfabeto "(.*)"\.'), r'Invalid or orphan guesses in alphabet "\1".'),
    (re.compile(r'o alfabeto "(.*)" contém valores inválidos e foi ignorado'), r'alphabet "\1" contains invalid values and was ignored'),
    (re.compile(r'palpites inválidos ou órfãos em "(.*)" foram ignorados'), r'invalid or orphan guesses in "\1" were ignored'),
    (re.compile(r'um palpite inválido em "(.*)" foi ignorado'), r'an invalid guess in "\1" was ignored'),
    (re.compile(r'Falha ao persistir dados no disco: (.*)'), r'Failed to persist data to disk: \1'),
    (re.compile(r'Os dados contêm valores que não podem ser gravados: (.*)'), r'The data contains values that cannot be saved: \1'),
    (re.compile(r'A versão (.*) dos dados locais não é suportada; o ficheiro está protegido contra reescrita\.'), r'Local data version \1 is not supported; the file is protected against rewriting.'),
    (re.compile(r'Versão de backup não suportada: (.*)\.'), r'Unsupported backup version: \1.'),
    (re.compile(r"Parte do ficheiro local não pôde ser lida\. Revise os alfabetos disponíveis e, se necessário, restaure um backup no separador Cofre antes de fazer alterações\.\n\nDetalhe: (.*)"), r"Part of the local file could not be read. Review the available alphabets and, if needed, restore a backup in the Vault tab before making changes.\n\nDetail: \1"),
    (re.compile(r"Não foi possível guardar a gravação anterior"), "Could not save the previous write"),
    (re.compile(r"Fonte de símbolos em falta: (.*)"), r"Symbol font missing: \1"),
    (re.compile(r"ATIVO: (.*)"), r"ACTIVE: \1"),
]

_current_language = "pt"


def available_languages() -> tuple[str, ...]:
    return ("pt", "en")


def set_language(language: str) -> str:
    """Fixa o idioma ativo; valores desconhecidos caem para português."""
    global _current_language
    _current_language = language if language in available_languages() else "pt"
    return _current_language


def get_language() -> str:
    return _current_language


def other_language(language: str | None = None) -> str:
    current = language or _current_language
    return "en" if current == "pt" else "pt"


def tr(text: str) -> str:
    """Traduz uma string do português-base para o idioma ativo.

    Correspondência exata no catálogo primeiro; depois os padrões
    dinâmicos (frases com valores interpolados). Sem correspondência,
    devolve o texto original.
    """
    if _current_language != "en":
        return text
    exact = CATALOG_EN.get(text)
    if exact is not None:
        return exact
    for pattern, replacement in PATTERNS:
        match = pattern.fullmatch(text)
        if match:
            return match.expand(replacement)
    return text
