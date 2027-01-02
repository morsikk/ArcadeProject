from paths import tiled

from game.base_level import BaseLevel
from game.dialogue import DialogueManager


class Test1DialogueManager(DialogueManager):
    """
    Менеджер диалогов для Test1: выбирает набор реплик по флагам.

    Rock2 ветвится: если до этого говорили с Rock3 — берётся второй набор.
    on_dialogue_started расставляет флаги, которые влияют на последующие
    ветвления. Порядок вызовов важен: флаг talked_rock2 выставляется
    в момент старта диалога, а не в момент показа реплики.
    """

    def dialog_index_for(self, dialogue_path):
        if dialogue_path == "Rock2":
            return 1 if self.flags.get("talked_rock3") else 0
        elif dialogue_path == "Rock1":
            return 1 if self.flags.get("talked_rock1") else 0
        return 0

    def on_dialogue_started(self, dialogue_path):
        if dialogue_path == "Rock1":
            self.flags.set("talked_rock1", True)
        elif dialogue_path == "Rock2":
            self.flags.set("talked_rock2", True)
        elif dialogue_path == "Rock3":
            if self.flags.get("talked_rock2"):
                self.flags.set("talked_rock3", True)


class Test1(BaseLevel):
    """Тестовый уровень: своя карта, стартовая клетка и менеджер диалогов."""

    MAP_PATH = tiled("TestLevels/test1.tmx")
    START_CELL = (1, 28)
    DIALOGUE_MANAGER_CLASS = Test1DialogueManager

    def _func_tag_test(self, text: str):
        print(text)
