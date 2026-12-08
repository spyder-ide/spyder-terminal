# -*- coding: utf-8 -*-
#
# Copyright © Spyder Project Contributors
# Licensed under the terms of the MIT License
#

"""Tests for the plugin."""

# Test library imports

import os
import os.path as osp
import pytest
import requests
import sys
from flaky import flaky
from pytestqt.plugin import QtBot
from unittest.mock import Mock
from qtpy import QT6
from qtpy.QtWidgets import QMainWindow, QApplication
from spyder.config.manager import CONF

os.environ['SPYDER_DEV'] = 'True'

# Local imports
import spyder_terminal.terminalplugin
from spyder_terminal.terminalplugin import TerminalPlugin

LOCATION = os.path.realpath(os.path.join(os.getcwd(),
                                         os.path.dirname(__file__)))
LOCATION_SLASH = LOCATION.replace(r'\\', '/')

TERM_UP = 40000
WINDOWS = os.name == 'nt'

EXIT = 'exit'
CLEAR = 'clear'
if WINDOWS:
    CLEAR = 'cls'

PWD = 'pwd'
if WINDOWS:
    PWD = 'cd'

PREFIX = 'spyder_terminal.default.'

SCROLLBAR_STATE = """
(function () {
    var bar = document.querySelector(
        '.xterm-scrollable-element > .scrollbar.vertical');
    if (!bar) { return null; }
    var slider = bar.querySelector('.slider');
    var viewport = document.querySelector('.xterm-viewport');
    return [getComputedStyle(bar).opacity, bar.offsetWidth,
            slider ? slider.offsetHeight : 0, bar.offsetHeight,
            getComputedStyle(bar).backgroundColor,
            slider ? getComputedStyle(slider).backgroundColor : null,
            viewport.offsetWidth - viewport.clientWidth];
})()
"""


def css_rgb(color):
    """CSS rgb() value of a hex color."""
    color = color.lstrip("#")
    return "rgb({}, {}, {})".format(
        *(int(color[i : i + 2], 16) for i in (0, 2, 4))
    )


def check_pwd(termwidget, qtbot):
    """Check if pwd command is executed."""
    with qtbot.waitCallback(timeout=20000) as cb:
        termwidget.body.runJavaScript(PREFIX + "getTerminalLines()", cb)

    result = os.path.normpath(LOCATION) in os.path.normpath(
        str(cb.args[0] or "")
    )

    return result


def check_paste(termwidget, expected):
    """Check if pasting is correct in the terminal."""
    def callback(data):
        global text
        text = data
    termwidget.body.runJavaScript(PREFIX + "getTerminalLines()", callback)
    try:
        return all([x in text for x in expected])
    except NameError:
        return False


def check_non_empty_output(termwidget, qtbot):
    """Check if the output includes the expected string."""
    with qtbot.waitCallback(timeout=20000) as cb:
        termwidget.body.runJavaScript(PREFIX + "getTerminalLines()", cb)

    result = str(cb.args[0] or '') != ''
    if not result:
        termwidget.reload()

    return result


def check_output(termwidget, expected, qtbot):
    """Check if the output includes the expected string."""
    with qtbot.waitCallback(timeout=20000) as cb:
        termwidget.body.runJavaScript(PREFIX + "getTerminalLines()", cb)

    result = expected in str(cb.args[0] or '')

    return result


def check_increase_font_size(term, qtbot):
    expected = 15
    with qtbot.waitCallback(timeout=20000) as cb:
        term.body.runJavaScript(PREFIX + "increaseFontSize()", cb)

    result = int(cb.args[0] or 0) > expected

    return result

def check_decrease_font_size(term, qtbot):
    expected = 16
    with qtbot.waitCallback(timeout=20000) as cb:
        term.body.runJavaScript(PREFIX + "decreaseFontSize()", cb)

    result = int(cb.args[0] or 0) < expected

    return result


def check_fonts(term, expected, qtbot):
    """Check if terminal fonts were updated."""
    with qtbot.waitCallback(timeout=20000) as cb:
        term.body.runJavaScript(PREFIX + "getFonts()", cb)

    result = cb.args[0] == expected

    return result


