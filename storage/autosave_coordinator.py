"""Estado e escalonamento do autosave em segundo plano.

Extraído do controlador da aplicação (`main.py`) para uma classe pequena
e testável sem Kivy: guarda a revisão do estado, o futuro da escrita em
curso, o executor de thread única e a política de retry com backoff. A
App continua a decidir *o que* gravar e *como* avisar o utilizador; este
módulo decide apenas *quando* e mantém os contadores consistentes.

O agendamento no relógio da UI é injetado (`schedule_once`), por isso este
ficheiro não importa Kivy e pode ser testado em ambiente headless.
"""

from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any

INITIAL_RETRY_DELAY = 0.8
MAX_RETRY_DELAY = 8.0
AUTOSAVE_DEBOUNCE = 0.8


@dataclass
class AutosaveCoordinator:
    """Estado mutável do autosave; a App acede via propriedades-fachada."""

    event: Any = None
    future: Future | None = None
    write_revision: int = 0
    revision: int = 0
    dirty: bool = False
    retry_delay: float = INITIAL_RETRY_DELAY
    error_active: bool = False
    pending: bool = False
    retryable_failure: bool = False
    manual_notification: bool = False
    stopping: bool = False
    executor: ThreadPoolExecutor | None = None

    # -- marcação de alterações -------------------------------------------
    def mark_dirty(self, increment: bool = True) -> None:
        """Regista uma edição; cada edição invalida o snapshot anterior."""
        if increment:
            self.revision += 1
            self.reset_retry()
            self.error_active = False
        self.dirty = True

    def reset_retry(self) -> None:
        self.retry_delay = INITIAL_RETRY_DELAY
        self.error_active = False
        self.retryable_failure = False

    def grow_retry(self) -> float:
        self.retry_delay = min(MAX_RETRY_DELAY, self.retry_delay * 2)
        return self.retry_delay

    # -- agendamento --------------------------------------------------------
    def cancel_scheduled(self) -> None:
        if self.event is not None:
            self.event.cancel()
            self.event = None

    def schedule(self, schedule_once: Callable[..., Any], callback: Callable[..., Any],
                 delay: float = AUTOSAVE_DEBOUNCE) -> None:
        self.cancel_scheduled()
        if not self.stopping:
            self.event = schedule_once(callback, delay)

    def schedule_retry(self, schedule_once: Callable[..., Any],
                       callback: Callable[..., Any]) -> None:
        """Reagenda após uma falha recuperável, com backoff exponencial."""
        self.cancel_scheduled()
        if not self.stopping:
            self.event = schedule_once(callback, self.retry_delay)
        self.grow_retry()

    # -- escrita em segundo plano -------------------------------------------
    def _ensure_executor(self) -> ThreadPoolExecutor:
        if self.executor is None:
            self.executor = ThreadPoolExecutor(max_workers=1,
                                               thread_name_prefix="kryphrasis-autosave")
        return self.executor

    def submit(self, save: Callable[..., Any], args: tuple[Any, ...],
               done_callback: Callable[[Future], None]) -> Future:
        """Submete um snapshot à thread única e regista a revisão escrita."""
        self.write_revision = self.revision
        future = self._ensure_executor().submit(save, *args)
        self.future = future
        future.add_done_callback(done_callback)
        return future

    def clear_future(self, future: Future | None = None) -> bool:
        """Limpa o futuro corrente; falso se já foi substituído."""
        if future is not None and self.future is not future:
            return False
        if future is not None:
            self.future = None
        return True

    def shutdown(self) -> None:
        self.stopping = True
        self.cancel_scheduled()
        if self.executor is not None:
            self.executor.shutdown(wait=True)
            self.executor = None
