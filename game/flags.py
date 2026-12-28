class LevelFlags:
    """
    Хранилище флагов уровня: именованные значения произвольного типа.

    Флаг со значением False не считается установленным и удаляется из
    хранилища, чтобы __contains__ и get() оставались согласованными.
    """

    def __init__(self):
        self._data = {}

    def get(self, name, default=False):
        return self._data.get(name, default)

    def set(self, name, value=True):
        if value:
            self._data[name] = value
        else:
            self._data.pop(name, None)

    def __contains__(self, name):
        return name in self._data