def check_hex_to_rgb(term, qtbot):
    """Check if terminal is converting hexa colors to rgb correctly."""
    expected = 'rgba(170, 171, 33, 0.2)'
    color = '#aaab21'
    with qtbot.waitCallback(timeout=20000) as cb:
        term.body.runJavaScript(
            PREFIX + "hexToRGB('{}')".format(color), cb
        )

    result = cb.args[0] == expected

    return result


def check_num_tabs(terminal, ref_value):
    """Check if total number of terminal tabs has changed."""
    value = len(terminal.get_widget().get_terms())
    return value != ref_value


@pytest.fixture(scope="module")
def qtbot_module(qapp, request):
    """Module fixture for qtbot."""
    result = QtBot(request)
    return result


@pytest.fixture(scope="module")
def setup_terminal(qtbot_module, request):
    """Set up the Notebook plugin."""
    class MainMock(QMainWindow):
        def __getattr__(self, attr):
            return Mock()

        def register_shortcut(self, *args, **kwargs):
            pass

    main = MainMock()
    main.resize(640, 400)
    qtbot_module.addWidget(main)
    CONF.register_plugin(TerminalPlugin)
    terminal = TerminalPlugin(main, CONF)
    terminal.update_font()
    main.setCentralWidget(terminal.get_widget())
    qtbot_module.waitUntil(
        lambda: terminal.get_widget().server_is_ready(), timeout=TERM_UP)

    with qtbot_module.waitExposed(main):
        main.show()

    qtbot_module.waitUntil(
        lambda: check_non_empty_output(
            terminal.get_widget().get_current_term(), qtbot_module
        ),
        timeout=TERM_UP,
    )
    qtbot_module.wait(2000)

    def teardown():
        terminal.on_close()
        CONF.unregister_plugin(TerminalPlugin)
        main.close()

    request.addfinalizer(teardown)
    return terminal


@flaky(max_runs=3)
@pytest.mark.skipif(
    os.environ.get('CI') and not sys.platform == "darwin",
    reason="Only works on Mac in CIs"
)
def test_terminal_paste_1(setup_terminal, qtbot_module):
    """Test the paste action in the terminal."""
    terminal = setup_terminal
    qtbot_module.waitUntil(
        lambda: terminal.get_widget().server_is_ready(), timeout=TERM_UP)
    qtbot_module.wait(1000)

    term = terminal.get_widget().get_current_term()
    port = terminal.get_widget().port
    status_code = requests.get('http://127.0.0.1:{}'.format(port)).status_code
    assert status_code == 200

    term.exec_cmd(f'{os.linesep}' * 2)
    qtbot_module.wait(2000)

    separator = os.linesep
    expected = ['prueba']
    QApplication.clipboard().clear()
    QApplication.clipboard().setText(separator.join(expected))
    term.view.paste()
    qtbot_module.wait(1000)
    qtbot_module.waitUntil(lambda: check_paste(term, expected),
                           timeout=TERM_UP)


@flaky(max_runs=3)
@pytest.mark.skipif(
    os.environ.get('CI') and not sys.platform == "darwin",
    reason="Only works on Mac in CIs",
)
def test_terminal_paste_2(setup_terminal, qtbot_module):
    """Test the paste action in the terminal."""
    terminal = setup_terminal
    qtbot_module.waitUntil(
        lambda: terminal.get_widget().server_is_ready(), timeout=TERM_UP
    )
    qtbot_module.wait(1000)

    term = terminal.get_widget().get_current_term()
    port = terminal.get_widget().port
    status_code = requests.get('http://127.0.0.1:{}'.format(port)).status_code
    assert status_code == 200

    term.exec_cmd(f'{os.linesep}' * 2)
    qtbot_module.wait(2000)

    separator = os.linesep

    expected = ['this', 'a', 'test']
    QApplication.clipboard().setText(separator.join(expected))
    term.view.paste()
    qtbot_module.wait(1000)
    qtbot_module.waitUntil(lambda: check_paste(term, expected),
                           timeout=TERM_UP)


def test_terminal_color(setup_terminal, qtbot_module):
    """Test if the terminal color is converting to rgba correctly."""
    terminal = setup_terminal
    qtbot_module.waitUntil(
        lambda: terminal.get_widget().server_is_ready(), timeout=TERM_UP)
    qtbot_module.wait(2000)

    term = terminal.get_widget().get_current_term()
    port = terminal.get_widget().port
    status_code = requests.get('http://127.0.0.1:{}'.format(port)).status_code
    assert status_code == 200
    qtbot_module.waitUntil(
        lambda: check_hex_to_rgb(term, qtbot_module), timeout=TERM_UP
    )


