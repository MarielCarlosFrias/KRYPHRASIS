"""Persistência JSON atômica, transacional e compatível do KRYPHRASIS."""
import hashlib
import importlib
import json
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from core.cipher import generate_identity_mapping
from core.secure_cipher import decrypt_with_passphrase, encrypt_with_passphrase
from core.validator import contains_surrogate, inspect_mapping

Alphabets = dict[str, dict[str, str]]
Guesses = dict[str, dict[str, str]]
Preferences = dict[str, object]

# Tipo canónico dos backups completos; o nome antigo continua a ser
# aceite na importação para não órfãos de backups anteriores à renomeação.
BACKUP_TYPE = "kryphrasis_full_backup"
LEGACY_BACKUP_TYPE = "secretspeaks_full_backup"
ACCEPTED_BACKUP_TYPES = frozenset({BACKUP_TYPE, LEGACY_BACKUP_TYPE})

# Envelope do cofre cifrado em repouso (v3): o ficheiro guarda apenas um
# selo KRYPH2 do snapshot v2 completo. Sem a palavra-passe mestra, load()
# devolve a coleção vazia e marca needs_passphrase (nunca sobrescreve).
ENCRYPTED_VAULT_TYPE = "kryphrasis_encrypted_vault"
ENCRYPTED_VAULT_VERSION = 3


