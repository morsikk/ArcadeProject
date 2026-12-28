ПРЕДНАЗНАЧЕН ДЛЯ ВСЕХ, КТО РАБОТАЕТ НАД ПРОЕКТОМ
================================================================================
INTENDED FOR EVERYONE WORKING ON THE PROJECT
================================================================================

Привет, ребят! Мы уже дня 3 не можем определиться с идеей, поэтому я пока что залью свой вариант.
Даже если мы в будущем поменяем направление, я всё же хотел бы обговорить пару вещей:

Hi everyone! We've been unable to settle on an idea for about three days now, so I'm
uploading my version for the time being. Even if we change direction later, I'd still
like to bring up a few things:

--------------------------------------------------------------------------------
1. ВЕДЕНИЕ РЕПОЗИТОРИЯ / REPOSITORY WORKFLOW
--------------------------------------------------------------------------------
Пожалуйста, давайте чтоб не было путаницы, будем вести репозиторий по схеме GitHubFlow!
Если вы забыли про неё, просто прочитайте заново в уроке:
https://lms.yandex.ru/courses/1722/groups/54931/lessons/13487/materials/26421
Если вы почему-то редко пользуетесь Git, то нужно срочно начинать. Поверьте, откатиться
к рабочему коду после того, как всё сломал — это невероятное облегчение.

Please, to avoid confusion, let's manage the repository using GitHub Flow! If you've
forgotten it, just re-read the lesson:
https://lms.yandex.ru/courses/1722/groups/54931/lessons/13487/materials/26421
If you rarely use Git for some reason, you need to start now. Trust me, rolling back
to working code after you've broken everything is an incredible relief.

--------------------------------------------------------------------------------
2. АРХИТЕКТУРА / ARCHITECTURE
--------------------------------------------------------------------------------
Как вы можете видеть, в проекте УЖЕ довольно много кода. И его будет больше.
Разделяйте весь код на зоны ответственности. Новая зона ответственности --> новый .py файл.
Зоны ответственности это не только "Этот код отвечает за диалоги" и т. д. Даже тут должно
быть разделение: отдельно менеджер диалогов, отдельно вывод диалогов на экран.

As you can see, the project ALREADY has quite a lot of code. And there will be more.
Split all code by areas of responsibility. New area of responsibility --> new .py file.
Areas of responsibility are not just "this code handles dialogues" etc. Even here there
should be a split: dialogue manager separately, dialogue rendering separately.

--------------------------------------------------------------------------------
3. АССЕТЫ / ASSETS
--------------------------------------------------------------------------------
Я уже говорил, но повторю. Ребят, давайте без ИИ для ассетов. Музыка, спрайты от ии, мягко
говоря, плохи...
И, если будете что-то рисовать для игры, то помните основное правило: без "микселей"!
Все пиксели в игре должны держаться одной сетки (можно сделать исключение для отладочных
штук, как консоль).

I've said it before, but I'll repeat. Guys, let's avoid AI for assets. Music and sprites
from AI are, to put it mildly, bad...
And if you're going to draw something for the game, remember the main rule: no "mixels"!
All pixels in the game must stick to a single grid (an exception can be made for
debugging stuff like the console).

--------------------------------------------------------------------------------
4. КОНСОЛЬ / CONSOLE
--------------------------------------------------------------------------------
Я сделал консоль! Нажмите Shift+~ (на английской раскладке!), введите "ifeelpowers"
и почувствуйте себя богами!

I made a console! Press Shift+~ (on the English keyboard layout!), type "ifeelpowers"
and feel like a god!

СПИСОК КОМАНД / COMMAND LIST:
================================================================================

ifeelpowers
    Включает/выключает dev-режим. При включении требует подтверждения y/n.
    Пока dev-режим выключен, часть команд недоступна.
    ----------------------------------------------------------------------------
    Toggles dev mode. Requires y/n confirmation when enabling.
    While dev mode is off, some commands are unavailable.

grid
    Включает/выключает отладочную сетку игровых пикселей поверх всего.
    ----------------------------------------------------------------------------
    Toggles the debug pixel grid overlay.

player_speed <number>
    Задаёт множитель скорости игрока. Требует dev-режим.
    Без аргумента сбрасывает множитель к 1.0.
    ----------------------------------------------------------------------------
    Sets the player's speed multiplier. Requires dev mode.
    With no argument, resets the multiplier to 1.0.

say <text>
    Показывает реплику через диалоговую систему.
    В обычном режиме доступна только когда диалог не активен.
    В dev-режиме разрешена и во время диалога — новая реплика заменит текущую.
    ----------------------------------------------------------------------------
    Shows a line through the dialogue system.
    In normal mode, only available when no dialogue is active.
    In dev mode, allowed even during a dialogue — the new line replaces the current one.

player_color <HEX>
    Перекрашивает игрока в указанный цвет. Требует dev-режим.
    Принимает формат #RRGGBB и RRGGBB.
    ----------------------------------------------------------------------------
    Recolors the player to the given color. Requires dev mode.
    Accepts #RRGGBB and RRGGBB formats.

clear
    Очищает вывод консоли.
    ----------------------------------------------------------------------------
    Clears the console output.

<command / комманда> ? / help
    Любая команда с аргументом "?" или "help" выводит краткую справку по себе. (н. п. "say help", "grid ?")
    ----------------------------------------------------------------------------
    Any command with the argument "?" or "help" prints a short usage note. (e. g. "say help", "grid ?")