def test_terminal_find(setup_terminal, qtbot_module):
    """Test the terminal find next/previous functions."""
    terminal = setup_terminal
    qtbot_module.waitUntil(
        lambda: terminal.get_widget().server_is_ready(), timeout=TERM_UP)
    qtbot_module.wait(2000)

    term = terminal.get_widget().get_current_term()
    port = terminal.get_widget().port
    status_code = requests.get('http://127.0.0.1:{}'.format(port)).status_code
    assert status_code == 200

    term.exec_cmd('ls')
    qtbot_module.wait(2000)

    # Search without any special parameters
    text = 'ls'
    found = term.search_next(text)
    assert found != -1
    found = term.search_previous(text)
    assert found != -1

    # Search with case sensitive search
    text = 'ls'
    found = term.search_next(text, case=True)
    assert found != -1
    found = term.search_previous(text, case=True)
    assert found != -1

    # Search with the regex option
    text = r'/\((.*?)\)/'
    found = term.search_next(text, regex=True)
    assert found != -1
    found = term.search_previous(text, regex=True)
    assert found != -1

    # Search whole word option
    text = 'ls'
    found = term.search_next(text, word=True)
    assert found != -1
    found = term.search_previous(text, word=True)
    assert found != -1


def test_terminal_font(setup_terminal, qtbot_module):
    """Test if terminal loads a custom font."""
    terminal = setup_terminal

    qtbot_module.waitUntil(
        lambda: terminal.get_widget().server_is_ready(), timeout=TERM_UP)
    qtbot_module.wait(2000)

    term = terminal.get_widget().get_current_term()
    port = terminal.get_widget().port
    status_code = requests.get('http://127.0.0.1:{}'.format(port)).status_code
    assert status_code == 200
    term.set_font('Ubuntu Mono')
    expected = '\'Ubuntu Mono\', monospace'
    qtbot_module.waitUntil(lambda: check_fonts(term, expected, qtbot_module),
                           timeout=TERM_UP)
    # Verify increase of size of font
    qtbot_module.waitUntil(lambda: check_increase_font_size(term, qtbot_module),
                           timeout=TERM_UP)
    # Verify decrease of size of font
    qtbot_module.waitUntil(lambda: check_decrease_font_size(term, qtbot_module),
                           timeout=TERM_UP)


def test_terminal_tab_title(setup_terminal, qtbot_module):
    """Test if terminal tab titles are numbered sequentially."""
    terminal = setup_terminal

    qtbot_module.waitUntil(
        lambda: terminal.get_widget().server_is_ready(), timeout=TERM_UP)
    qtbot_module.wait(2000)
    terminal.create_new_term()
    terminal.create_new_term()
    num_1 = int(terminal.get_widget().tabwidget.tabText(1)[-1])
    num_2 = int(terminal.get_widget().tabwidget.tabText(2)[-1])
    assert num_2 == num_1 + 1


@flaky(max_runs=3)
@pytest.mark.skipif(
    os.environ.get('CI') and WINDOWS,
    reason="Doesn't work on Windows CIs",
)
def test_new_terminal(setup_terminal, qtbot_module):
    """Test if a new terminal is added."""
    # Setup widget
    terminal = setup_terminal
    qtbot_module.waitUntil(
        lambda: terminal.get_widget().server_is_ready(), timeout=TERM_UP)
    qtbot_module.wait(4000)

    # Test if server is running
    port = terminal.get_widget().port
    status_code = requests.get('http://127.0.0.1:{}'.format(port)).status_code
    assert status_code == 200

    terminal.create_new_term()
    term = terminal.get_widget().get_current_term()
    qtbot_module.waitUntil(
        lambda: check_non_empty_output(term, qtbot_module), timeout=TERM_UP
    )
    qtbot_module.wait(2000)

    # Move to LOCATION
    # qtbot_module.keyClicks(term.view, 'cd {}'.format(LOCATION))
    # qtbot_module.keyPress(term.view, Qt.Key_Return)
    term.exec_cmd(f"cd {LOCATION_SLASH}")
    qtbot_module.wait(2000)

    # Clear
    # qtbot_module.keyClicks(term.view, 'clear')
    # qtbot_module.keyPress(term.view, Qt.Key_Return)
    term.exec_cmd(CLEAR)
    qtbot_module.wait(2000)

    # Run pwd
    # qtbot_module.keyClicks(term.view, 'pwd')
    # qtbot_module.keyPress(term.view, Qt.Key_Return)
    term.exec_cmd(PWD)
    qtbot_module.wait(2000)

    # Assert pwd is LOCATION
    qtbot_module.waitUntil(lambda: check_pwd(term, qtbot_module), timeout=TERM_UP)