def _reject_duplicate_json_keys(pairs):
    """Impede que o parser descarte silenciosamente entradas repetidas."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'A chave JSON "{key}" aparece mais de uma vez.')
        result[key] = value
    return result


def _parse_json(text: str):
    """Interpreta JSON sem duplicados nem falhas por aninhamento extremo."""
    try:
        return json.loads(text, object_pairs_hook=_reject_duplicate_json_keys)
    except RecursionError as exc:
        raise ValueError("O JSON excede a profundidade de aninhamento suportada.") from exc


class StorageConflictError(IOError):
    """O ficheiro mudou desde a última leitura desta instância."""


class UnsupportedStorageVersionError(IOError):
    """Uma versão desconhecida está protegida contra reescrita."""


class AlphabetRepository:
    """Lê e grava snapshots com deteção de conflitos e substituição atômica."""

    def __init__(self, file_path: Path):
        self.file_path = Path(file_path)
        self.saved_guesses: Guesses = {}
        self.saved_prefs: Preferences = {}
        self.saved_metadata: dict[str, dict[str, str]] = {}
        self.needs_passphrase: bool = False
        self._vault_passphrase: str | None = None
        self.last_load_error: str | None = None
        self._read_only_reason: str | None = None
        self._signature_known = False
        self._disk_signature: str | None = None
        try:
            self._disk_signature = self._current_signature()
            self._signature_known = True
        except OSError as exc:
            # Sem assinatura inicial não é seguro permitir um save() direto: o
            # ficheiro pode reaparecer ou voltar a ser legível antes da escrita.
            self._read_only_reason = (
                "Não foi possível verificar o ficheiro local; os dados estão "
                "protegidos contra gravação até uma leitura ou restauração explícita."
            )
            self.last_load_error = f"{self._read_only_reason} {exc}"

    @staticmethod
    def _digest(data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()

    def _current_signature(self) -> str | None:
        try:
            return self._digest(self.file_path.read_bytes())
        except FileNotFoundError:
            return None

    @staticmethod
    def _valid_unicode(value: str) -> bool:
        return not contains_surrogate(value)

    @staticmethod
    def _validate_snapshot_for_save(saved: Alphabets, guesses) -> None:
        """Não gravar estados que load() descartaria ou protegeria depois."""
        if not isinstance(saved, dict):
            raise ValueError("A coleção de alfabetos a gravar é inválida.")
        normalized_saved = {}
        for name, mapping in saved.items():
            if (
                not isinstance(name, str)
                or not name.strip()
                or not AlphabetRepository._valid_unicode(name)
                or not isinstance(mapping, dict)
            ):
                raise ValueError("Há um nome ou mapeamento inválido na coleção a gravar.")
            normalized_name = name.strip()
            if normalized_name in normalized_saved:
                raise ValueError(
                    f'Há alfabetos com o nome normalizado "{normalized_name}" repetido.'
                )
            if not all(
                isinstance(key, str)
                and isinstance(value, str)
                and AlphabetRepository._valid_unicode(key)
                and AlphabetRepository._valid_unicode(value)
                for key, value in mapping.items()
            ):
                raise ValueError(f'O alfabeto "{normalized_name}" contém texto inválido.')
            normalized_saved[normalized_name] = mapping
        AlphabetRepository._clean_guesses(guesses, normalized_saved, strict=True)

    @staticmethod
    def _clean_guesses(
        raw_guesses,
        saved: Alphabets,
        strict: bool = False,
        issues: list[str] | None = None,
    ) -> Guesses:
        """Lê palpites e reporta qualquer descarte no carregamento não estrito."""
        clean: Guesses = {}
        if raw_guesses is None:
            return clean
        if not isinstance(raw_guesses, dict):
            if strict:
                raise ValueError("A coleção de palpites do backup é inválida.")
            if issues is not None:
                issues.append("a coleção de palpites inválida foi ignorada")
            return clean

        seen_names = set()
        for raw_name, guesses in raw_guesses.items():
            name = raw_name.strip() if isinstance(raw_name, str) else raw_name
            if (
                not isinstance(name, str)
                or name not in saved
                or not isinstance(guesses, dict)
            ):
                if strict:
                    raise ValueError(f'Palpites inválidos ou órfãos no alfabeto "{raw_name}".')
                if issues is not None:
                    issues.append(f'palpites inválidos ou órfãos em "{raw_name}" foram ignorados')
                continue
            if name in seen_names:
                raise ValueError(
                    f'Há palpites com o nome normalizado "{name}" repetido no ficheiro.'
                )
            seen_names.add(name)

            values = {}
            for token, value in guesses.items():
                valid = (
                    isinstance(token, str)
                    and token
                    and not any(char.isspace() for char in token)
                    and isinstance(value, str)
                    and value
                    and AlphabetRepository._valid_unicode(token)
                    and AlphabetRepository._valid_unicode(value)
                )
                if not valid:
                    if strict:
                        raise ValueError(f'Palpite inválido no alfabeto "{name}".')
                    if issues is not None:
                        issues.append(f'um palpite inválido em "{name}" foi ignorado')
                    continue
                values[token] = value
            if values:
                clean[name] = values
        return clean

    @staticmethod
    def _clean_metadata(raw_metadata, saved: Alphabets) -> dict[str, dict[str, str]]:
        """Metadados {nome: {created, modified}} tolerantes e só de strings."""
        clean: dict[str, dict[str, str]] = {}
        if not isinstance(raw_metadata, dict):
            return clean
        for raw_name, raw_entry in raw_metadata.items():
            if not isinstance(raw_name, str):
                continue
            name = raw_name.strip()
            if name not in saved or not isinstance(raw_entry, dict):
                continue
            entry = {}
            for field in ("created", "modified"):
                value = raw_entry.get(field)
                if isinstance(value, str) and value and AlphabetRepository._valid_unicode(value):
                    entry[field] = value
            if entry:
                clean[name] = entry
        return clean

    def _encrypted_envelope(self) -> dict | None:
        """Envelope v3 se o ficheiro atual for um cofre cifrado, senão None."""
        try:
            payload = _parse_json(self.file_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, ValueError):
            return None
        if isinstance(payload, dict) and payload.get("type") == ENCRYPTED_VAULT_TYPE:
            return payload
        return None

    @property
    def is_encrypted(self) -> bool:
        """True se o cofre em disco está cifrado com palavra-passe mestra."""
        return self.needs_passphrase or self._vault_passphrase is not None

    def enable_encryption(self, passphrase: str) -> None:
        """Liga a cifragem em repouso: save() passa a gravar o envelope v3"""
        if not passphrase:
            raise ValueError("A palavra-passe mestra não pode estar vazia.")
        self._vault_passphrase = passphrase

    def disable_encryption(self) -> None:
        """Desliga a cifragem em repouso (o próximo save() grava em claro)."""
        self._vault_passphrase = None

    def unlock(self, passphrase: str) -> tuple[Alphabets, str]:
        """Abre um cofre v3, carrega o snapshot e volta a selar em disco.

        O texto claro só existe em memória e no instante da troca
        temporária de ficheiro; qualquer falha repõe o envelope original.
        """
        envelope = self._encrypted_envelope()
        if envelope is None:
            raise ValueError("O ficheiro local não é um cofre cifrado.")
        token = envelope.get("payload")
        if not isinstance(token, str) or not token:
            raise ValueError("O cofre cifrado está corrompido.")
        plaintext = decrypt_with_passphrase(token, passphrase)  # ValueError se errada
        inner = _parse_json(plaintext)  # valida antes de tocar no disco
        if not isinstance(inner, dict):
            raise ValueError("O cofre cifrado está corrompido.")
        original = self.file_path.read_bytes()
        try:
            self.file_path.write_bytes(plaintext.encode("utf-8"))
            self._vault_passphrase = passphrase
            self.needs_passphrase = False
            self._read_only_reason = None
            saved, active = self.load()
            self.save(saved, active, dict(self.saved_guesses), dict(self.saved_prefs),
                        allow_unsupported=True)
            result = (saved, active)
        except Exception:
            self._vault_passphrase = None
            self.file_path.write_bytes(original)
            self._disk_signature = self._digest(original)
            self._signature_known = True
            self.needs_passphrase = True
            self._read_only_reason = (
                "O cofre cifrado continua bloqueado; desbloqueie com a palavra-passe mestra."
            )
            raise
        return result

    def load(self) -> tuple[Alphabets, str]:
        """Carrega v1/v2, preserva rascunhos e nunca rebaixa versões futuras."""
        saved: Alphabets = {}
        self.saved_guesses = {}
        self.saved_prefs = {}
        self.saved_metadata = {}
        self.needs_passphrase = False
        self.last_load_error = None
        self._read_only_reason = None
        # Cofre cifrado em repouso: sem palavra-passe não há snapshot legível.
        if self._vault_passphrase is None and self._encrypted_envelope() is not None:
            self.needs_passphrase = True
            self._read_only_reason = (
                "O cofre local está cifrado com uma palavra-passe mestra; "
                "desbloqueie-o para ver e guardar alfabetos."
            )
            self.last_load_error = self._read_only_reason
            try:
                self._disk_signature = self._digest(self.file_path.read_bytes())
                self._signature_known = True
            except OSError:
                self._signature_known = False
            return {"Cifra inicial": generate_identity_mapping()}, "Cifra inicial"
        active_name = "Cifra inicial"
        issues: list[str] = []

        try:
            raw = self.file_path.read_bytes()
            self._disk_signature = self._digest(raw)
            self._signature_known = True
        except FileNotFoundError:
            raw = None
            self._disk_signature = None
            self._signature_known = True
        except OSError as exc:
            raw = None
            self._signature_known = False
            self._read_only_reason = (
                "Não foi possível ler o ficheiro local; os dados estão protegidos "
                "contra gravação até uma restauração explícita."
            )
            issues.append(self._read_only_reason)
            issues.append(str(exc))

        if raw is not None:
            try:
                payload = _parse_json(raw.decode("utf-8"))
                if not isinstance(payload, dict):
                    raise ValueError("O ficheiro local não contém um objeto JSON.")

                version = payload.get("version", 1)
                if isinstance(version, bool) or not isinstance(version, int) or version not in (1, 2):
                    self._read_only_reason = (
                        f"A versão {version!r} dos dados locais não é suportada; "
                        "o ficheiro está protegido contra reescrita."
                    )
                    issues.append(self._read_only_reason)

                if "alphabets" not in payload:
                    raise ValueError(
                        "O ficheiro local não contém a coleção obrigatória 'alphabets'."
                    )
                raw_saved = payload["alphabets"]
                if not isinstance(raw_saved, dict):
                    raise ValueError("A coleção de alfabetos local é inválida.")

                for name, mapping in raw_saved.items():
                    if (
                        not isinstance(name, str)
                        or not name.strip()
                        or not self._valid_unicode(name)
                        or not isinstance(mapping, dict)
                    ):
                        issues.append("uma entrada com nome ou mapeamento inválido foi ignorada")
                        continue
                    clean_name = name.strip()
                    if clean_name in saved:
                        raise ValueError(
                            f'Há alfabetos locais com o nome normalizado "{clean_name}" repetido.'
                        )
                    if not all(
                        isinstance(key, str)
                        and isinstance(value, str)
                        and self._valid_unicode(key)
                        and self._valid_unicode(value)
                        for key, value in mapping.items()
                    ):
                        issues.append(
                            f'o alfabeto "{clean_name}" contém valores inválidos e foi ignorado'
                        )
                        continue
                    # Alfabetos incompletos são rascunhos legítimos e não se apagam.
                    saved[clean_name] = {
                        key: value.strip() for key, value in mapping.items()
                    }

                active_candidate = payload.get("active")
                if isinstance(active_candidate, str) and active_candidate.strip() in saved:
                    active_name = active_candidate.strip()
                self.saved_guesses = self._clean_guesses(
                    payload.get("guesses"), saved, issues=issues
                )
                self.saved_prefs = self._clean_prefs(payload.get("prefs"))
                self.saved_metadata = self._clean_metadata(payload.get("metadata"), saved)
            except (UnicodeDecodeError, ValueError, TypeError, json.JSONDecodeError) as exc:
                saved = {}
                self.saved_guesses = {}
                self.saved_prefs = {}
                if self._read_only_reason is None:
                    self._read_only_reason = (
                        "O ficheiro local não pôde ser interpretado; os dados estão "
                        "protegidos contra gravação até uma restauração explícita."
                    )
                issues.append(self._read_only_reason)
                issues.append(str(exc))

        if issues and raw is not None and self._read_only_reason is None:
            self._read_only_reason = (
                "Parte dos dados locais foi ignorada durante a leitura; o ficheiro "
                "está protegido contra gravação até uma restauração explícita para "
                "evitar a perda das entradas originais."
            )
            issues.insert(0, self._read_only_reason)
        if issues:
            self.last_load_error = "; ".join(dict.fromkeys(issues))
        if not saved:
            saved = {"Cifra inicial": generate_identity_mapping()}
            active_name = "Cifra inicial"
        elif active_name not in saved:
            active_name = next(iter(saved))
        return saved, active_name

    @staticmethod
    def _clean_prefs(raw_prefs) -> Preferences:
        """Preferências locais tolerantes: o que não for simples é ignorado."""
        clean: Preferences = {}
        if not isinstance(raw_prefs, dict):
            return clean
        for key, value in raw_prefs.items():
            if not isinstance(key, str) or not key:
                continue
            if not isinstance(value, (bool, int, str)):
                continue
            if AlphabetRepository._valid_unicode(key) and (
                not isinstance(value, str) or AlphabetRepository._valid_unicode(value)
            ):
                clean[key] = value
        return clean

    @contextmanager
    def _exclusive_lock(self):
        """Bloqueia check+write entre processos em Linux/Android e Windows."""
        lock_path = self.file_path.with_name(f".{self.file_path.name}.lock")
        with lock_path.open("a+b") as lock_file:
            # Só existe no Windows e os stubs não estão disponíveis no Linux.
            msvcrt: Any = importlib.import_module("msvcrt") if os.name == "nt" else None
            if os.name == "nt":
                lock_file.seek(0)
                if not lock_file.read(1):
                    lock_file.write(b"\0")
                    lock_file.flush()
                lock_file.seek(0)
                msvcrt.locking(lock_file.fileno(), msvcrt.LK_LOCK, 1)
            else:
                import fcntl

                fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                if os.name == "nt":
                    lock_file.seek(0)
                    msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)

    def _sync_directory(self):
        """Melhora durabilidade do rename; nem todo SO permite fsync de diretório."""
        if os.name == "nt":
            return
        try:
            descriptor = os.open(self.file_path.parent, os.O_RDONLY)
            try:
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
        except OSError:
            pass

    def save(
        self,
        saved: Alphabets,
        active_name: str,
        guesses: Guesses | None = None,
        prefs: Preferences | None = None,
        allow_unsupported: bool = False,
        metadata: dict[str, dict[str, str]] | None = None,
    ) -> None:
        """Grava um snapshot; só restauração explícita pode substituir versão futura."""
        if self._read_only_reason and not allow_unsupported:
            raise UnsupportedStorageVersionError(self._read_only_reason)
        if active_name not in saved:
            raise ValueError("O alfabeto ativo não existe na coleção a guardar.")
        raw_guesses = {} if guesses is None else guesses
        self._validate_snapshot_for_save(saved, raw_guesses)
        raw_prefs = {} if prefs is None else prefs

        raw_metadata = (self.saved_metadata if metadata is None else metadata)
        clean_metadata = self._clean_metadata(raw_metadata, saved)
        payload = {
            "version": 2,
            "active": active_name,
            "alphabets": saved,
            "guesses": raw_guesses,
            "prefs": raw_prefs,
            "metadata": clean_metadata,
        }
        try:
            inner_text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
            if self._vault_passphrase:
                # Cofre cifrado em repouso: o ficheiro só guarda o envelope.
                sealed = encrypt_with_passphrase(inner_text, self._vault_passphrase)
                envelope = {
                    "type": ENCRYPTED_VAULT_TYPE,
                    "version": ENCRYPTED_VAULT_VERSION,
                    "payload": sealed,
                }
                data = (json.dumps(envelope, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
            else:
                data = inner_text.encode("utf-8")
        except (UnicodeEncodeError, TypeError, ValueError) as exc:
            raise ValueError(f"Os dados contêm valores que não podem ser gravados: {exc}") from exc
        self.saved_metadata = clean_metadata

        temp_name = None
        try:
            self.file_path.parent.mkdir(parents=True, exist_ok=True)
            with self._exclusive_lock():
                current_signature = self._current_signature()
                if self._signature_known and current_signature != self._disk_signature:
                    raise StorageConflictError(
                        "Os dados locais foram alterados por outra instância. "
                        "Reabra a aplicação antes de voltar a guardar."
                    )

                with tempfile.NamedTemporaryFile(
                    "wb",
                    dir=self.file_path.parent,
                    prefix=".alfabetos-",
                    suffix=".tmp",
                    delete=False,
                ) as temp_file:
                    temp_name = temp_file.name
                    temp_file.write(data)
                    temp_file.flush()
                    os.fsync(temp_file.fileno())
                Path(temp_name).replace(self.file_path)
                temp_name = None
                self._sync_directory()
                self._disk_signature = self._digest(data)
                self._signature_known = True
                self._read_only_reason = None
        except (StorageConflictError, UnsupportedStorageVersionError):
            raise
        except Exception as exc:
            if isinstance(exc, OSError):
                raise OSError(f"Falha ao persistir dados no disco: {exc}") from exc
            raise
        finally:
            if temp_name:
                try:
                    Path(temp_name).unlink(missing_ok=True)
                except OSError:
                    pass

    @staticmethod
    def _json_text(payload) -> str:
        text = json.dumps(payload, ensure_ascii=False, indent=2)
        try:
            text.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise ValueError("Os dados contêm códigos Unicode inválidos para UTF-8.") from exc
        return text

    @staticmethod
    def export_json(name: str, mapping: dict[str, str]) -> str:
        """Exporta um alfabeto válido; rascunhos pertencem ao backup geral."""
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Escreva um nome para exportar o alfabeto.")
        if len(name) > 80:
            raise ValueError("O nome do alfabeto deve ter no máximo 80 caracteres.")
        if not isinstance(mapping, dict) or not mapping:
            raise ValueError("O alfabeto vazio não pode ser exportado individualmente.")
        if not all(isinstance(k, str) and isinstance(v, str) for k, v in mapping.items()):
            raise ValueError("As chaves e tokens do mapeamento devem ser texto.")
        clean = {key: value.strip() for key, value in mapping.items()}
        if any(not token for token in clean.values()):
            raise ValueError(
                "Preencha ou remova os tokens vazios antes de exportar individualmente."
            )
        validation = inspect_mapping(clean)
        if not validation.is_valid:
            raise ValueError(f"Corrija o alfabeto antes de o exportar: {validation.summary}")
        return AlphabetRepository._json_text({"name": name.strip(), "mapping": clean})

    @staticmethod
    def import_json(raw_json: str) -> tuple[str, dict[str, str]]:
        """Valida e extrai (nome, mapeamento) de uma string JSON."""
        payload = _parse_json(raw_json.strip())
        if not isinstance(payload, dict):
            raise ValueError("O JSON importado deve ser um objeto.")

        if "mapping" in payload:
            if not isinstance(payload["mapping"], dict):
                raise ValueError("O campo 'mapping' deve conter um objeto de correspondências.")
            raw_name = payload.get("name")
            if raw_name is not None and not isinstance(raw_name, str):
                raise ValueError("O nome do alfabeto importado deve ser texto.")
            name = raw_name.strip() if raw_name and raw_name.strip() else "Alfabeto importado"
            mapping_dict = payload["mapping"]
        else:
            name = "Alfabeto importado"
            mapping_dict = payload

        if len(name) > 80:
            raise ValueError("O nome do alfabeto deve ter no máximo 80 caracteres.")
        if not AlphabetRepository._valid_unicode(name):
            raise ValueError("O nome contém códigos Unicode inválidos para UTF-8.")
        if not all(isinstance(k, str) and isinstance(v, str) for k, v in mapping_dict.items()):
            raise ValueError("As chaves e tokens do mapeamento devem ser texto.")

        clean = {k: v.strip() for k, v in mapping_dict.items()}
        if not clean:
            raise ValueError("O mapeamento importado está vazio.")
        if any(not token for token in clean.values()):
            raise ValueError(
                "O mapeamento contém tokens vazios; preencha-os ou remova essas entradas."
            )
        validation = inspect_mapping(clean)
        if not validation.is_valid:
            raise ValueError("; ".join(validation.errors))
        return name, clean

    @staticmethod
    def export_full_backup(
        saved: Alphabets,
        active_name: str,
        guesses: Guesses | None = None,
        metadata: dict[str, dict[str, str]] | None = None,
    ) -> str:
        """Exporta a coleção inteira, incluindo rascunhos ainda inválidos."""
        if not saved or active_name not in saved:
            raise ValueError("Não há uma coleção válida para exportar.")
        payload: dict = {
            "type": BACKUP_TYPE,
            "version": 2,
            "active": active_name,
            "alphabets": saved,
            "guesses": {} if guesses is None else guesses,
        }
        if metadata:
            payload["metadata"] = AlphabetRepository._clean_metadata(metadata, saved)
        text = AlphabetRepository._json_text(payload)
        # Nunca emitir um backup que o próprio importador rejeitaria (por
        # exemplo, palpites órfãos ou nomes normalizados em colisão).
        AlphabetRepository.import_full_backup_data(text)
        return text

    @classmethod
    def import_full_backup_data(cls, raw_json: str) -> tuple[Alphabets, str, Guesses]:
        """Valida a estrutura sem descartar rascunhos que a UI permite guardar."""
        payload = _parse_json(raw_json.strip())
        if not isinstance(payload, dict):
            raise ValueError("O JSON de backup deve ser um objeto.")
        if "type" in payload and payload["type"] not in ACCEPTED_BACKUP_TYPES:
            raise ValueError("Este JSON não é um backup geral do KRYPHRASIS.")
        version = payload.get("version", 1)
        if isinstance(version, bool) or not isinstance(version, int) or version not in (1, 2):
            raise ValueError(f"Versão de backup não suportada: {version}.")

        raw_alphabets = payload.get("alphabets")
        if not isinstance(raw_alphabets, dict) or not raw_alphabets:
            raise ValueError("O ficheiro de backup não contém nenhum alfabeto válido.")

        clean_saved: Alphabets = {}
        for name, mapping in raw_alphabets.items():
            if (
                not isinstance(name, str)
                or not name.strip()
                or not cls._valid_unicode(name)
                or not isinstance(mapping, dict)
            ):
                raise ValueError("O backup contém um nome ou mapeamento inválido.")
            if not all(
                isinstance(key, str)
                and isinstance(value, str)
                and cls._valid_unicode(key)
                and cls._valid_unicode(value)
                for key, value in mapping.items()
            ):
                raise ValueError(f'O alfabeto "{name}" contém texto inválido para UTF-8.')
            clean_map = {key: value.strip() for key, value in mapping.items()}
            clean_name = name.strip()
            if clean_name in clean_saved:
                raise ValueError(f'Há mais de um alfabeto com o nome normalizado "{clean_name}".')
            clean_saved[clean_name] = clean_map

        active_candidate = payload.get("active")
        active_name = (
            active_candidate.strip()
            if isinstance(active_candidate, str) and active_candidate.strip() in clean_saved
            else next(iter(clean_saved))
        )
        clean_guesses = cls._clean_guesses(payload.get("guesses"), clean_saved, strict=True)
        return clean_saved, active_name, clean_guesses

    @classmethod
    def import_backup_metadata(cls, raw_json: str) -> dict[str, dict[str, str]]:
        """Metadados de um backup (vazio se o backup não os trouxer)."""
        saved, _active, _guesses = cls.import_full_backup_data(raw_json)
        payload = _parse_json(raw_json.strip())
        return cls._clean_metadata(payload.get("metadata") if isinstance(payload, dict) else None,
                                   saved)

    @classmethod
    def import_full_backup(cls, raw_json: str) -> tuple[Alphabets, str]:
        """API antiga de dois valores, mantida para compatibilidade."""
        saved, active_name, _ = cls.import_full_backup_data(raw_json)
        return saved, active_name
