import arcade

from .text_base import BaseTextBox


class DialogueBox(BaseTextBox):
    """
    Плашка обычного диалога: печать по слогам, паузы, [next], [func].
    """

    def __init__(self, view_w, view_h):
        super().__init__(view_w, view_h)
        self._reset_typing_state()

    # ------------------------------------------------------------------ state

    def _reset_state(self):
        super()._reset_state()
        self._reset_typing_state()

    def _reset_typing_state(self):
        self._flat = []
        self._print_pos = 0
        self._print_total = 0
        self._typing = False
        self._char_timer = 0.0
        self._buffer = 0
        self._pending = []

        self._pause_map = {}
        self._pause_remaining = 0.0
        self._pause_forced = False
        self._pause_triggered = set()
        self._forced_reply = False

        self._next_map = set()
        self._next_triggered = set()
        self._next_requested = False
        self._next_delay_remaining = 0.0

        self._func_map = {}
        self._func_triggered = set()
        self._pending_func_calls = []

    # ------------------------------------------------------------------ public

    def show(
        self,
        text,
        format_map=None,
        pause_map=None,
        forced_reply=False,
        next_map=None,
        func_map=None,
    ):
        self.visible = True
        self._raw_text = text
        self._raw_format_map = format_map or {}
        self._raw_pause_map = pause_map or {}
        self._raw_next_map = next_map or set()
        self._raw_func_map = func_map or {}
        self._raw_forced_reply = bool(forced_reply)
        self._prepare_text(
            text,
            self._raw_format_map,
            self._raw_pause_map,
            self._raw_forced_reply,
            self._raw_next_map,
            self._raw_func_map,
        )
        self._start_typing()

    def _on_rescale(self):
        self._prepare_text(
            self._raw_text,
            self._raw_format_map,
            self._raw_pause_map,
            self._raw_forced_reply,
            self._raw_next_map,
            self._raw_func_map,
        )
        self._visible_lines = list(self._full_lines)
        self._typing = False
        self._pause_remaining = 0.0
        self._pause_forced = False
        self._rebuild_text()

    def finish_typing(self, allow_forced_pause_skip=False, by_x=False):
        if not self._typing or self._forced_reply:
            return False

        if by_x and self.has_forced_pause_ahead():
            return False

        if self._pause_remaining > 0.0 and self._pause_forced:
            if not allow_forced_pause_skip:
                return False

        next_fired = False
        start = self._print_pos
        end = len(self._flat)

        for pos in range(start, end):
            if pos in self._func_map and pos not in self._func_triggered:
                self._func_triggered.add(pos)
                for call_str in self._func_map[pos]:
                    self._pending_func_calls.append(call_str)

            if pos in self._next_map and pos not in self._next_triggered:
                self._next_triggered.add(pos)
                next_fired = True

        self._typing = False
        self._print_pos = self._print_total
        self._buffer = 0
        self._pending = []
        self._pause_remaining = 0.0
        self._pause_forced = False
        self._next_delay_remaining = 0.0
        self._visible_lines = list(self._full_lines)
        self._rebuild_text()
        self._play_sound_key("base")

        if next_fired:
            self._next_requested = True
        return True

    def has_forced_pause_ahead(self):
        if self._pause_remaining > 0.0 and self._pause_forced:
            return True
        for idx, (sec, forced) in self._pause_map.items():
            if forced and idx >= self._print_pos and idx not in self._pause_triggered:
                return True
        return False

    @property
    def typing(self):
        return self._typing

    def is_forced_paused(self):
        return self._pause_remaining > 0.0 and self._pause_forced

    def is_skip_locked(self):
        return self._forced_reply and self._typing

    @property
    def next_requested(self):
        return self._next_requested

    def consume_next_request(self):
        self._next_requested = False

    @property
    def pending_func_calls(self):
        return self._pending_func_calls

    def clear_pending_func_calls(self):
        self._pending_func_calls = []

    # ------------------------------------------------------------------ update

    def update(self, delta_time):
        if not self.visible or not self._typing:
            return

        if self._next_delay_remaining > 0.0:
            self._next_delay_remaining -= delta_time
            if self._next_delay_remaining > 0.0:
                return
            self._next_delay_remaining = 0.0
            self._typing = False
            self._buffer = 0
            self._pending = []
            self._pause_remaining = 0.0
            self._pause_forced = False
            self._visible_lines = list(self._full_lines)
            self._rebuild_text()
            self._next_requested = True
            return

        if self._pause_remaining > 0.0:
            self._pause_remaining -= delta_time
            if self._pause_remaining > 0.0:
                return
            self._pause_remaining = 0.0
            self._pause_forced = False

        self._char_timer += delta_time * self.CHARS_PER_SEC
        changed = False

        while self._char_timer >= 1.0 and self._print_pos < self._print_total:
            self._process_position_events()

            if self._try_start_pause():
                self._rebuild_text()
                return

            self._char_timer -= 1.0
            ch = self._flat[self._print_pos][0]

            if ch == " ":
                if self._pending:
                    self._flush_syllable()
                    changed = True
                    continue
                self._print_pos += 1
                self._update_visible_lines()
                changed = True
                continue

            self._pending.append(ch)
            self._print_pos += 1
            self._buffer = len(self._pending)

            if ch in self.VOWELS or self._buffer >= self.MAX_BUFFER:
                self._flush_syllable()
                changed = True

        if self._print_pos >= self._print_total and self._pending:
            self._flush_syllable()
            changed = True

        if (
            self._print_pos >= self._print_total
            and not self._pending
            and self._pause_remaining <= 0.0
            and self._next_delay_remaining <= 0.0
        ):
            self._typing = False

        if changed:
            self._rebuild_text()

    def _process_position_events(self):
        pos = self._print_pos

        if pos in self._func_map and pos not in self._func_triggered:
            self._func_triggered.add(pos)
            for call_str in self._func_map[pos]:
                self._pending_func_calls.append(call_str)

        if pos in self._next_map and pos not in self._next_triggered:
            self._next_triggered.add(pos)
            self._next_delay_remaining = self.NEXT_DELAY

    def _try_start_pause(self):
        if self._print_pos >= len(self._flat):
            return False
        if self._print_pos in self._pause_triggered:
            return False
        data = self._pause_map.get(self._print_pos)
        if data is None:
            return False
        if self._pending:
            self._flush_syllable()

        seconds, forced = data
        self._pause_triggered.add(self._print_pos)
        self._pause_remaining = seconds
        self._pause_forced = forced
        return True

    # ------------------------------------------------------------------ text prep

    def _prepare_text(
        self,
        text,
        format_map=None,
        pause_map=None,
        forced_reply=False,
        next_map=None,
        func_map=None,
    ):
        format_map = format_map or {}
        pause_map = pause_map or {}
        next_map = next_map or set()
        func_map = func_map or {}

        self._forced_reply = bool(forced_reply)
        self._full_lines, self._line_styles = self._wrap_text(text, format_map)

        self._flat = []
        self._char_styles = {}

        clean_to_flat = {}
        clean_pos = 0
        for li, line in enumerate(self._full_lines):
            for ci, ch in enumerate(line):
                flat_idx = len(self._flat)
                self._flat.append((ch, li, ci))
                clean_to_flat[clean_pos] = flat_idx
                st = self._line_styles[li][ci]
                if st is not None and not st.is_default():
                    self._char_styles[(li, ci)] = st
                clean_pos += 1

        def _remap_index_map(index_map):
            out = {}
            for cidx, val in index_map.items():
                j = cidx
                while j not in clean_to_flat and j < len(text):
                    j += 1
                if j in clean_to_flat:
                    target = clean_to_flat[j]
                elif self._flat:
                    target = len(self._flat) - 1
                else:
                    continue
                out.setdefault(target, []).extend(
                    val if isinstance(val, list) else [val]
                )
            return out

        def _remap_index_set(index_set):
            out = set()
            for cidx in index_set:
                j = cidx
                while j not in clean_to_flat and j < len(text):
                    j += 1
                if j in clean_to_flat:
                    out.add(clean_to_flat[j])
                elif self._flat:
                    out.add(len(self._flat) - 1)
            return out

        adjusted_pause = {}
        for cidx, val in pause_map.items():
            j = cidx
            while j not in clean_to_flat and j < len(text):
                j += 1
            if j in clean_to_flat:
                adjusted_pause[clean_to_flat[j]] = val
            elif self._flat:
                adjusted_pause[len(self._flat) - 1] = val
        self._pause_map = adjusted_pause

        self._next_map = _remap_index_set(next_map)
        self._func_map = _remap_index_map(func_map)

        self._pause_triggered = set()
        self._next_triggered = set()
        self._func_triggered = set()
        self._pause_remaining = 0.0
        self._pause_forced = False
        self._next_requested = False
        self._next_delay_remaining = 0.0
        self._pending_func_calls = []

        self._print_total = sum(1 for (ch, _, _) in self._flat if ch != " ")
        self._print_pos = 0
        self._visible_lines = ["" for _ in self._full_lines]
        self._pending = []
        self._buffer = 0

    def _start_typing(self):
        self._typing = True
        self._char_timer = 0.0
        self._buffer = 0
        self._pending = []
        self._pause_remaining = 0.0
        self._pause_forced = False
        self._pause_triggered = set()
        self._next_triggered = set()
        self._func_triggered = set()
        self._next_delay_remaining = 0.0
        self._visible_lines = ["" for _ in self._full_lines]
        self._rebuild_text()

    def _update_visible_lines(self):
        self._visible_lines = ["" for _ in self._full_lines]
        need = self._print_pos
        for ch, li, ci in self._flat:
            if need <= 0:
                break
            self._visible_lines[li] += ch
            if ch != " ":
                need -= 1

    def _flush_syllable(self):
        if not self._pending:
            return
        vowel_found = any(ch in self.VOWELS for ch in self._pending)
        if vowel_found:
            for ch in self._pending:
                self._play_vowel_sound(ch)
        else:
            self._play_sound_key("base")
        self._pending.clear()
        self._buffer = 0
        self._update_visible_lines()
