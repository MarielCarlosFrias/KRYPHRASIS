"""Localização da interface (português/inglês).

As strings da app são escritas em português europeu no código-fonte e
traduzidas aqui por correspondência exata, nos funnels centrais de UI
(`make_label`, `AppButton`, `AppTextInput`, diálogos, toasts). O idioma
é uma preferência persistida (`language`: "pt"|"en") aplicada no
arranque; mudar de idioma guarda a preferência e reinicia a app no
desktop (no Android pede reinício manual), porque todos os ecrãs são
construídos uma única vez.

Strings dinâmicas com valores interpolados (ex.: nomes de alfabetos em
frases) não são traduzidas por esta via e ficam no idioma base —
_limitação conhecida e aceite_, coberta pelo fallback em `tr`.
"""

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
    """Traduz uma string estática do português-base para o idioma ativo."""
    if _current_language == "en":
        return CATALOG_EN.get(text, text)
    return text
