"""Tela de Gerenciamento e Armazenamento de Alfabetos (Cofre)."""
import os
import sys
from pathlib import Path

from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView
from kivy.utils import platform

from core import __version__
from core.constants import SECURITY_NOTICE
from core.i18n import get_language, other_language, tr
from core.secure_cipher import is_sealed_token
from ui.components.buttons import AppButton
from ui.components.dialogs import (
    show_confirm_dialog,
    show_file_picker,
    show_info_dialog,
    show_input_dialog,
    show_json_dialog,
)
from ui.components.inputs import AppTextInput
from ui.theme import THEME, apply_surface, format_count, make_label, make_wrapping_label


class VaultScreen(Screen):
    """Tela para salvar, carregar, renomear, excluir, importar e exportar alfabetos."""

    def __init__(self, app_controller, **kwargs):
        super().__init__(**kwargs)
        self.app = app_controller
        self._rendered_state = None
        self._last_active_name = app_controller.active_alphabet_name
        self._build_ui()
        Window.bind(width=self._on_window_width)

    def _build_ui(self):
        scroll = ScrollView(bar_width=dp(6), scroll_type=["bars", "content"])
        body = BoxLayout(
            orientation="vertical",
            padding=[dp(12), dp(10)],
            spacing=dp(12),
            size_hint_y=None,
        )
        body.bind(minimum_height=body.setter("height"))

        # 1. Card para Salvar o Alfabeto Atual
        save_card = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            height=dp(110),
            padding=[dp(12), dp(10)],
            spacing=dp(8),
        )
        apply_surface(save_card, THEME["bg_surface"], radius=10, outline_color=THEME["border"])

        save_card.add_widget(
            make_label("GUARDAR O ALFABETO ATUAL", height=24, color=THEME["text_primary"], font_size=13, bold=True)
        )

        save_bar = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        self.name_input = AppTextInput(
            text=self.app.active_alphabet_name,
            hint="Nome para o novo alfabeto...",
            height=48,
            font_size=13,
        )
        self.name_input.multiline = False

        save_btn = AppButton(text="Guardar", icon_name="save", variant="primary", height=48, font_size=13, size_hint_x=0.35)
        save_btn.bind(on_release=lambda *_: self._save_alphabet())
        save_bar.add_widget(self.name_input)
        save_bar.add_widget(save_btn)
        save_card.add_widget(save_bar)

        body.add_widget(save_card)

        # 2. Portabilidade Individual e Backup Completo com Ícones
        self.portability_grid = GridLayout(
            cols=2 if Window.width < dp(560) else 4,
            size_hint_y=None,
            height=dp(104) if Window.width < dp(560) else dp(48),
            spacing=dp(8),
        )
        btn_export = AppButton(text="Exportar JSON", icon_name="upload", variant="indigo", height=48, font_size=11)
        btn_export.bind(on_release=lambda *_: self._export_active_json())

        btn_import = AppButton(text="Importar JSON", icon_name="download", variant="secondary", height=48, font_size=11)
        btn_import.bind(on_release=lambda *_: self._open_import_dialog())

        btn_full_backup = AppButton(text="Backup Geral", icon_name="vault", variant="secondary", height=48, font_size=11)
        btn_full_backup.bind(on_release=lambda *_: self._export_full_backup())

        btn_restore_backup = AppButton(text="Restaurar Geral", icon_name="refresh", variant="secondary", height=48, font_size=11)
        btn_restore_backup.bind(on_release=lambda *_: self._open_restore_backup_dialog())

        self.portability_grid.add_widget(btn_export)
        self.portability_grid.add_widget(btn_import)
        self.portability_grid.add_widget(btn_full_backup)
        self.portability_grid.add_widget(btn_restore_backup)
        body.add_widget(self.portability_grid)

        btn_security = AppButton(
            text="Modelo de segurança — limitações desta cifra",
            icon_name="vault", variant="ghost", height=40, font_size=11,
        )
        btn_security.bind(on_release=lambda *_: self._show_security_notice())
        body.add_widget(btn_security)

        sealed_grid = GridLayout(cols=2, size_hint_y=None, height=dp(48), spacing=dp(8))
        btn_export_sealed = AppButton(
            text="Backup Selado", icon_name="lock", variant="emerald_subtle", height=48, font_size=11
        )
        btn_export_sealed.bind(on_release=lambda *_: self._open_export_sealed_dialog())
        btn_restore_sealed = AppButton(
            text="Restaurar Selado", icon_name="vault", variant="secondary", height=48, font_size=11
        )
        btn_restore_sealed.bind(on_release=lambda *_: self._open_restore_sealed_dialog())
        sealed_grid.add_widget(btn_export_sealed)
        sealed_grid.add_widget(btn_restore_sealed)
        body.add_widget(sealed_grid)

        btn_about = AppButton(
            text="Sobre, Atalhos e Licenças",
            variant="ghost", height=40, font_size=11,
        )
        btn_about.bind(on_release=lambda *_: self._show_about_dialog())
        body.add_widget(btn_about)

        file_grid = GridLayout(cols=2, size_hint_y=None, height=dp(48), spacing=dp(8))
        btn_import_file = AppButton(
            text="Importar de Ficheiro", icon_name="download", variant="secondary", height=48, font_size=11
        )
        btn_import_file.bind(on_release=lambda *_: self._open_import_file_dialog())
        btn_export_file = AppButton(
            text="Exportar Selado para Ficheiro", icon_name="upload", variant="emerald_subtle", height=48, font_size=11
        )
        btn_export_file.bind(on_release=lambda *_: self._open_export_file_dialog())
        file_grid.add_widget(btn_import_file)
        file_grid.add_widget(btn_export_file)
        body.add_widget(file_grid)

        btn_language = AppButton(
            text="Idioma / Language (reinicia para aplicar)",
            variant="ghost", height=40, font_size=11,
        )
        btn_language.bind(on_release=lambda *_: self._open_language_dialog())
        body.add_widget(btn_language)

        # 3. Lista de Alfabetos Guardados
        self.alphabets_header = make_label(
            "ALFABETOS GUARDADOS (0)", height=28, color=THEME["text_primary"], font_size=13, bold=True
        )
        body.add_widget(self.alphabets_header)

        self.cards_container = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=dp(10),
        )
        self.cards_container.bind(minimum_height=self.cards_container.setter("height"))
        body.add_widget(self.cards_container)

        # 4. Informação do Arquivo de Dados
        self.file_info_label = make_wrapping_label(
            f"Ficheiro de persistência local: {self.app.storage_file_path.name}",
            color=THEME["text_secondary"],
            font_size=10,
        )
        body.add_widget(self.file_info_label)

        scroll.add_widget(body)
        self.add_widget(scroll)

    def _on_window_width(self, _window=None, width=None):
        current_width = Window.width if width is None else width
        compact = current_width < dp(560)
        self.portability_grid.cols = 2 if compact else 4
        self.portability_grid.height = dp(104 if compact else 48)

    def refresh_list(self):
        """Atualiza cartões só quando os dados mudam e preserva o nome digitado."""
        active = self.app.active_alphabet_name
        saved = {name: dict(mapping) for name, mapping in self.app.saved_alphabets.items()}
        if active in saved:
            saved[active] = dict(self.app.mapping)
        state = (active, saved)
        if state == self._rendered_state:
            return

        previous_active = self._last_active_name
        if not self.name_input.text.strip() or self.name_input.text == previous_active:
            self.name_input.text = active
        self._last_active_name = active
        self.cards_container.clear_widgets()
        self.alphabets_header.text = tr(f"ALFABETOS GUARDADOS ({len(saved)})")

        for name, mapping in saved.items():
            is_active = (name == active)
            card = BoxLayout(
                orientation="vertical",
                size_hint_y=None,
                height=dp(118),
                padding=[dp(12), dp(10)],
                spacing=dp(8),
            )
            border_color = THEME["emerald"] if is_active else THEME["border"]
            apply_surface(card, THEME["bg_surface"], radius=10, outline_color=border_color, outline_width=1.2 if is_active else 1.0)

            # Cabeçalho do Card
            header_row = BoxLayout(size_hint_y=None, height=dp(26), spacing=dp(8))
            title_text = f"[ATIVO] {name}" if is_active else name
            lbl_name = make_label(
                title_text,
                height=26,
                color=THEME["emerald"] if is_active else THEME["text_primary"],
                font_size=14,
                bold=True,
            )
            lbl_name.shorten = True
            lbl_name.shorten_from = "right"
            header_row.add_widget(lbl_name)

            lbl_count = make_label(
                format_count(len(mapping), "símbolo", "símbolos"),
                height=26,
                color=THEME["text_secondary"],
                font_size=11,
                halign="right",
            )
            header_row.add_widget(lbl_count)
            card.add_widget(header_row)

            # Barra de Ações do Alfabeto
            btn_grid = GridLayout(cols=4, size_hint_y=None, height=dp(48), spacing=dp(6))

            # 1. Ativar
            btn_activate = AppButton(
                text="Ativo" if is_active else "Ativar",
                variant="primary" if is_active else "secondary",
                height=48,
                font_size=11,
                disabled=is_active,
            )
            btn_activate.bind(on_release=lambda _b, n=name: self._activate_alphabet(n))
            btn_grid.add_widget(btn_activate)

            # 2. Renomear
            btn_rename = AppButton(text="Renomear", variant="secondary", height=48, font_size=11)
            btn_rename.bind(on_release=lambda _b, n=name: self._open_rename_dialog(n))
            btn_grid.add_widget(btn_rename)

            # 3. Exportar
            btn_exp = AppButton(text="Exportar", variant="indigo", height=48, font_size=11)
            btn_exp.bind(on_release=lambda _b, n=name: self._export_single_json(n))
            btn_grid.add_widget(btn_exp)

            # 4. Apagar (com diálogo de confirmação seguro!)
            btn_del = AppButton(text="Apagar", variant="danger", height=48, font_size=11)
            btn_del.bind(on_release=lambda _b, n=name: self._confirm_delete(n))
            btn_grid.add_widget(btn_del)

            card.add_widget(btn_grid)
            self.cards_container.add_widget(card)
        self._rendered_state = state

    def _save_alphabet(self):
        new_name = self.name_input.text.strip()
        if not new_name:
            show_info_dialog("Nome Obrigatório", "Escreva um nome para guardar o alfabeto.")
            return
        if new_name in self.app.saved_alphabets and new_name != self.app.active_alphabet_name:
            show_confirm_dialog(
                "Substituir alfabeto?",
                f'Já existe um alfabeto chamado "{new_name}". O conteúdo guardado desse alfabeto será substituído.',
                on_confirm=lambda: self._perform_save(new_name),
                confirm_text="Substituir",
                is_danger=True,
            )
            return
        self._perform_save(new_name)

    def _perform_save(self, name: str):
        error = self.app.save_named_alphabet(name)
        if error:
            # O rascunho do nome é necessário para corrigir ou tentar novamente.
            show_info_dialog("Erro ao Guardar", error)
            return
        self.refresh_list()
        self.app.notify(f'Alfabeto "{name}" guardado e ativo')

    def _activate_alphabet(self, name: str):
        error = self.app.load_alphabet(name)
        self.refresh_list()
        if error:
            show_info_dialog("Não foi possível ativar", error)
        else:
            self.app.notify(f'Alfabeto "{name}" ativado')

    def _open_rename_dialog(self, old_name: str):
        def _on_confirm(new_name: str):
            error = self.app.rename_alphabet(old_name, new_name)
            if error:
                return error
            self.refresh_list()
            return None

        show_input_dialog(
            title="Renomear Alfabeto",
            prompt=f'Escreva o novo nome para "{old_name}":',
            default_text=old_name,
            on_confirm=_on_confirm,
        )

    def _confirm_delete(self, name: str):
        if len(self.app.saved_alphabets) <= 1:
            show_info_dialog(
                "Ação Bloqueada",
                "Não é possível apagar o único alfabeto existente. A aplicação precisa de pelo menos um alfabeto.",
            )
            return

        def _do_delete():
            error = self.app.delete_alphabet(name)
            self.refresh_list()
            if error:
                show_info_dialog("Não foi possível apagar", error)
            else:
                self.app.notify(f'Alfabeto "{name}" apagado')

        show_confirm_dialog(
            title="Confirmar Remoção",
            message=f'Tem a certeza de que quer apagar o alfabeto "{name}"?\nPoderá anulá-lo depois com Anular (Ctrl+Z).',
            on_confirm=_do_delete,
            confirm_text="Sim, apagar",
            is_danger=True,
        )

    def _show_security_notice(self):
        """Mostra o modelo de segurança real: isto é um enigma, não cofre."""
        show_info_dialog("Modelo de Segurança", SECURITY_NOTICE)

    def _show_about_dialog(self):
        show_info_dialog(
            "Sobre o KRYPHRASIS",
            f"Versão {__version__}\n"
            "Cifras de substituição e cryptanalysis, 100% locais.\n\n"
            "Atalhos: Ctrl+1–4 mudam de separador · Ctrl+S guarda já · "
            "Ctrl+Z anula · Ctrl+Y refaz.\n\n"
            "Licenças: aplicação sob MIT (ver LICENSE). Fonte Symbola "
            "bundled nos termos de assets/fonts/LICENSE-Symbola.txt.",
        )

    def _open_export_sealed_dialog(self):
        def _confirm(passphrase: str) -> str | None:
            if len(passphrase) < 8:
                return "Use uma palavra-passe de pelo menos 8 caracteres."
            try:
                sealed = self.app.export_sealed_full_backup(passphrase)
            except (TypeError, ValueError) as exc:
                return str(exc)
            self._show_export_dialog("Backup Geral Selado (KRYPH1:)", sealed)
            return None

        show_input_dialog(
            "Backup Selado",
            "Palavra-passe do backup (mín. 8 caracteres):",
            "",
            _confirm,
            confirm_text="Selar e Exportar",
            hint="frase longa e única...",
        )

    # ----------------- Idioma -----------------
    def _open_language_dialog(self):
        target = other_language(get_language())
        show_confirm_dialog(
            "Mudar idioma agora?",
            "Mudar o idioma guarda a preferência e reinicia a aplicação "
            "para aplicar. Se tiver edições por guardar, guarde-as antes.",
            on_confirm=lambda: self._change_language(target),
            confirm_text="Reiniciar agora",
        )

    def _change_language(self, language: str):
        self.app.set_preference("language", language)
        self.app.flush_autosave(show_errors=False)
        if platform == "android":
            self.app.notify("Idioma guardado; reabra a aplicação para aplicar")
            return
        os.execv(sys.executable, [sys.executable, *sys.argv])

    # ----------------- Ficheiros -----------------
    def _open_import_file_dialog(self):
        show_file_picker(
            "Selecionar Ficheiro",
            lambda path: self._import_from_path(path),
            filters=[("Texto/JSON", ["*.json", "*.txt"])],
        )

    def _import_from_path(self, path: str):
        try:
            text = Path(path).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            show_info_dialog("Não foi possível ler o ficheiro", str(exc))
            return
        self._handle_imported_file_text(text)

    def _handle_imported_file_text(self, text: str):
        """Roteia conteúdo de ficheiro: selo, backup completo ou alfabeto."""
        stripped = text.strip()
        if is_sealed_token(stripped):
            def _confirm(passphrase: str) -> str | None:
                return self._restore_sealed_with_passphrase(stripped, passphrase)

            show_input_dialog(
                "Palavra-passe do Backup Selado",
                "Palavra-passe com que o backup foi selado:",
                "",
                _confirm,
                confirm_text="Restaurar",
                hint="palavra-passe do selo...",
            )
            return
        try:
            kind = self.app.classify_import_text(stripped)
        except ValueError as exc:
            show_info_dialog("Não foi possível ler o ficheiro", str(exc))
            return
        if kind == "backup":
            show_confirm_dialog(
                "Restaurar backup geral?",
                "A restauração substituirá toda a coleção atual pela do ficheiro.",
                on_confirm=lambda: self._restore_backup_text(stripped),
                confirm_text="Continuar",
                is_danger=True,
            )
            return
        error = self.app.import_json_alphabet(stripped)
        if error:
            show_info_dialog("Não foi possível ler o ficheiro", error)
            return
        self.refresh_list()
        self.app.notify("Ficheiro importado e ativado")

    def _restore_backup_text(self, text: str):
        error = self.app.restore_full_backup_json(text)
        if error:
            show_info_dialog("Não foi possível ler o ficheiro", error)
            return
        self.refresh_list()
        self.app.notify("Backup geral restaurado com sucesso")

    def _open_export_file_dialog(self):
        def _confirm(passphrase: str) -> str | None:
            if len(passphrase) < 8:
                return "Use uma palavra-passe de pelo menos 8 caracteres."
            try:
                sealed = self.app.export_sealed_full_backup(passphrase)
            except (TypeError, ValueError) as exc:
                return str(exc)
            show_file_picker(
                "Selecionar Pasta",
                lambda path: self._write_export_file(path, sealed),
                save_mode=True,
                default_filename="kryphrasis_backup_selado.txt",
            )
            return None

        show_input_dialog(
            "Backup Selado",
            "Palavra-passe do backup (mín. 8 caracteres):",
            "",
            _confirm,
            confirm_text="Selar e Exportar",
            hint="frase longa e única...",
        )

    def _write_export_file(self, path: str, content: str) -> None:
        try:
            Path(path).write_text(content, encoding="utf-8")
        except OSError as exc:
            show_info_dialog("Não foi possível guardar o ficheiro", str(exc))
            return
        self.app.notify("Backup selado guardado em ficheiro")

    def _restore_sealed_with_passphrase(self, token: str, passphrase: str) -> str | None:
        error = self.app.restore_sealed_backup(token, passphrase)
        if error:
            return error
        self.refresh_list()
        self.app.notify("Backup selado restaurado com sucesso")
        return None

    def _open_restore_sealed_dialog(self):
        show_confirm_dialog(
            "Restaurar backup selado?",
            "A restauração substituirá toda a coleção atual pela do "
            "backup selado. Exporte um backup primeiro se quiser "
            "conservar os dados atuais.",
            on_confirm=self._show_restore_sealed_json_dialog,
            confirm_text="Continuar",
            is_danger=True,
        )

    def _show_restore_sealed_json_dialog(self):
        def _on_import(text: str):
            stripped = text.strip()
            if not is_sealed_token(stripped):
                return ("Isto não é um backup selado (KRYPH1:). "
                        "Para JSON simples use Restaurar Geral.")

            def _confirm(passphrase: str) -> str | None:
                return self._restore_sealed_with_passphrase(stripped, passphrase)

            show_input_dialog(
                "Palavra-passe do Backup Selado",
                "Palavra-passe com que o backup foi selado:",
                "",
                _confirm,
                confirm_text="Restaurar",
                hint="palavra-passe do selo...",
            )
            return None

        show_json_dialog(
            title="Restaurar Backup Selado (KRYPH1:)",
            initial_text="",
            mode="import",
            on_import=_on_import,
        )

    def _show_export_dialog(self, title: str, payload: str):
        show_json_dialog(
            title=title,
            initial_text=payload,
            mode="export",
            on_copied=lambda: self.app.notify("JSON copiado"),
        )

    def _export_active_json(self):
        try:
            payload = self.app.export_active_json()
        except (TypeError, ValueError) as exc:
            show_info_dialog("Não foi possível exportar", str(exc))
            return
        self._show_export_dialog(f"Exportar Alfabeto: {self.app.active_alphabet_name}", payload)

    def _export_single_json(self, name: str):
        try:
            payload = self.app.export_alphabet_json(name)
        except (TypeError, ValueError) as exc:
            show_info_dialog("Não foi possível exportar", str(exc))
            return
        self._show_export_dialog(f"Exportar Alfabeto: {name}", payload)

    def _export_full_backup(self):
        try:
            payload = self.app.export_full_backup_json()
        except (TypeError, ValueError) as exc:
            show_info_dialog("Não foi possível exportar", str(exc))
            return
        self._show_export_dialog("Backup Geral (Todos os Alfabetos)", payload)

    def _open_import_dialog(self):
        def _on_import(json_text: str):
            error = self.app.import_json_alphabet(json_text)
            if error:
                return error
            self.refresh_list()
            self.app.notify(f'Alfabeto "{self.app.active_alphabet_name}" importado e ativado')
            return None

        show_json_dialog(
            title="Importar Alfabeto via JSON",
            initial_text="",
            mode="import",
            on_import=_on_import,
        )

    def _open_restore_backup_dialog(self):
        show_confirm_dialog(
            "Restaurar backup geral?",
            "A restauração substituirá toda a coleção atual. Exporte um Backup Geral primeiro se quiser conservar os dados atuais.",
            on_confirm=self._show_restore_json_dialog,
            confirm_text="Continuar",
            is_danger=True,
        )

    def _show_restore_json_dialog(self):
        def _on_restore(json_text: str):
            error = self.app.restore_full_backup_json(json_text)
            if error:
                return error
            self.refresh_list()
            self.app.notify("Backup geral restaurado com sucesso")
            return None

        show_json_dialog(
            title="Restaurar Backup Completo",
            initial_text="",
            mode="import",
            on_import=_on_restore,
        )