def test_output_redirection(setup_terminal, qtbot_module):
    """Test if stdout and stderr are redirected on DEV mode."""
    assert spyder_terminal.widgets.main_widget.get_debug_level() > 0

    stdout = osp.join(os.getcwd(), 'spyder_terminal_out.log')
    stderr = osp.join(os.getcwd(), 'spyder_terminal_err.log')
    assert osp.exists(stdout) and osp.exists(stderr)


def test_close_terminal_manually(setup_terminal, qtbot_module):
    """Test if terminal tab is closed after process was finished manually."""
    # Setup widget
    terminal = setup_terminal
    qtbot_module.waitUntil(
        lambda: terminal.get_widget().server_is_ready(), timeout=TERM_UP)
    qtbot_module.wait(2000)

    terminal.create_new_term()
    initial_num = len(terminal.get_widget().get_terms())
    term = terminal.get_widget().get_current_term()
    qtbot_module.waitUntil(
        lambda: check_non_empty_output(term, qtbot_module), timeout=TERM_UP
    )
    qtbot_module.wait(2000)

    term.exec_cmd(EXIT)
    qtbot_module.wait(2000)

    qtbot_module.waitUntil(lambda: check_num_tabs(terminal, initial_num),
                           timeout=TERM_UP)
    final_num = len(terminal.get_widget().get_terms())
    assert final_num == initial_num - 1


def test_terminal_cwd(setup_terminal, qtbot_module):
    """Test if the a new terminal supports cwd  with especial characters."""
    start_dir = os.getcwd()
    new_dir = osp.join(start_dir, 'this is dir with spaces')
    if not osp.exists(new_dir):
        os.mkdir(new_dir)
    os.chdir(new_dir)

    terminal = setup_terminal
    qtbot_module.waitUntil(
        lambda: terminal.get_widget().server_is_ready(), timeout=TERM_UP)
    qtbot_module.wait(2000)

    port = terminal.get_widget().port
    status_code = requests.get('http://127.0.0.1:{}'.format(port)).status_code
    assert status_code == 200

    # Revert cwd
    os.chdir(start_dir)


def test_conda_path_1(setup_terminal, qtbot_module):
    """Test if conda is correctly added to the path of the terminal."""
    terminal = setup_terminal
    qtbot_module.waitUntil(
        lambda: terminal.get_widget().server_is_ready(), timeout=TERM_UP)
    qtbot_module.wait(2000)

    term = terminal.get_widget().get_current_term()
    qtbot_module.waitUntil(
        lambda: check_non_empty_output(term, qtbot_module), timeout=TERM_UP
    )
    qtbot_module.wait(2000)

    # Check that conda list works
    term.exec_cmd("conda env list")
    qtbot_module.wait(1000)
    qtbot_module.waitUntil(
        lambda: check_output(term, "test", qtbot_module), timeout=TERM_UP
    )


def test_conda_path_2(setup_terminal, qtbot_module):
    """Test if conda is correctly added to the path of the terminal."""
    terminal = setup_terminal
    qtbot_module.waitUntil(
        lambda: terminal.get_widget().server_is_ready(), timeout=TERM_UP
    )
    qtbot_module.wait(2000)

    term = terminal.get_widget().get_current_term()
    qtbot_module.waitUntil(
        lambda: check_non_empty_output(term, qtbot_module), timeout=TERM_UP
    )
    qtbot_module.wait(2000)

    # Try to deactivate the current environment
    term.exec_cmd("conda deactivate")
    qtbot_module.wait(1000)
    qtbot_module.waitUntil(
        lambda: check_output(term, "base", qtbot_module), timeout=TERM_UP
    )


def test_zoom(setup_terminal, qtbot_module):
    """Test zoom level is increasing and decreasing."""
    terminal = setup_terminal
    qtbot_module.waitUntil(
        lambda: terminal.get_widget().server_is_ready(), timeout=TERM_UP)
    qtbot_module.wait(2000)

    term = terminal.get_widget().get_current_term()
    original_zoom = term.get_conf("zoom")

    term.view.increase_font()
    term.view.increase_font()
    term.view.increase_font()

    # Check the zoom increases three times
    assert term.get_conf("zoom") == original_zoom + 3

    term.view.decrease_font()
    term.view.decrease_font()

    # Check the zoom decreases two times
    assert term.get_conf("zoom") == original_zoom + 1


def test_zoom_new_term(setup_terminal, qtbot_module):
    """Test zoom level is correct when creating a new terminal."""
    terminal = setup_terminal
    qtbot_module.waitUntil(
        lambda: terminal.get_widget().server_is_ready(), timeout=TERM_UP)
    qtbot_module.wait(2000)

    term = terminal.get_widget().get_current_term()

    term.view.increase_font()
    term.view.increase_font()
    term1_zoom = term.get_conf("zoom")

    terminal.create_new_term()
    term = terminal.get_widget().get_current_term()
    new_zoom = term.get_conf("zoom")

    assert term1_zoom == new_zoom


@flaky(max_runs=3)
@pytest.mark.skipif(
    QT6,
    reason="Quite flaky with Qt6 (scrollbar state result is empty)",
)
def test_scrollbar_visible(setup_terminal, qtbot_module):
    """
    The scrollbar stays visible when there's output to scroll, like before
    xterm 6, whose scrollbar only shows while scrolling or hovering.
    """
    terminal = setup_terminal
    qtbot_module.waitUntil(
        lambda: terminal.get_widget().server_is_ready(), timeout=TERM_UP
    )
    qtbot_module.wait(2000)

    term = terminal.get_widget().get_current_term()
    qtbot_module.wait(4000)
    if os.name == "nt":
        term.exec_cmd('FOR /L %i IN (1,1,300) DO @echo %i')
    else:
        term.exec_cmd('seq 1 300')
    qtbot_module.wait(5000)

    def scrollbar_state_check():
        with qtbot_module.waitCallback(timeout=20000) as cb:
            term.view.document.runJavaScript(SCROLLBAR_STATE, cb)
        if cb.args[0] and len(cb.args[0]) == 7:
            (opacity, width, slider_height, bar_height, track, handle,
            native_width) = cb.args[0]
            assert float(opacity) == 1
            assert width > 0
            assert 0 < slider_height <= bar_height

            # It has the colors of Spyder's scrollbars in the current theme
            from spyder.utils.palette import SpyderPalette
            assert track == css_rgb(SpyderPalette.COLOR_BACKGROUND_1)
            assert handle == css_rgb(SpyderPalette.COLOR_BACKGROUND_6)

            # The native scrollbar of xterm's viewport, which xterm 6 doesn't use,
            # doesn't show behind it
            assert native_width == 0
            return True
        else:
            return False

    qtbot_module.waitUntil(scrollbar_state_check, timeout=TERM_UP)


@pytest.mark.skipif(os.name == 'nt', reason="Uses printf")
def test_exec_cmd_quotes(setup_terminal, qtbot_module):
    """Commands with quotes and backslashes run as they are."""
    terminal = setup_terminal
    widget = terminal.get_widget()
    widget.create_new_term()
    term = widget.get_current_term()
    qtbot_module.waitUntil(
        lambda: check_non_empty_output(term, qtbot_module), timeout=TERM_UP
    )
    qtbot_module.wait(2000)

    term.exec_cmd("""printf 'OUT:%s\\n' "it's \\"quoted\\"" 'back\\slash'""")
    qtbot_module.wait(2000)

    def has_output():
        with qtbot_module.waitCallback(timeout=20000) as cb:
            term.view.document.runJavaScript(PREFIX + "getTerminalLines()", cb)

        # Rows come padded with spaces, without newlines. The command
        # itself doesn't contain the "OUT:" prefix followed by the text.
        text = str(cb.args[0] or '')
        result = 'OUT:it\'s "quoted"' in text and 'OUT:back\\slash' in text
        return result

    qtbot_module.waitUntil(has_output, timeout=TERM_UP)
