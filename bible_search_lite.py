import sys
import os
import sqlite3
import urllib.request
import urllib.error
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QLabel,
                             QCheckBox, QPushButton, QComboBox, QLineEdit,
                             QVBoxLayout, QHBoxLayout, QSplitter, QFrame,
                             QScrollArea, QListWidget, QMessageBox, QProgressDialog)
from PyQt6.QtCore import Qt, pyqtSignal, QSize, QThread, QObject, QEvent
from PyQt6.QtGui import QFont, QColor, QPalette, QIntValidator

# Version number
VERSION = "1.1.7"


# --------------------------------------------------------------------------
# Finishing a partial update (Dec 2026, v1.1.7)
# --------------------------------------------------------------------------
# The updater in v1.1.6 and earlier replaced only this one file.  This
# version needs newer copies of the files it imports, so after such an
# update it could not start.  The tell-tale sign is VERSION.txt: every
# full install and full update writes it, the old updater did not.  When
# VERSION.txt names a different version from the VERSION above, this file
# arrived alone, so the rest of the release is fetched now, before
# anything else is imported, and the program starts again.
#
# Only the Python standard library is used here, because the other
# program files cannot be trusted until the repair is done.

def _finish_partial_update():
    """
    If VERSION.txt shows this file was updated on its own, download the
    other program files of this release (listed in the release's
    update_files.txt), back up the old ones, and restart the program.

    Does nothing when the versions agree, when VERSION.txt is missing
    (a development folder), or after one repair attempt.  A failed
    download leaves every file as it was.
    """
    import re
    import time
    import shutil

    if os.environ.get("BSL_REPAIR_DONE"):
        return                                   # one attempt only
    here = os.path.dirname(os.path.abspath(__file__))
    version_file = os.path.join(here, "VERSION.txt")
    try:
        with open(version_file, encoding="utf-8") as handle:
            installed = handle.read().strip().lstrip("vV")
    except OSError:
        return                                   # no VERSION.txt: leave alone
    if not installed or installed == VERSION:
        return

    tag = "v" + VERSION
    base = f"https://raw.githubusercontent.com/andyinva/bible-search-lite/{tag}/"
    print(f"Bible Search Lite {VERSION}: the other program files are still "
          f"from {installed}. Fetching them from release {tag}...")

    def fetch(rel_path):
        request = urllib.request.Request(base + rel_path,
                                         headers={"User-Agent": "BibleSearchLite"})
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.read()

    try:
        listing = fetch("update_files.txt").decode("utf-8")
        files = [line.strip() for line in listing.splitlines()
                 if line.strip() and not line.strip().startswith("#")]
        downloads = {}
        for rel_path in files:
            # Only plain relative paths inside the program folder
            if not re.fullmatch(r"[A-Za-z0-9_./-]+", rel_path) or ".." in rel_path:
                raise ValueError(f"unexpected file name in update_files.txt: {rel_path}")
            if rel_path == "bible_search_lite.py":
                continue                         # this file is already new
            data = fetch(rel_path)
            if rel_path.endswith(".py"):
                compile(data, rel_path, "exec")  # must be readable Python
            downloads[rel_path] = data
    except Exception as error:                   # nothing has been changed yet
        print(f"Could not fetch the rest of release {tag} ({error}).\n"
              f"Please use File > Check for Updates, or reinstall with setup.py.")
        return

    # Everything arrived: keep the old files, then put the new ones in place
    backup = os.path.join(here, "update_backup",
                          "partial_update_" + time.strftime("%Y%m%d_%H%M%S"))
    for rel_path, data in downloads.items():
        target = os.path.join(here, rel_path)
        if os.path.exists(target):
            os.makedirs(os.path.dirname(os.path.join(backup, rel_path)), exist_ok=True)
            shutil.copy2(target, os.path.join(backup, rel_path))
        os.makedirs(os.path.dirname(target) or here, exist_ok=True)
        with open(target, "wb") as handle:
            handle.write(data)
    print(f"Updated {len(downloads)} files (old copies in {backup}). Restarting...")

    os.environ["BSL_REPAIR_DONE"] = "1"
    command = [sys.executable, os.path.abspath(__file__)] + sys.argv[1:]
    if os.name == "nt":
        # On Windows os.execv does not quote arguments, so a folder such
        # as "C:\\Users\\Andrew Hopkins" would break it: start a fresh
        # copy of the program instead, and end this one.
        import subprocess
        subprocess.Popen(command, cwd=here)
        sys.exit(0)
    os.execv(sys.executable, command)


if __name__ == "__main__":
    _finish_partial_update()

# Import custom UI components, config, and controllers from refactored modules
from bible_search_ui.ui.widgets import VerseItemWidget, VerseListWidget, SectionWidget
from bible_search_ui.ui.dialogs import (TranslationSelectorDialog, FontSettingsDialog,
                                        SearchFilterDialog, BookSelectorDialog)
from bible_search_ui.config import ConfigManager
from bible_search_ui.controllers import SearchController

# Import subject management (Windows 4 & 5)
from subject_manager import SubjectManager

# Book groups for filtering searches.
# Every group except "All Books" also becomes a Quick Select button in
# the Select Books dialog, in the order listed here - so adding a new
# group to this dictionary automatically adds a new button.
BOOK_GROUPS = {
    "All Books": [],  # Empty list means no filter
    "Old Testament": [
        "Genesis", "Exodus", "Leviticus", "Numbers", "Deuteronomy",
        "Joshua", "Judges", "Ruth", "1 Samuel", "2 Samuel", "1 Kings", "2 Kings",
        "1 Chronicles", "2 Chronicles", "Ezra", "Nehemiah", "Esther",
        "Job", "Psalms", "Proverbs", "Ecclesiastes", "Song of Solomon",
        "Isaiah", "Jeremiah", "Lamentations", "Ezekiel", "Daniel",
        "Hosea", "Joel", "Amos", "Obadiah", "Jonah", "Micah",
        "Nahum", "Habakkuk", "Zephaniah", "Haggai", "Zechariah", "Malachi"
    ],
    "New Testament": [
        "Matthew", "Mark", "Luke", "John", "Acts",
        "Romans", "1 Corinthians", "2 Corinthians", "Galatians", "Ephesians",
        "Philippians", "Colossians", "1 Thessalonians", "2 Thessalonians",
        "1 Timothy", "2 Timothy", "Titus", "Philemon",
        "Hebrews", "James", "1 Peter", "2 Peter",
        "1 John", "2 John", "3 John", "Jude", "Revelation"
    ],
    "Torah": [
        "Genesis", "Exodus", "Leviticus", "Numbers", "Deuteronomy"
    ],
    "History Books": [
        "Joshua", "Judges", "Ruth", "1 Samuel", "2 Samuel", "1 Kings", "2 Kings",
        "1 Chronicles", "2 Chronicles", "Ezra", "Nehemiah", "Esther"
    ],
    "Wisdom Books": [
        "Job", "Psalms", "Proverbs", "Ecclesiastes", "Song of Solomon"
    ],
    "Major Prophets": [
        "Isaiah", "Jeremiah", "Lamentations", "Ezekiel", "Daniel"
    ],
    "Minor Prophets": [
        "Hosea", "Joel", "Amos", "Obadiah", "Jonah", "Micah",
        "Nahum", "Habakkuk", "Zephaniah", "Haggai", "Zechariah", "Malachi"
    ],
    "Gospels": [
        "Matthew", "Mark", "Luke", "John"
    ],
    "Epistles": [
        "Romans", "1 Corinthians", "2 Corinthians", "Galatians", "Ephesians",
        "Philippians", "Colossians", "1 Thessalonians", "2 Thessalonians",
        "1 Timothy", "2 Timothy", "Titus", "Philemon",
        "Hebrews", "James", "1 Peter", "2 Peter",
        "1 John", "2 John", "3 John", "Jude"
    ]
}

class SelectionManager:
    """Manages verse selections across all windows"""

    def __init__(self):
        self.active_window = None
        self.window_selections = {}  # window_id -> set of verse_ids
        
    def register_window(self, window_id, verse_list_widget):
        """Register a verse list widget"""
        self.window_selections[window_id] = set()
        verse_list_widget.selection_changed.connect(
            lambda: self.update_selections(window_id, verse_list_widget.get_selected_verses())
        )
        
    def update_selections(self, window_id, selected_verses):
        """Update selections for a window"""
        self.window_selections[window_id] = set(selected_verses)
        
    def set_active_window(self, window_id):
        """Set the currently active window"""
        self.active_window = window_id
        
    def get_active_selections(self):
        """Get selections from the currently active window"""
        if self.active_window and self.active_window in self.window_selections:
            return list(self.window_selections[self.active_window])
        return []
        
    def clear_selections(self, window_id=None):
        """Clear selections for a window or all windows"""
        if window_id:
            self.window_selections[window_id] = set()
        else:
            for window_id in self.window_selections:
                self.window_selections[window_id] = set()


class EnterKeyFilter(QObject):
    """
    Runs a callback when the Enter (or keypad Enter) key is pressed in a
    widget, and then consumes the key press.

    Why this exists:
        The search box is an editable QComboBox. Its inner line edit emits
        returnPressed TWICE for a single Enter press, because the key event
        is passed up to the combo box and forwarded back down again. Simply
        connecting returnPressed to the search would run every search twice.
        By catching the key press here and consuming it, the callback runs
        exactly once and the combo box never sees the key.

    Usage:
        self.enter_filter = EnterKeyFilter(self.perform_search, parent)
        some_line_edit.installEventFilter(self.enter_filter)
    """

    def __init__(self, callback, parent=None):
        """
        Args:
            callback (callable): Function to run when Enter is pressed
            parent (QObject, optional): Owner, keeps this filter alive
        """
        super().__init__(parent)
        self.callback = callback

    def eventFilter(self, obj, event):
        """Catch Enter key presses; pass every other event along untouched."""
        if event.type() == QEvent.Type.KeyPress and \
                event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            # A held-down key sends repeated presses; only the first one
            # should start a search
            if not event.isAutoRepeat():
                self.callback()
            return True  # Consume the key so it is handled only once
        return False


class BibleSearchProgram(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"Bible Search Lite v{VERSION}")

        # Configuration manager
        self.config_manager = ConfigManager("bible_search_lite_config.json")
        self.config_manager = ConfigManager("bible_search_lite_config.json")
        self.config_file = "bible_search_lite_config.json"

        # Message log with timestamps for 2-day retention
        self.message_log = []  # Store as (timestamp, message) tuples
        self.message_retention_days = 2  # Keep messages for 2 days

        # Debug log with timestamps for 2-day retention
        self.debug_log = []  # Store as (timestamp, message) tuples
        self.debug_retention_days = 2  # Keep debug messages for 2 days

        # Set up periodic cleanup timer (runs every 6 hours)
        from PyQt6.QtCore import QTimer
        self.cleanup_timer = QTimer()
        self.cleanup_timer.timeout.connect(self.cleanup_old_messages)
        self.cleanup_timer.start(6 * 60 * 60 * 1000)  # 6 hours in milliseconds

        # Run initial cleanup on startup
        self.cleanup_old_messages()

        # Set initial geometry (will be overridden by load_config if config exists)
        self.setGeometry(100, 100, 1200, 900)

        # Set cross-platform stylesheet for consistent appearance on Windows and Linux
        self.setStyleSheet("""
            QWidget {
                background-color: #f4f4f4;
                color: #000000;
            }
            QPushButton {
                background-color: #ffffff;
                color: #000000;
                border: 1px solid #999999;
                border-radius: 3px;
                padding: 4px 8px;
            }
            QPushButton:hover {
                background-color: #e6f2ff;
                border: 1px solid #0078d4;
            }
            QPushButton:pressed {
                background-color: #cce4f7;
            }
            QPushButton:disabled {
                background-color: #e0e0e0;
                color: #999999;
            }
            QCheckBox {
                color: #000000;
                spacing: 5px;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border: 1px solid #999999;
                border-radius: 2px;
                background-color: #ffffff;
            }
            QCheckBox::indicator:hover {
                border: 1px solid #0078d4;
            }
            QCheckBox::indicator:checked {
                background-color: #0078d4;
                border: 1px solid #0078d4;
                image: url(none);
            }
            QLineEdit, QComboBox {
                background-color: #ffffff;
                color: #000000;
                border: 1px solid #999999;
                padding: 3px;
                border-radius: 2px;
            }
            QLineEdit:focus, QComboBox:focus {
                border: 1px solid #0078d4;
            }
            QLabel {
                color: #000000;
            }
            QTextEdit {
                background-color: #ffffff;
                color: #000000;
                border: 1px solid #999999;
            }
        """)

        # Font settings
        default_font = QFont("IBM Plex Mono", 9)
        self.setFont(default_font)

        # Font size settings (0=current/smallest, 1-4=larger sizes)
        self.title_font_size = 0  # Current: 10px
        self.verse_font_size = 0  # Current: 10px for reference and text
        self.title_font_sizes = [10, 10.5, 11, 11.5, 12, 12.5, 13]  # 7 choices, removed 9 and 9.5, added 12.5 and 13
        self.verse_font_sizes = [10, 10.5, 11, 11.5, 12, 12.5, 13]  # 7 choices, removed 9 and 9.5, added 12.5 and 13

        # Context-sensitive buttons (will be created in setup_ui)
        self.tips_btn = None
        self.export_messages_btn = None

        # NOTE: The old "selection lock" (blinking message in Window 1 and
        # blocked clicks while boxes were checked) has been removed. Each
        # verse window now shows its own selection bar with Copy, Export,
        # Acquire, Select All and Clear All whenever one of its boxes is
        # checked. See VerseListWidget.create_selection_bar() in
        # bible_search_ui/ui/widgets.py and connect_selection_bar() below.

        # Initialize search controller
        self.search_controller = SearchController()

        # Connect search controller signals
        self.search_controller.search_results_ready.connect(self.on_search_results_ready)
        self.search_controller.search_more_results_ready.connect(self.on_search_more_results_ready)
        self.search_controller.search_failed.connect(self.on_search_failed)
        self.search_controller.search_status.connect(self.on_search_status)
        self.search_controller.context_verses_ready.connect(self.on_context_verses_ready)

        # Selection manager
        self.selection_manager = SelectionManager()

        # Subject manager (Windows 4 & 5) - created in setup_ui
        self.subject_manager = None

        # Filter state
        self.last_search_term = ""
        self.last_search_params = {}
        self.current_word_window = 0   # word window size of the last search (0 = off)
        self.filtered_words = None  # None means no filter, list means filter active
        self.available_word_variations = 0  # Count of available word variations for filter
        self.filter_query = None  # The search text the word filter was chosen for

        # Cross-reference history for "Go Back" functionality
        # Each entry is: (verse_reference, references_list, verse_list_state)
        # verse_list_state contains the verse data needed to restore Window 3
        self.cross_ref_history = []

        # Store references to verse list widgets
        self.verse_lists = {}

        # Message label for status updates
        self.message_label = None

        self.setup_ui()  # Create the UI (creates self.main_splitter)

        # Load saved configuration after UI is set up (restores window sizes)
        self.load_config()
        self.add_sample_verses()

    def cleanup_old_messages(self):
        """Remove messages older than retention period (2 days)"""
        from datetime import datetime, timedelta

        cutoff_time = datetime.now() - timedelta(days=self.message_retention_days)

        # Clean message log
        self.message_log = [(ts, msg) for ts, msg in self.message_log if ts > cutoff_time]

        # Clean debug log
        self.debug_log = [(ts, msg) for ts, msg in self.debug_log if ts > cutoff_time]

    def log_message(self, message):
        """Add a message to the message log with timestamp"""
        from datetime import datetime

        timestamp = datetime.now()
        self.message_log.append((timestamp, message))

        # Clean up old messages periodically (every 100 messages)
        if len(self.message_log) % 100 == 0:
            self.cleanup_old_messages()

    def set_message(self, message, error=False):
        """Add message to scrollable message history and log it.

        error=True shows the message in red. It is used only when the
        search request itself was written wrongly (for example a wildcard
        without quotation marks), so red always means "fix the search".
        """
        from PyQt6.QtGui import QTextCursor, QTextCharFormat

        if not message:  # Empty message clears the display
            self.message_label.setPlainText("")
        else:
            current_text = self.message_label.toPlainText()

            # The starting text is replaced rather than kept
            if current_text == "Ready to search the Bible...":
                self.message_label.setPlainText("")
                current_text = ""

            # Plain format for normal messages, red for search mistakes
            text_format = QTextCharFormat()
            if error:
                text_format.setForeground(QColor("#d00000"))
            else:
                text_format.setForeground(self.message_label.palette().text())

            # Add the message at the end, keeping the colours of earlier lines
            cursor = self.message_label.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.End)
            if current_text:
                cursor.insertText("\n", QTextCharFormat())
            cursor.insertText(message, text_format)
            self.message_label.setTextCursor(cursor)

            # Auto-scroll to bottom to show newest message
            scrollbar = self.message_label.verticalScrollBar()
            scrollbar.setValue(scrollbar.maximum())

        self.log_message(message)

    def show_message_log(self):
        """Display the message log in a dialog"""
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QTextEdit, QPushButton, QHBoxLayout

        dialog = QDialog(self)
        dialog.setWindowTitle("Message Log")
        dialog.setMinimumSize(800, 600)

        layout = QVBoxLayout(dialog)

        # Text area to display log
        log_text = QTextEdit()
        log_text.setReadOnly(True)
        log_text.setStyleSheet("font-family: monospace; background-color: white;")

        if self.message_log:
            # Format tuples as "[timestamp] message" strings
            formatted_log = [f"[{ts.strftime('%Y-%m-%d %H:%M:%S')}] {msg}" for ts, msg in self.message_log]
            log_text.setPlainText("\n".join(formatted_log))
            # Scroll to bottom to show most recent messages
            log_text.verticalScrollBar().setValue(log_text.verticalScrollBar().maximum())
        else:
            log_text.setPlainText("No messages logged yet.")

        layout.addWidget(log_text)

        # Buttons
        button_layout = QHBoxLayout()

        # Clear log button
        clear_btn = QPushButton("Clear Log")
        clear_btn.clicked.connect(lambda: (self.message_log.clear(), log_text.setPlainText("Message log cleared.")))
        button_layout.addWidget(clear_btn)

        button_layout.addStretch()

        # Close button
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(dialog.accept)
        button_layout.addWidget(close_btn)

        layout.addLayout(button_layout)

        dialog.exec()

    def debug_print(self, *args, **kwargs):
        """Capture print() calls and add to debug log with timestamp, then print to console"""
        import builtins
        from datetime import datetime

        # Convert args to string like self.debug_print() does
        message = ' '.join(str(arg) for arg in args)

        # Add to debug log with timestamp (as tuple for retention)
        timestamp = datetime.now()
        self.debug_log.append((timestamp, message))

        # Clean up old messages periodically (every 100 messages)
        if len(self.debug_log) % 100 == 0:
            self.cleanup_old_messages()

        # Still print to console for real-time viewing
        builtins.print(*args, **kwargs)

    def show_debug_log(self):
        """Display the debug log in a dialog"""
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QTextEdit, QPushButton, QHBoxLayout, QLabel

        dialog = QDialog(self)
        dialog.setWindowTitle("Debug Log (Session)")
        dialog.setMinimumSize(900, 700)

        layout = QVBoxLayout(dialog)

        # Info label
        info_label = QLabel(f"Debug log shows technical messages from the last {self.debug_retention_days} days.")
        info_label.setStyleSheet("color: #666; font-size: 10px; padding: 5px;")
        layout.addWidget(info_label)

        # Text area to display log
        log_text = QTextEdit()
        log_text.setReadOnly(True)
        log_text.setStyleSheet("font-family: monospace; font-size: 10px; background-color: white;")

        if self.debug_log:
            # Format tuples as "[timestamp] message" strings
            formatted_log = [f"[{ts.strftime('%Y-%m-%d %H:%M:%S')}] {msg}" for ts, msg in self.debug_log]
            log_text.setPlainText("\n".join(formatted_log))
            # Scroll to bottom to show most recent messages
            log_text.verticalScrollBar().setValue(log_text.verticalScrollBar().maximum())
        else:
            log_text.setPlainText("No debug messages logged yet.")

        layout.addWidget(log_text)

        # Buttons
        button_layout = QHBoxLayout()

        # Clear log button
        clear_btn = QPushButton("Clear Log")
        clear_btn.clicked.connect(lambda: (self.debug_log.clear(), log_text.setPlainText("Debug log cleared.")))
        button_layout.addWidget(clear_btn)

        button_layout.addStretch()

        # Close button
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(dialog.accept)
        button_layout.addWidget(close_btn)

        layout.addLayout(button_layout)

        dialog.exec()

    def load_available_translations(self):
        """Load available translations from database"""
        import sqlite3
        translations = []
        try:
            db_path = self.search_service.database_path
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT abbreviation, name FROM translations ORDER BY abbreviation")
            translations = [row[0] for row in cursor.fetchall()]
            conn.close()
            self.debug_print(f"✓ Loaded {len(translations)} translations from database")
        except Exception as e:
            self.debug_print(f"⚠️  Error loading translations: {e}")
            # Fallback to common translations if database read fails
            translations = ["KJV", "ASV", "WEB", "YLT"]

        return translations if translations else ["KJV"]

    def setup_ui(self):
        """Set up the main user interface"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(2, 2, 2, 2)  # Flat look: 2px all round, frames carry a 1px line
        main_layout.setSpacing(0)
        
        # Create main vertical splitter
        self.main_splitter = QSplitter(Qt.Orientation.Vertical)
        # Style splitter handles to be visible and easy to grab
        self.main_splitter.setStyleSheet("""
            QSplitter::handle {
                background-color: #d0d0d0;
                border: none;
                height: 4px;
                margin: 1px 0px;
            }
            QSplitter::handle:hover {
                background-color: #4CAF50;
            }
        """)
        main_layout.addWidget(self.main_splitter)
        
        # 1. Message Window with context-sensitive buttons (scrollable history)
        from PyQt6.QtWidgets import QTextEdit
        self.message_label = QTextEdit()
        self.message_label.setReadOnly(True)
        # The message text now fills whatever height Window 1 has (it used
        # to be held to 3 lines). Drag the bar under Window 1 to see more.
        self.message_label.setMinimumHeight(40)
        self.message_label.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.message_label.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.message_label.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        self.message_label.setPlainText("Ready to search the Bible...")
        self.message_label.setStyleSheet("""
            QTextEdit {
                background-color: white;
                padding: 5px;
                border: none;
                font-family: inherit;
            }
        """)

        # Wrap message label and load more button in a beveled frame
        message_frame = QFrame()
        message_frame.setFrameShape(QFrame.Shape.Panel)
        message_frame.setFrameShadow(QFrame.Shadow.Sunken)
        message_frame.setLineWidth(3)
        message_frame.setMidLineWidth(2)
        message_layout = QHBoxLayout(message_frame)
        message_layout.setContentsMargins(0, 0, 0, 0)
        message_layout.setSpacing(5)
        # Window 1 has two pages that share the same space:
        #   page 0  Messages  the utility messages (self.message_label)
        #   page 1  Ask AI    questions put to the AI about the search
        #                     results, with its answers
        # Keeping them apart means a conversation can be copied or saved
        # without any search chatter in it. The "Messages" / "Ask AI"
        # buttons in the title bar switch pages (see show_message_page).
        from PyQt6.QtWidgets import QStackedWidget

        # The conversation so far (questions and answers), read-only
        self.chat_view = QTextEdit()
        self.chat_view.setReadOnly(True)
        self.chat_view.setMinimumHeight(40)
        self.chat_view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.chat_view.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        self.chat_view.setPlaceholderText(
            "Run a Search or Compare, then type a question below and press Enter.\n"
            "Tick the boxes of the verses you want the questions to focus on; "
            "the other verses are sent as context.")
        self.chat_view.setStyleSheet("""
            QTextEdit {
                background-color: white;
                padding: 5px;
                border: none;
                font-family: inherit;
            }
        """)

        # The question row under the conversation
        self.ask_input = QLineEdit()
        self.ask_input.setPlaceholderText("Ask a question about the verses in the Search Results window...")
        self.ask_input.returnPressed.connect(self.on_ask_send)
        self.ask_send_btn = QPushButton("Send")
        self.ask_send_btn.setToolTip("Send the question (or press Enter)")
        self.ask_send_btn.clicked.connect(self.on_ask_send)
        self.ask_summarize_btn = QPushButton("Summarize")
        self.ask_summarize_btn.setToolTip(
            "Ask for the standard summary of the verses.\n"
            "The wording of this request can be changed in Settings.")
        self.ask_summarize_btn.clicked.connect(self.on_ask_summarize)
        self.ask_chapter_cb = QCheckBox("Include whole chapter")
        self.ask_chapter_cb.setChecked(True)
        self.ask_chapter_cb.setToolTip(
            "Also send the rest of the chapter(s) the verses come from, so the AI\n"
            "can read them in context. Used when the verses come from 4 chapters or fewer.")
        self.ask_chapter_cb.stateChanged.connect(lambda state: self.update_ask_status())
        ask_row = QHBoxLayout()
        ask_row.setContentsMargins(4, 2, 4, 0)
        ask_row.setSpacing(5)
        ask_row.addWidget(self.ask_input, stretch=1)
        ask_row.addWidget(self.ask_send_btn)
        ask_row.addWidget(self.ask_summarize_btn)
        ask_row.addWidget(self.ask_chapter_cb)

        # One small line saying what will be sent, and what the last
        # question cost
        self.ask_status_label = QLabel("")
        self.ask_status_label.setStyleSheet("color: #666; font-size: 10px; padding: 0px 6px 2px 6px;")

        ask_page = QWidget()
        ask_page_layout = QVBoxLayout(ask_page)
        ask_page_layout.setContentsMargins(0, 0, 0, 0)
        ask_page_layout.setSpacing(0)
        ask_page_layout.addWidget(self.chat_view, stretch=1)
        ask_page_layout.addLayout(ask_row)
        ask_page_layout.addWidget(self.ask_status_label)

        self.message_stack = QStackedWidget()
        self.message_stack.addWidget(self.message_label)   # page 0
        self.message_stack.addWidget(ask_page)             # page 1
        message_layout.addWidget(self.message_stack)

        # --- Ask AI state (see verse_evaluator.py) ---
        self.chat_markdown = ""            # every finished question and answer so far
        self.conversation = None           # the Conversation now in progress
        self.ask_worker = None             # background thread while a question is out
        self.ask_pending = None            # details of the question now out
        self.chat_cost_total = 0.0         # list-price cost of this program session's questions
        self.eval_model_label = None       # chosen model; None = the default (lowest cost)
        self.eval_instruction = None       # what Summarize asks; None = the standard instruction
        self._splitter_before_eval = None  # window heights to put back after reading answers

        # Load More button (hidden by default, shown when there are more results)
        # How many verses are put into the Search Results window at a time.
        # The first batch appears after a search; this button loads the
        # next batch. The size can be changed in Settings (300 to 2000)
        # and is saved in the config file. Bigger batches take longer to
        # appear, because every verse row has to be built.
        self.results_batch_size = 300
        self.load_more_btn = QPushButton(f"Load Next {self.results_batch_size}")
        self.load_more_btn.setVisible(False)
        self.load_more_btn.clicked.connect(self.load_more_results_batch)
        self.load_more_btn.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: none;
                padding: 8px 16px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
        """)
        message_layout.addWidget(self.load_more_btn)

        # Page buttons for Window 1 (Messages / Ask AI). The one for the
        # page on show is drawn green.
        self.messages_page_btn = self.create_title_button("Messages")
        self.ask_page_btn = self.create_title_button("Ask AI")
        for page_button in (self.messages_page_btn, self.ask_page_btn):
            page_button.setCheckable(True)
            page_button.setStyleSheet(page_button.styleSheet() + """
                QPushButton:checked {
                    background-color: #4CAF50;
                    color: white;
                    border: 1px solid #45a049;
                    font-weight: bold;
                }
            """)
        self.messages_page_btn.setChecked(True)
        self.messages_page_btn.setToolTip("Show the program's messages")
        self.ask_page_btn.setToolTip("Ask the AI questions about the search results")
        self.messages_page_btn.clicked.connect(lambda: self.show_message_page('messages'))
        self.ask_page_btn.clicked.connect(lambda: self.show_message_page('ask'))

        # Buttons that act on the conversation. They are only shown while
        # the Ask AI page is on show.
        self.chat_copy_btn = self.create_title_button("Copy Chat")
        self.chat_copy_btn.setToolTip("Copy the questions and answers to the clipboard")
        self.chat_copy_btn.clicked.connect(self.on_copy_chat)
        self.chat_save_btn = self.create_title_button("Save Chat")
        self.chat_save_btn.setToolTip("Save the questions and answers to a file")
        self.chat_save_btn.clicked.connect(self.on_save_chat)
        self.chat_clear_btn = self.create_title_button("Clear Chat")
        self.chat_clear_btn.setToolTip("Remove the questions and answers and start afresh")
        self.chat_clear_btn.clicked.connect(self.on_clear_chat)
        for chat_button in (self.chat_copy_btn, self.chat_save_btn, self.chat_clear_btn):
            chat_button.setVisible(False)

        # Create context-sensitive buttons
        self.tips_btn = self.create_title_button("Help")
        # Copy and Export for checked verses now live on each window's
        # selection bar. The only export left up here is the Messages
        # database, which has nothing to do with check boxes.
        self.export_messages_btn = self.create_title_button("Export Messages")
        self.export_messages_btn.setToolTip("Export the messages database to a file or printer")

        # Create toggle button for Windows 4 & 5
        self.subject_toggle_btn = QPushButton("📑")  # Document icon
        self.subject_toggle_btn.setFixedSize(24, 24)
        self.subject_toggle_btn.setCheckable(True)  # Make it a toggle button
        self.subject_toggle_btn.setChecked(False)  # Default unchecked
        self.subject_toggle_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.subject_toggle_btn.setToolTip("Show/Hide Subject Features (Windows 4 & 5)")
        self.subject_toggle_btn.clicked.connect(self.on_subject_toggle_clicked)
        # Initial styling (unchecked state)
        self.update_subject_toggle_style(False)

        message_buttons = [self.messages_page_btn, self.ask_page_btn,
                           self.chat_copy_btn, self.chat_save_btn, self.chat_clear_btn,
                           self.tips_btn, self.export_messages_btn, self.subject_toggle_btn]
        message_section = SectionWidget("1. Message Window", message_frame,
                                       show_settings=True, title_buttons=message_buttons, main_window=self)
        self.main_splitter.addWidget(message_section)

        # 2. Search Results
        search_controls = self.create_search_controls()
        search_verses = VerseListWidget("search")
        search_verses.main_window = self  # Enable click-to-activate
        search_verses.verse_navigation_requested.connect(self.on_verse_navigation)
        search_verses.selection_changed.connect(self.update_subject_acquire_button)
        search_verses.selection_changed.connect(self.update_window3_acquire_style)
        self.connect_selection_bar(search_verses)  # Copy / Export / Acquire bar
        # The Ask AI page shows which verses are the focus (the checked ones)
        search_verses.selection_changed.connect(self.update_ask_status)
        self.verse_lists['search'] = search_verses
        self.selection_manager.register_window("search", search_verses)

        search_section = SectionWidget("2. Search Results", search_verses, search_controls, main_window=self)
        self.main_splitter.addWidget(search_section)

        # 3. Reading Window
        reading_controls = self.create_reading_controls()
        reading_verses = VerseListWidget("reading")
        reading_verses.main_window = self  # Enable click-to-activate
        reading_verses.verse_navigation_requested.connect(self.on_verse_navigation)
        reading_verses.selection_changed.connect(self.update_subject_acquire_button)
        reading_verses.selection_changed.connect(self.update_window3_acquire_style)
        self.connect_selection_bar(reading_verses)  # Copy / Export / Acquire bar
        self.verse_lists['reading'] = reading_verses
        self.selection_manager.register_window("reading", reading_verses)

        reading_section = SectionWidget("3. Reading Window", reading_verses, reading_controls,
                                       main_window=self, show_translation=True)
        self.reading_section = reading_section  # Store reference to update translation label
        self.main_splitter.addWidget(reading_section)

        # 4 & 5. Subject Verses and Comments (modular, toggleable, combined)
        # Create subject manager
        self.subject_manager = SubjectManager(self.config_manager, self)
        combined_container, _ = self.subject_manager.create_ui(self.main_splitter)

        # Subject manager handles its own visibility based on config
        if combined_container:
            self.debug_print("✓ Subject features (Windows 4 & 5) initialized as combined unit")
            # Sync toggle button state with current visibility
            self.subject_toggle_btn.setChecked(self.subject_manager.is_visible)
            self.update_subject_toggle_style(self.subject_manager.is_visible)

            # Load subjects into Window 3's subject dropdown
            self.load_subjects_for_reading()
        else:
            self.debug_print("⚠️  Subject features not initialized")

        # Set initial splitter sizes
        self.main_splitter.setSizes([80, 200, 250, 200, 100])
        
        # Connect window focus events AND store reference to main window
        for window_id, verse_list in self.verse_lists.items():
            # Store reference to main window in each verse list
            verse_list.main_window = self
            
            # Create a proper mouse press event handler for each window
            def make_click_handler(wid):
                def handler(event):
                    self.set_active_window(wid)
                    # Call the original mouse press event if it exists
                    return QWidget.mousePressEvent(verse_list, event)
                return handler
            
            verse_list.mousePressEvent = make_click_handler(window_id)
            
        # Start with no active window - user must click to activate
        self.active_window_id = None
        # Set all windows to inactive state initially
        for wid, verse_list in self.verse_lists.items():
            verse_list.set_active(False)
        self.update_acquire_button_state()
        
    def update_acquire_button_state(self):
        """Update Acquire button highlighting based on available selections"""
        # Check if any window (except subject) has selected verses
        has_selections = False
        for window_id, verse_list in self.verse_lists.items():
            if window_id != 'subject' and verse_list.get_selected_count() > 0:
                has_selections = True
                break
        
        # Update acquire button style
        if hasattr(self, 'acquire_button'):
            if has_selections:
                self.acquire_button.setStyleSheet("""
                    QPushButton {
                        background-color: #4CAF50;
                        border: 2px solid #45a049;
                        color: white;
                        padding: 4px 8px;
                        border-radius: 2px;
                        min-width: 50px;
                        font-weight: bold;
                    }
                    QPushButton:hover {
                        background-color: #45a049;
                    }
                """)
                self.debug_print(f"Acquire button highlighted - selections available")
            else:
                self.acquire_button.setStyleSheet(self.get_button_style())
                self.debug_print(f"Acquire button normal - no selections available")

    def update_subject_acquire_button(self):
        """Update the Acquire button state and style in Window 4 when selections change in Windows 2 or 3"""
        if not self.subject_manager:
            return

        # If Windows 4 & 5 are not visible, the verse_manager won't exist yet
        if not self.subject_manager.verse_manager:
            return

        # Check if there are any selected verses in Windows 2 or 3
        search_count = self.verse_lists['search'].get_selected_count()
        reading_count = self.verse_lists['reading'].get_selected_count()
        has_selections = (search_count > 0) or (reading_count > 0)

        # Check if a subject is selected in EITHER Window 3 OR Window 4
        # This allows using Window 3's subject dropdown to enable Window 4's Acquire button
        has_subject_in_window4 = self.subject_manager.verse_manager.current_subject_id is not None
        has_subject_in_window3 = bool(self.reading_subject_combo.currentText().strip())
        has_subject = has_subject_in_window4 or has_subject_in_window3

        self.subject_manager.verse_manager.acquire_btn.setEnabled(has_subject and has_selections)

        # Green style when selections are available and subject is selected
        green_style = """
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: 2px solid #45a049;
                border-radius: 3px;
                padding: 4px 8px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
        """

        # Normal style
        normal_style = self.get_button_style()

        # Apply green style if both conditions met, otherwise normal
        if has_subject and has_selections:
            self.subject_manager.verse_manager.acquire_btn.setStyleSheet(green_style)
        else:
            self.subject_manager.verse_manager.acquire_btn.setStyleSheet(normal_style)

        self.debug_print(f"Subject Acquire button: W4_subject={has_subject_in_window4}, W3_subject={has_subject_in_window3}, selections={has_selections}, search={search_count}, reading={reading_count}")

    def update_window3_acquire_style(self):
        """Update Window 3 Acquire button styling and enabled state based on selections"""
        # Check if there are any selected verses in Windows 2 or 3
        search_count = self.verse_lists['search'].get_selected_count()
        reading_count = self.verse_lists['reading'].get_selected_count()
        has_selections = (search_count > 0) or (reading_count > 0)

        # Check if a subject is selected in Window 3
        has_subject = bool(self.reading_subject_combo.currentText().strip())

        # Enable button only if subject is selected AND there are selections in Windows 2/3
        # This matches Window 4's behavior - Acquire only works with Windows 2/3 verses
        self.send_btn.setEnabled(has_subject and has_selections)

        # Green style when selections are available and subject is selected
        green_style = """
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: 2px solid #45a049;
                border-radius: 3px;
                padding: 4px 8px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
        """

        # Normal style
        normal_style = self.get_button_style()

        # Apply green style if both conditions met, otherwise normal
        if has_subject and has_selections:
            self.send_btn.setStyleSheet(green_style)
        else:
            self.send_btn.setStyleSheet(normal_style)

    def connect_selection_bar(self, verse_list):
        """
        Connect one window's selection bar buttons to the main window.

        Every VerseListWidget (Windows 2, 3 and 4) has a selection bar that
        appears when a box is checked. The bar only emits signals; this
        method wires those signals to the methods that do the work. Each
        signal carries the window_id, so the action applies to that
        window's checked verses and no other window's.

        Args:
            verse_list (VerseListWidget): The window whose bar to connect
        """
        verse_list.copy_requested.connect(self.copy_checked_verses)
        verse_list.export_requested.connect(self.export_checked_verses)
        verse_list.acquire_requested.connect(self.acquire_from_window)

    def create_title_button(self, text):
        """Create a standardized button for section title bars"""
        from PyQt6.QtWidgets import QPushButton
        from PyQt6.QtCore import Qt

        button = QPushButton(text)
        button.setFixedHeight(24)
        button.setMinimumWidth(60)

        # Don't steal focus when clicked - preserve active window
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        button.setStyleSheet("""
            QPushButton {
                background-color: white;
                border: 1px solid #999;
                border-radius: 3px;
                padding: 2px 8px;
                font-size: 10px;
            }
            QPushButton:hover {
                background-color: #e0e0e0;
                border: 1px solid #666;
            }
            QPushButton:disabled {
                background-color: #f0f0f0;
                color: #999;
                border: 1px solid #ccc;
            }
        """)
        # Connect to placeholder methods (will add functionality later)
        if text == "Tips" or text == "Help":
            button.clicked.connect(self.on_tips_clicked)
        elif text == "Export Messages":
            button.clicked.connect(self.on_export_messages_clicked)
        return button

    def create_search_controls(self):
        """Create controls for the search section - SINGLE ROW LAYOUT"""
        controls_widget = QWidget()
        layout = QHBoxLayout(controls_widget)  # Changed to single HBoxLayout
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)

        # Left side - search controls
        self.search_input = QComboBox()
        self.search_input.setMinimumWidth(200)  # Reduced to fit in single row
        self.search_input.setEditable(True)
        self.search_input.setStyleSheet(self.get_combobox_style())
        self.search_input.lineEdit().setPlaceholderText("Enter search terms...")
        # Search history will be populated from config in load_config()

        # Connect signal to update search button style when text changes
        self.search_input.lineEdit().textChanged.connect(self.update_search_button_style)
        self.search_input.lineEdit().textChanged.connect(self.on_search_text_changed_for_filter)

        # Pressing Enter in the search box runs the search, exactly the same
        # as clicking the Search button (both call perform_search).
        # EnterKeyFilter is used instead of the returnPressed signal because
        # a combo box's line edit fires that signal twice per key press.
        self.enter_search_filter = EnterKeyFilter(self.perform_search, self)
        self.search_input.lineEdit().installEventFilter(self.enter_search_filter)
        # The key can also arrive at the combo box itself (for example when
        # the box has keyboard focus but the typing cursor is not active).
        # The combo box then hands the key to its line edit internally, which
        # skips any filter installed on the line edit, so filter it here too.
        # Only one of the two ever sees a given key press (the filter consumes
        # it), so the search still runs exactly once.
        self.search_input.installEventFilter(self.enter_search_filter)

        # An editable combo box normally adds whatever is typed to its list
        # when Enter is pressed. Search history is managed by hand (it is only
        # saved when a search finds results, in on_search_results_ready), so
        # turn the automatic insert off to keep failed searches out of it.
        self.search_input.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)

        self.search_button = QPushButton("Search")
        self.search_button.clicked.connect(self.perform_search)
        self.search_button.setStyleSheet(self.get_button_style())  # Start gray (empty)

        # Compare button: a second kind of search. It lists each King
        # James verse once and shows underneath it how the other
        # translations word that verse (see perform_compare_search).
        self.compare_button = QPushButton("Compare")
        self.compare_button.clicked.connect(self.perform_compare_search)
        self.compare_button.setStyleSheet(self.get_button_style())
        self.compare_button.setToolTip(
            "Compare search: show each King James verse once, with the\n"
            "different wording of the other translations underneath it")

        # Ask button: opens the Ask AI page of Window 1, where questions
        # can be put to Claude (an AI model) about the verses showing in
        # this window. Needs an API key, entered under Settings.
        # See on_ask_clicked and verse_evaluator.py.
        self.ask_button = QPushButton("Ask")
        self.ask_button.clicked.connect(self.on_ask_clicked)
        self.ask_button.setStyleSheet(self.get_button_style())
        self.ask_button.setToolTip(
            "Ask the AI questions about the verses showing in this window.\n"
            "Tick the verses you want to focus on; the rest are sent as context.\n"
            "Needs an API key (Settings, Ask AI Settings).")

        # --- Compare search state ---
        self.compare_mode = False            # True while Window 2 shows compare results
        self._compare_requested = False      # Set by the Compare button for one search
        self.compare_base = "KJV"            # Translation everything is compared against
        self.compare_translations = []       # Translations compared in the current results
        self.compare_info = {}               # verse_id -> (verse key, found_in, match words)
        self.compare_source = None           # ComparisonSource, created on first use
        # Fold routine old/modern English differences together (thee/you,
        # hath/has, LORD/Jehovah). Settings dialog toggle, saved in config.
        self.compare_hide_routine = True

        clear_button = QPushButton("Clear")
        clear_button.clicked.connect(self.clear_search_and_reading)
        clear_button.setStyleSheet(self.get_button_style())
        
        delete_verses_btn = QPushButton("Delete")
        # Translation selector button
        self.translations_button = QPushButton("Translations (1)")
        self.translations_button.clicked.connect(self.show_translation_selector)
        self.translations_button.setStyleSheet(self.get_button_style())

        # Store selected translations (default: KJV only)
        self.selected_translations = ["KJV"]

        # Include the 3-letter translation code (e.g. "KJV") in verse
        # references when copying to the clipboard or exporting/printing.
        # Toggled from the Settings dialog and saved in the config file.
        self.include_translation_code = True

        # Paragraph format for copied/exported/printed verses: a run of verses
        # in a row becomes one paragraph, with only the verse number before
        # each verse after the first (see verse_format.py). Off = one verse per line.
        self.paragraph_format = False

        # List format without blank lines: when True, copied/exported/printed
        # verses in list format follow one another with no blank line between.
        self.remove_blank_lines = False

        # Search history (will be loaded from config)
        self.search_history = []

        # Book filter button - opens the Select Books dialog directly
        # (the old drop-down menu of groups and books was removed; the
        # groups are now Quick Select buttons inside that dialog)
        self.selected_book_filter = "All Books"  # Track current selection
        # Custom per-book selection made in the "Select Books" dialog.
        # None = no custom selection; otherwise a list of book names that
        # are included in searches (all other books are excluded).
        self.custom_book_selection = None
        # History of the last book selections confirmed with OK in the
        # Select Books dialog (oldest first, newest last).  Each entry is
        # a list of book names.  The dialog's back/forward arrows step
        # through it.  Saved in the config file between sessions.
        self.book_selection_history = []
        self.books_button = QPushButton("All Books")
        self.books_button.setStyleSheet(self.get_button_style())
        self.books_button.clicked.connect(self.show_book_selector_dialog)

        # NEW: Filter button (store as instance variable for highlighting)
        self.filter_button = QPushButton("Filter")
        self.filter_button.setMinimumWidth(100)  # Wide enough for "Filter (999)"
        self.filter_button.setStyleSheet(self.get_button_style())
        self.filter_button.clicked.connect(self.show_filter_dialog)

        # Add left-side controls
        layout.addWidget(self.search_input)
        layout.addWidget(self.search_button)
        layout.addWidget(self.compare_button)
        layout.addWidget(self.ask_button)
        layout.addWidget(clear_button)
        layout.addWidget(self.translations_button)
        layout.addWidget(self.books_button)
        layout.addWidget(self.filter_button)
        
        # Stretch to push checkboxes to the right
        layout.addStretch()
        
        # Right side - checkboxes
        self.case_sensitive_cb = QCheckBox("Case Sensitive")
        self.unique_verse_cb = QCheckBox("Unique Verse")
        self.abbreviate_results_cb = QCheckBox("Abbreviate Results")
        self.abbreviate_results_cb.setChecked(True)  # Default to checked

        # Word window: when ticked, the search words only have to be within
        # this many words of each other, and the stretch may run on into the
        # next verse or verses.  The box beside it takes 1 to 99.
        self.word_window_cb = QCheckBox("Word Window")
        self.word_window_cb.setToolTip(
            "Find all the search words within this many words of each other,\n"
            "even when they run on into the next verse or verses.")
        self.word_window_input = QLineEdit("10")
        self.word_window_input.setValidator(QIntValidator(1, 99, self))   # digits only, 1 to 99
        self.word_window_input.setMaxLength(2)
        self.word_window_input.setFixedWidth(32)
        self.word_window_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.word_window_input.setToolTip("Window size in words (1 to 99)")
        self.word_window_input.setStyleSheet("background-color: white; color: black; border: 1px solid #999;")
        # The number box is only usable while the check box is ticked
        self.word_window_input.setEnabled(False)
        self.word_window_cb.toggled.connect(self.word_window_input.setEnabled)

        layout.addWidget(self.case_sensitive_cb)
        layout.addWidget(self.unique_verse_cb)
        layout.addWidget(self.abbreviate_results_cb)
        layout.addWidget(self.word_window_cb)
        layout.addWidget(self.word_window_input)
        
        return controls_widget

    def get_word_window(self):
        """
        The word window size to search with: 0 when the Word Window box is
        not ticked (or the number box is empty), otherwise 1 to 99.
        """
        if not hasattr(self, 'word_window_cb') or not self.word_window_cb.isChecked():
            return 0
        text = self.word_window_input.text().strip()
        if not text.isdigit():
            return 0
        return max(1, min(99, int(text)))
        
    def create_reading_controls(self):
        """Create controls for the reading window"""
        controls_widget = QWidget()
        controls_widget.setStyleSheet("background-color: #f4f4f4; padding: 3px;")
        layout = QHBoxLayout(controls_widget)
        layout.setContentsMargins(3, 3, 3, 3)

        # Subject dropdown for quick save - LEFT SIDE
        self.reading_subject_combo = QComboBox()
        self.reading_subject_combo.setEditable(True)
        self.reading_subject_combo.setPlaceholderText("Select or create subject...")
        self.reading_subject_combo.setMinimumWidth(200)
        self.reading_subject_combo.currentTextChanged.connect(self.on_reading_subject_changed)
        self.reading_subject_combo.editTextChanged.connect(self.update_window3_create_button_state)
        # Install event filter to detect focus events
        self.reading_subject_combo.lineEdit().installEventFilter(self)

        # Style dropdown for visibility on all platforms
        self.reading_subject_combo.setStyleSheet("""
            QComboBox {
                background-color: white;
                color: black;
                border: 1px solid #999;
                padding: 4px 8px;
                border-radius: 2px;
                min-width: 150px;
            }
            QComboBox:editable {
                background-color: white;
                color: black;
            }
            QComboBox:hover {
                border: 1px solid #666;
            }
            QComboBox::drop-down {
                border: none;
                width: 20px;
            }
            QComboBox::down-arrow {
                image: none;
                border-left: 4px solid transparent;
                border-right: 4px solid transparent;
                border-top: 5px solid #555;
                margin-right: 5px;
            }
            QComboBox QAbstractItemView {
                background-color: white;
                color: black;
                selection-background-color: #0078d4;
                selection-color: white;
                border: 1px solid #999;
            }
            QLineEdit {
                background-color: white;
                color: black;
            }
        """)

        layout.addWidget(self.reading_subject_combo)

        # Create button (creates new subject from dropdown text)
        self.create_subject_btn = QPushButton("Create")
        self.create_subject_btn.clicked.connect(self.on_create_subject_from_reading)
        self.create_subject_btn.setToolTip("Create a new subject with the typed name")
        self.create_subject_btn.setEnabled(False)  # Start disabled until field is focused
        self.create_subject_btn.setStyleSheet(self.get_button_style(active=False))
        layout.addWidget(self.create_subject_btn)

        # Version drop-down: the Bible version shown in the Reading window.
        # Choosing another version shows the same passage in that version.
        self.reading_version_combo = QComboBox()
        self.reading_version_combo.setToolTip("The Bible version shown in the Reading window. "
                                              "Choose another to read the same passage in it.")
        self.reading_version_combo.setMinimumWidth(230)
        self.reading_version_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.reading_version_combo.setStyleSheet("""
            QComboBox {
                background-color: white;
                color: black;
                border: 1px solid #999;
                padding: 4px 8px;
                border-radius: 2px;
            }
            QComboBox QAbstractItemView {
                background-color: white;
                color: black;
                selection-background-color: #0078d4;
                selection-color: white;
            }
        """)
        # activated fires only when the user picks an entry, not when the code sets it
        self.reading_version_combo.activated.connect(self.on_reading_version_chosen)
        layout.addWidget(self.reading_version_combo)

        # Hold: keep the Reading window in the chosen version, whatever version
        # the verse clicked in the Search Results is in
        self.reading_hold_cb = QCheckBox("Hold")
        self.reading_hold_cb.setToolTip("Keep the Reading window in this version, whatever version "
                                        "the verse you click in the Search Results is in")
        self.reading_hold_cb.toggled.connect(self.on_reading_hold_toggled)
        layout.addWidget(self.reading_hold_cb)
        self.reading_hold_translation = None    # the version held (abbreviation), when Hold is ticked

        # Timer to delay Create button state check (wait for user to finish typing)
        from PyQt6.QtCore import QTimer
        self.create_button_check_timer = QTimer()
        self.create_button_check_timer.setSingleShot(True)
        self.create_button_check_timer.timeout.connect(self.check_window3_create_button_state)

        # Acquire button (adds checked verses to selected subject)
        self.send_btn = QPushButton("Acquire")
        self.send_btn.setEnabled(False)  # Disabled until subject selected
        self.send_btn.clicked.connect(self.on_send_to_subject)
        self.send_btn.setToolTip("Acquire checked verses to selected subject")
        layout.addWidget(self.send_btn)
        # Acquire now lives on the selection bar of Windows 2 and 3, so
        # everything to do with checked boxes is in one place. This old
        # button is kept (other code still updates its state) but hidden.
        self.send_btn.setVisible(False)

        # Stretch to push References dropdown to the right
        layout.addStretch()

        # Go Back button - only visible when references are shown
        self.go_back_btn = QPushButton("Go Back →")
        self.go_back_btn.setVisible(False)  # Hidden by default
        self.go_back_btn.clicked.connect(self.on_go_back_references)
        self.go_back_btn.setToolTip("Return to previous reference list")
        self.go_back_btn.setStyleSheet("""
            QPushButton {
                background-color: #2196F3;
                color: white;
                border: 1px solid #1976D2;
                padding: 4px 8px;
                border-radius: 3px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #1976D2;
            }
            QPushButton:disabled {
                background-color: #BDBDBD;
                color: #757575;
                border: 1px solid #9E9E9E;
            }
        """)
        layout.addWidget(self.go_back_btn)

        # Cross-References dropdown - RIGHT SIDE
        self.cross_references_combo = QComboBox()
        self.cross_references_combo.setMinimumWidth(300)
        self.cross_references_combo.addItem("References (0)")
        self.cross_references_combo.setEnabled(False)  # Grayed out by default
        self.cross_references_combo.currentIndexChanged.connect(self.on_cross_reference_selected)

        # Style for References dropdown (will be updated when active)
        self.cross_references_combo.setStyleSheet(self.get_combobox_style())

        layout.addWidget(self.cross_references_combo)

        return controls_widget
        
    def get_button_style(self, active=False):
        """Return consistent button styling

        Args:
            active (bool): If True, return highlighted style for active state
        """
        if active:
            # Highlighted style for active filter
            return """
                QPushButton {
                    background-color: #4CAF50;
                    border: 2px solid #2E7D32;
                    padding: 4px 8px;
                    border-radius: 2px;
                    min-width: 50px;
                    color: white;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #45a049;
                }
                QPushButton:pressed {
                    background-color: #3d8b40;
                }
            """
        else:
            # Normal style
            return """
                QPushButton {
                    background-color: #e0e0e0;
                    border: 1px solid #999;
                    padding: 4px 8px;
                    border-radius: 2px;
                    min-width: 50px;
                    color: #000000;
                }
                QPushButton:hover {
                    background-color: #d0d0d0;
                    color: #000000;
                }
                QPushButton:pressed {
                    background-color: #c0c0c0;
                    color: #000000;
                }
                QPushButton:disabled {
                    background-color: #f0f0f0;
                    color: #999999;
                    border: 1px solid #ccc;
                }
            """

    def flash_button_green(self, button):
        """
        Temporarily flash a button green to indicate successful save.

        Args:
            button (QPushButton): The button to flash green
        """
        from PyQt6.QtCore import QTimer

        # Store original style
        original_style = button.styleSheet()

        # Green flash style (no padding to maintain button size)
        green_style = """
            QPushButton {
                background-color: #4CAF50;
                border: 2px solid #2E7D32;
                color: white;
                font-weight: bold;
            }
        """

        # Apply green style
        button.setStyleSheet(green_style)

        # Restore original style after 500ms
        def restore_style():
            button.setStyleSheet(original_style)
            button.update()  # Force button to repaint

        QTimer.singleShot(500, restore_style)

    def get_combobox_style(self):
        """Return consistent combobox styling"""
        return """
            QComboBox {
                background-color: white;
                border: 1px solid #999;
                padding: 4px 8px;
                border-radius: 2px;
                min-width: 80px;
                color: black;
            }
            QComboBox:hover {
                border: 1px solid #666;
            }
            QComboBox::drop-down {
                border: none;
                width: 20px;
            }
            QComboBox::down-arrow {
                image: none;
                border-left: 4px solid transparent;
                border-right: 4px solid transparent;
                border-top: 5px solid #666;
                margin-right: 5px;
            }
            QComboBox QAbstractItemView {
                background-color: white;
                border: 1px solid #999;
                outline: none;
            }
            QComboBox QAbstractItemView::item {
                padding: 4px;
                min-height: 20px;
                color: black;
                background-color: white;
            }
            QComboBox QAbstractItemView::item:selected {
                background-color: #0078d4;
                color: white;
            }
            QComboBox QAbstractItemView::item:hover {
                background-color: #e6f3ff;
                color: black;
            }
        """

    def create_comment_controls(self):
        """DEPRECATED: Old comment controls - now handled by SubjectCommentManager"""
        # This method is no longer used - kept for reference only
        """Create comment controls with action buttons"""
        controls_widget = QWidget()
        layout = QHBoxLayout(controls_widget)
        layout.setContentsMargins(0, 0, 0, 0)

        # Comment action buttons
        add_comment_button = QPushButton("Add Comment")
        add_comment_button.clicked.connect(self.on_add_comment)
        add_comment_button.setStyleSheet(self.get_button_style())

        edit_button = QPushButton("Edit")
        edit_button.clicked.connect(self.on_edit_comment)
        edit_button.setStyleSheet(self.get_button_style())

        save_button = QPushButton("Save")
        save_button.clicked.connect(self.on_save_comment)
        save_button.setStyleSheet(self.get_button_style())

        delete_button = QPushButton("Delete")
        delete_button.clicked.connect(self.on_delete_comment)
        delete_button.setStyleSheet(self.get_button_style())

        close_button = QPushButton("Close")
        close_button.clicked.connect(self.on_close_comment)
        close_button.setStyleSheet(self.get_button_style())

        layout.addWidget(add_comment_button)
        layout.addWidget(edit_button)
        layout.addWidget(save_button)
        layout.addWidget(delete_button)
        layout.addWidget(close_button)
        layout.addStretch()

        return controls_widget

    def set_active_window(self, window_id):
        """Set the active verse window"""
        self.debug_print(f"Setting active window to: {window_id}")  # Debug output

        # Store the active window id so other components can check it
        self.active_window_id = window_id

        self.selection_manager.set_active_window(window_id)

        # Update visual feedback
        for wid, verse_list in self.verse_lists.items():
            is_active = (wid == window_id)
            verse_list.set_active(is_active)
            self.debug_print(f"Window {wid} active state: {is_active}")  # Debug output

            # Give keyboard focus to the active window for Ctrl+A to work
            if is_active:
                verse_list.setFocus()
                self.debug_print(f"✅ Focus set to window: {wid}")

    def update_filter_button_state(self):
        """Update the Filter button appearance based on filter active state"""
        if self.filtered_words is not None and len(self.filtered_words) > 0:
            # Filter is active - highlight the button and show count
            word_count = len(self.filtered_words)
            total = getattr(self, 'available_word_variations', 0)
            if total > 0:
                # e.g. "Filter (2 of 14)": 2 words chosen out of 14 found
                self.filter_button.setText(f"Filter ({word_count} of {total})")
            else:
                self.filter_button.setText(f"Filter ({word_count})")
            self.filter_button.setStyleSheet(self.get_button_style(active=True))
            self.debug_print(f"🟢 Filter button highlighted - {word_count} word(s) active")
        else:
            # No filter - normal appearance, check if we have available variations to show
            if hasattr(self, 'available_word_variations') and self.available_word_variations > 0:
                self.filter_button.setText(f"Filter ({self.available_word_variations})")
            else:
                self.filter_button.setText("Filter")
            self.filter_button.setStyleSheet(self.get_button_style(active=False))
            self.debug_print("⚪ Filter button normal - no filter active")

    def set_word_filter(self, words):
        """Keep the words chosen in the Filter window.

        The choice is kept for every search of the same search text, so
        the Filter window shows the same ticks when opened again. It is
        cleared when the search text is changed or Clear is clicked.
        """
        self.filtered_words = list(words) if words else None
        self.filter_query = self.search_input.currentText().strip() if words else None
        self.update_filter_button_state()

    def clear_word_filter(self):
        """Forget the Filter choice and set the button back to plain "Filter"."""
        self.filtered_words = None
        self.filter_query = None
        self.available_word_variations = 0
        self._cached_word_counts = None
        self.update_filter_button_state()

    def on_search_text_changed_for_filter(self, text):
        """New search text means a new search, so the old Filter choice goes."""
        if getattr(self, '_refilling_search_box', False):
            return
        if self.filtered_words is None and not self.available_word_variations:
            return
        # Same text as the filter was chosen for: keep it
        if self.filter_query is not None and text.strip() == self.filter_query:
            return
        # The filter count belongs to the last search; once the text
        # differs from that search it no longer applies either.
        if self.filter_query is None and text.strip() == getattr(self, 'current_search_query', None):
            return
        self.clear_word_filter()

    def update_search_button_style(self):
        """Update search button style based on whether search box has text"""
        search_text = self.search_input.currentText().strip()

        if search_text:
            # Has text - blue/active style
            self.search_button.setStyleSheet(self.get_button_style(active=True))
        else:
            # Empty - gray/inactive style
            self.search_button.setStyleSheet(self.get_button_style(active=False))

    def show_book_selector_dialog(self):
        """
        Open the "Select Books" dialog (a checkbox for every Bible book).

        This is the only window the book-filter button opens.  Its
        Quick Select buttons (Old Testament, Torah, Gospels, ...) fill
        in the checkboxes for a whole group of books at once.

        The dialog opens pre-checked with whatever books the current
        filter includes.  The one exception is "All Books" (no filter):
        then every box starts UNCHECKED, on the assumption that the user
        is about to build a fresh set of books from scratch.  On OK, the
        checked books become the new search filter; on Cancel (or the
        window's close button) nothing changes and "All Books" stays.
        """
        # Work out which books are currently included, so the dialog
        # opens showing the current state of the filter
        if self.selected_book_filter == "Custom Selection" and self.custom_book_selection:
            # A custom selection is already active - restore those checks
            currently_included = list(self.custom_book_selection)
        elif self.selected_book_filter == "All Books":
            # No filter active - start with every box unchecked so the
            # user builds a fresh selection (an empty list = check none).
            # Cancel leaves the "All Books" filter untouched.
            currently_included = []
        elif self.selected_book_filter in BOOK_GROUPS:
            # A named group (OT, NT, Gospels, ...) is active
            currently_included = list(BOOK_GROUPS[self.selected_book_filter])
        else:
            # A single individual book is active
            currently_included = [self.selected_book_filter]

        dialog = BookSelectorDialog(
            self,
            ot_books=BOOK_GROUPS["Old Testament"],
            nt_books=BOOK_GROUPS["New Testament"],
            checked_books=currently_included,
            # One Quick Select button per named group, in BOOK_GROUPS
            # order ("All Books" is skipped - Check All covers it)
            book_groups={name: books for name, books in BOOK_GROUPS.items()
                         if name != "All Books"},
            # Previous selections for the dialog's back/forward arrows
            history=self.book_selection_history
        )

        # exec() returns True only if the user clicked OK (Cancel or
        # closing the window leaves the current filter untouched)
        if dialog.exec():
            selected_books = dialog.get_selected_books()
            total_books = len(BOOK_GROUPS["Old Testament"]) + len(BOOK_GROUPS["New Testament"])

            # Remember this selection so the arrows can bring it back
            self.remember_book_selection(selected_books)

            # Does the checked set exactly match a named group (for
            # example after clicking the "Gospels" Quick Select button)?
            # If so the button can show the group's name instead of
            # "Custom (N books)".
            matching_group = None
            for group_name, group_books in BOOK_GROUPS.items():
                if group_name != "All Books" and set(group_books) == set(selected_books):
                    matching_group = group_name
                    break

            if len(selected_books) == total_books:
                # Every book is checked - that is simply "All Books"
                self.custom_book_selection = None
                self.select_book_filter("All Books")
            elif matching_group:
                # The checks match a named group exactly
                self.custom_book_selection = None
                self.select_book_filter(matching_group)
            elif len(selected_books) == 1:
                # Exactly one book checked - treat as an individual book
                # filter so the button shows the book's name
                self.custom_book_selection = None
                self.select_book_filter(selected_books[0])
            else:
                # A real custom subset - remember it and activate it
                self.custom_book_selection = selected_books
                self.select_book_filter("Custom Selection")

    # How many past selections the Select Books dialog remembers
    BOOK_HISTORY_LIMIT = 10

    def remember_book_selection(self, selected_books):
        """
        Add a confirmed book selection to the history list.

        The list holds at most BOOK_HISTORY_LIMIT entries, newest last.
        A selection that is already in the list is moved to the end
        rather than stored twice, and a selection of every book (plain
        "All Books") is not worth remembering, so it is skipped.

        Args:
            selected_books (list): Book names the user checked
        """
        total_books = len(BOOK_GROUPS["Old Testament"]) + len(BOOK_GROUPS["New Testament"])
        if not selected_books or len(selected_books) == total_books:
            return

        entry = list(selected_books)
        # Drop an identical earlier entry so it moves to the newest slot
        self.book_selection_history = [
            h for h in self.book_selection_history if h != entry]
        self.book_selection_history.append(entry)
        # Trim the oldest entries beyond the limit
        self.book_selection_history = \
            self.book_selection_history[-self.BOOK_HISTORY_LIMIT:]
        self.debug_print(f"📚 Book selection history: "
                         f"{len(self.book_selection_history)} entries")

    def select_book_filter(self, filter_name):
        """Handle book filter selection"""
        self.selected_book_filter = filter_name

        # Update button text
        if filter_name == "Custom Selection":
            # Custom set of books chosen in the "Select Books" dialog -
            # show how many books are included, e.g. "Custom (12 books)"
            count = len(self.custom_book_selection or [])
            self.books_button.setText(f"Custom ({count} books)")
        elif filter_name in BOOK_GROUPS and filter_name not in ["All Books", "Old Testament", "New Testament"]:
            # For specific book groups, show the group name
            self.books_button.setText(filter_name)
        elif filter_name in ["Old Testament", "New Testament"]:
            # For testaments, show abbreviated form
            short_name = "OT" if filter_name == "Old Testament" else "NT"
            self.books_button.setText(short_name)
        elif filter_name == "All Books":
            self.books_button.setText("All Books")
        else:
            # For individual books, show the book name
            self.books_button.setText(filter_name)

        # Update button style - highlight if not "All Books"
        if filter_name == "All Books":
            # Normal style for "All Books"
            self.books_button.setStyleSheet(self.get_button_style(active=False))
        else:
            # Green/highlighted style when book filter is active
            self.books_button.setStyleSheet(self.get_button_style(active=True))

        self.debug_print(f"📚 Book filter selected: {filter_name}")

    def on_verse_navigation(self, verse_id):
        """Handle verse navigation between windows"""
        self.debug_print(f"Navigate to verse: {verse_id}")

        # When verse selected in search results, show context in reading window
        if verse_id.startswith("search_"):
            # Load context verses in reading window
            self.load_context_verses(verse_id)

        # When verse clicked in reading window, update cross-references dropdown
        elif verse_id.startswith("reading_"):
            # Get the verse widget to extract reference information
            if verse_id in self.verse_lists['reading'].verse_items:
                item, verse_widget = self.verse_lists['reading'].verse_items[verse_id]
                # Build verse reference from the widget data
                verse_reference = f"{verse_widget.book_abbrev} {verse_widget.chapter}:{verse_widget.verse_number}"
                # Update the cross-references dropdown
                self.update_cross_references_dropdown(verse_reference)
                self.debug_print(f"🔗 Updated cross-references for clicked verse: {verse_reference}")

    def clear_search_and_reading(self):
        """Clear search results, reading window, references dropdown, and subject selections"""
        self.verse_lists['search'].clear_verses()
        self.verse_lists['reading'].clear_verses()

        # Clear translation label in Reading Window
        if hasattr(self, 'reading_section') and hasattr(self.reading_section, 'translation_label') and self.reading_section.translation_label:
            self.reading_section.translation_label.setText("")
        self.set_reading_version_box("")
        self._reading_current = None

        # Clear the cross-references dropdown
        self.cross_references_combo.clear()
        self.cross_references_combo.addItem("References (0)")
        self.cross_references_combo.setEnabled(False)
        self.cross_references_combo.setStyleSheet(self.get_combobox_style())

        # Hide the Go Back button in Window 3
        self.go_back_btn.setVisible(False)

        # Clear subject dropdown in Window 3
        if hasattr(self, 'reading_subject_combo'):
            self.reading_subject_combo.setCurrentIndex(0)  # Reset to empty
            # Reset Window 3 Create button to gray (disabled)
            if hasattr(self, 'create_subject_btn'):
                self.create_subject_btn.setEnabled(False)
                self.create_subject_btn.setStyleSheet(self.get_button_style(active=False))
                # Stop any pending timer check
                if hasattr(self, 'create_button_check_timer'):
                    self.create_button_check_timer.stop()

        # Clear subject dropdown in Window 4
        if self.subject_manager and self.subject_manager.verse_manager:
            self.subject_manager.verse_manager.subject_dropdown.setCurrentIndex(0)
            self.subject_manager.verse_manager.current_subject = None
            self.subject_manager.verse_manager.current_subject_id = None
            # Reset Window 4 Create button to gray (disabled)
            gray_style = """
                QPushButton {
                    background-color: #f0f0f0;
                    color: #999999;
                    border: 1px solid #cccccc;
                    border-radius: 3px;
                    padding: 4px 8px;
                }
            """
            self.subject_manager.verse_manager.create_btn.setEnabled(False)
            self.subject_manager.verse_manager.create_btn.setStyleSheet(gray_style)
            # Stop any pending timer check
            if hasattr(self.subject_manager.verse_manager, 'create_button_check_timer'):
                self.subject_manager.verse_manager.create_button_check_timer.stop()
            # Update button states in Window 4
            self.subject_manager.verse_manager.update_button_states()

        # Clear remaining search results and hide Load More button
        self.remaining_search_results = []
        if hasattr(self, 'all_formatted_verses'):
            self.all_formatted_verses = []
        self.load_more_btn.setVisible(False)

        # Clear filter state and reset filter button
        self.clear_word_filter()

        # Reset book filter to "All Books"
        self.select_book_filter("All Books")

        # Clear the search input box
        self.search_input.setCurrentIndex(-1)
        self.search_input.lineEdit().clear()

        self.set_message("Search results, reading window, references, subjects, and book filter cleared")

    def show_translation_selector(self):
        """Show dialog to select which translations to search"""
        dialog = TranslationSelectorDialog(
            self, 
            self.search_controller.bible_search.translations,
            self.selected_translations
        )
        
        if dialog.exec():
            self.selected_translations = dialog.get_selected_translations()
            self.debug_print(f"Selected translations: {self.selected_translations}")
            # Update button text to show count
            count = len(self.selected_translations)
            self.translations_button.setText(f"Translations ({count})")


    def show_font_settings(self):
        """Show settings menu with multiple options"""
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QPushButton, QCheckBox, QLabel

        dialog = QDialog(self)
        dialog.setWindowTitle("Settings")
        dialog.setMinimumWidth(300)

        layout = QVBoxLayout(dialog)

        # Font Settings button
        font_btn = QPushButton("Font Size Settings")
        font_btn.clicked.connect(lambda: [dialog.accept(), self.show_font_size_dialog()])
        layout.addWidget(font_btn)

        # Check for Updates button
        update_btn = QPushButton("Check for Updates")
        update_btn.clicked.connect(lambda: [dialog.accept(), self.check_for_updates()])
        layout.addWidget(update_btn)

        # Backup & Restore button
        backup_btn = QPushButton("Backup & Restore Subjects")
        backup_btn.clicked.connect(lambda: [dialog.accept(), self.show_backup_restore_dialog()])
        layout.addWidget(backup_btn)

        # Create Desktop Icon button - places a start icon on the
        # Windows or Ubuntu desktop (whichever we are running in).
        # Meant to be the first thing run after installing.
        desktop_icon_btn = QPushButton("Create Desktop Icon")
        desktop_icon_btn.clicked.connect(lambda: [dialog.accept(), self.on_create_desktop_icon()])
        layout.addWidget(desktop_icon_btn)

        # Subject Features toggle
        layout.addWidget(QLabel(""))  # Spacer
        subject_label = QLabel("Subject Features (Windows 4 & 5):")
        layout.addWidget(subject_label)

        subject_checkbox = QCheckBox("Show Subject Verses && Comments")
        subject_checkbox.setChecked(self.subject_manager and self.subject_manager.is_visible)
        subject_checkbox.stateChanged.connect(lambda state: self.toggle_subject_features(state == 2))
        layout.addWidget(subject_checkbox)

        # Ask AI: API key, model and the Summarize instruction
        ai_settings_btn = QPushButton("Ask AI Settings (API key)...")
        ai_settings_btn.clicked.connect(self.show_ask_settings)
        layout.addWidget(ai_settings_btn)

        # Copy / Export options
        layout.addWidget(QLabel(""))  # Spacer
        copy_label = QLabel("Copy && Export Options:")
        layout.addWidget(copy_label)

        # Toggle for including the 3-letter translation code (e.g. "KJV")
        # in front of verse references when copying or exporting/printing.
        # Checked  -> "KJV Gen 1:1  In the beginning..."
        # Unchecked -> "Gen 1:1  In the beginning..."
        translation_code_checkbox = QCheckBox("Include translation code (e.g. KJV) in copied/exported verses")
        translation_code_checkbox.setChecked(self.include_translation_code)
        translation_code_checkbox.stateChanged.connect(
            lambda state: self.set_include_translation_code(state == 2))
        layout.addWidget(translation_code_checkbox)

        # Toggle for paragraph format: a run of verses in a row (same book and
        # chapter) is copied/exported/printed as one paragraph.
        # Unchecked -> one verse per line, each with its full reference (list)
        # Checked   -> "KJV Gen 3:1 Now the serpent ... 2 And the woman ..."
        paragraph_checkbox = QCheckBox("Paragraph format: a run of verses as one paragraph, "
                                       "with only the verse number after the first reference")
        paragraph_checkbox.setChecked(self.paragraph_format)
        paragraph_checkbox.setToolTip("Checked: Gen 3:1 Now the serpent ... 2 And the woman ... 3 But of the fruit ...\n"
                                      "Unchecked: one verse per line, each with its full reference")
        paragraph_checkbox.stateChanged.connect(
            lambda state: self.set_paragraph_format(state == 2))
        layout.addWidget(paragraph_checkbox)

        # Toggle for blank lines between verses in list format
        # Unchecked -> as before (a blank line between verses in exports,
        #              and gaps between verses when pasted into a word processor)
        # Checked   -> the verses follow one another with no blank line
        blank_lines_checkbox = QCheckBox("Remove blank lines between verses and paragraphs")
        blank_lines_checkbox.setChecked(self.remove_blank_lines)
        blank_lines_checkbox.setToolTip("Checked: each verse starts on the next line, with no blank line\n"
                                        "between verses (or paragraphs), when copying, exporting or printing")
        blank_lines_checkbox.stateChanged.connect(
            lambda state: self.set_remove_blank_lines(state == 2))
        layout.addWidget(blank_lines_checkbox)

        # How many verses the Search Results window loads at a time
        from PyQt6.QtWidgets import QComboBox as _QComboBox, QHBoxLayout as _QHBoxLayout
        batch_row = _QHBoxLayout()
        batch_row.addWidget(QLabel("Search results loaded at a time:"))
        batch_combo = _QComboBox()
        batch_choices = [300, 500, 1000, 2000]
        if self.results_batch_size not in batch_choices:
            batch_choices = sorted(batch_choices + [self.results_batch_size])
        for size in batch_choices:
            batch_combo.addItem(f"{size} verses", size)
        batch_combo.setCurrentIndex(batch_choices.index(self.results_batch_size))
        batch_combo.setToolTip(
            "The first batch appears after a search; the Load Next button brings in the next.\n"
            "Larger batches take longer to appear.")
        batch_combo.currentIndexChanged.connect(
            lambda index: self.set_results_batch_size(batch_combo.itemData(index)))
        batch_row.addWidget(batch_combo)
        batch_row.addStretch()
        layout.addLayout(batch_row)

        # Toggle for the Compare search: fold routine old/modern English
        # differences together so only the real differences are listed.
        compare_routine_checkbox = QCheckBox(
            "Compare search: hide routine differences (thee/you, hath/has, LORD/Jehovah)")
        compare_routine_checkbox.setChecked(self.compare_hide_routine)
        compare_routine_checkbox.stateChanged.connect(
            lambda state: self.set_compare_hide_routine(state == 2))
        layout.addWidget(compare_routine_checkbox)

        # Close button
        layout.addWidget(QLabel(""))  # Spacer
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn)

        dialog.exec()

    def on_create_desktop_icon(self):
        """
        Create a start icon on the desktop (Settings menu button).

        Delegates all the real work to the standalone desktop_icon.py
        tool, which detects whether we are on native Windows, WSL, or
        native Linux and places the icon on the matching desktop. The
        result is reported in a message box either way.
        """
        from PyQt6.QtWidgets import QMessageBox

        try:
            from desktop_icon import create_desktop_icon
            success, message = create_desktop_icon()
        except Exception as e:
            success, message = False, f"Could not run the desktop icon tool:\n{e}"

        if success:
            QMessageBox.information(self, "Create Desktop Icon", message)
            self.set_message("✓ Desktop icon created")
        else:
            QMessageBox.warning(self, "Create Desktop Icon", message)
            self.set_message("⚠️  Could not create desktop icon")
        self.debug_print(f"🖥️  Create desktop icon: success={success}")

    def show_font_size_dialog(self):
        """Show dialog to adjust font sizes"""
        dialog = FontSettingsDialog(
            self,
            self.title_font_sizes,
            self.verse_font_sizes,
            self.title_font_size,
            self.verse_font_size
        )

        if dialog.exec():
            self.title_font_size, self.verse_font_size = dialog.get_font_sizes()
            self.apply_font_settings()

    def set_results_batch_size(self, size):
        """
        Change how many verses the Search Results window loads at a time
        (Settings dialog drop-down). Takes effect on the next search and
        on the next click of the Load Next button.

        Args:
            size (int): Number of verses per batch (300 to 2000).
        """
        self.results_batch_size = int(size)
        self.load_more_btn.setText(f"Load Next {self.results_batch_size}")
        self.set_message(f"Search results will load {self.results_batch_size} verses at a time")

    def set_compare_hide_routine(self, hide):
        """
        Turn the folding of routine differences in the Compare search on
        or off (Settings dialog checkbox). Takes effect on the next
        Compare search.

        Args:
            hide (bool): True to treat thee/you, hath/has, LORD/Jehovah
                and similar pairs as the same word; False to list them.
        """
        self.compare_hide_routine = hide
        state_text = "hidden" if hide else "shown"
        self.set_message(f"Routine differences will be {state_text} in the next Compare search")
        self.debug_print(f"⚙️  Compare hide routine differences: {hide}")

    def set_include_translation_code(self, include):
        """
        Turn the 3-letter translation code in copied/exported verse
        references on or off (Settings dialog checkbox).

        Args:
            include (bool): True to include the code (e.g. "KJV Gen 1:1"),
                False to leave it off (e.g. "Gen 1:1")
        """
        self.include_translation_code = include
        state_text = "included" if include else "left off"
        self.set_message(f"Translation code will be {state_text} when copying/exporting")
        self.debug_print(f"⚙️  Include translation code: {include}")

    def set_paragraph_format(self, on):
        """
        Turn paragraph format for copied/exported/printed verses on or off
        (Settings dialog checkbox).

        Args:
            on (bool): True for paragraph format, False for one verse per line
        """
        self.paragraph_format = on
        self.set_message("Copied/exported verses will be in " +
                         ("paragraph format (verse numbers only after the first reference)" if on
                          else "list format (one verse per line)"))
        self.debug_print(f"⚙️  Paragraph format: {on}")

    def set_remove_blank_lines(self, on):
        """
        Turn blank lines between verses (list format) off or on for copying,
        exporting and printing (Settings dialog checkbox).

        Args:
            on (bool): True to leave out the blank lines
        """
        self.remove_blank_lines = on
        self.set_message("List format verses will be " +
                         ("one under another, with no blank lines" if on else "separated by blank lines as before"))
        self.debug_print(f"⚙️  Remove blank lines: {on}")

    def toggle_subject_features(self, show):
        """Toggle visibility of Windows 4 & 5"""
        if not self.subject_manager:
            self.set_message("⚠️  Subject features not initialized")
            return

        if show:
            self.subject_manager.show()
            self.set_message("✓ Subject features enabled")

            # If Window 3 has a subject selected, sync it to Window 4 and load verses
            if hasattr(self, 'reading_subject_combo'):
                subject_name = self.reading_subject_combo.currentText().strip()
                if subject_name and self.subject_manager.verse_manager:
                    # Get subject ID
                    try:
                        cursor = self.subject_manager.db_conn.cursor()
                        cursor.execute("SELECT id FROM subjects WHERE name = ?", (subject_name,))
                        result = cursor.fetchone()
                        if result:
                            subject_id = result['id']
                            # Set Window 4's dropdown to match Window 3
                            self.subject_manager.verse_manager.subject_dropdown.setCurrentText(subject_name)
                            self.subject_manager.verse_manager.current_subject = subject_name
                            self.subject_manager.verse_manager.current_subject_id = subject_id
                            # Load the verses
                            self.subject_manager.verse_manager.load_subject_verses()
                            self.debug_print(f"✓ Auto-loaded subject '{subject_name}' verses into Window 4")
                    except Exception as e:
                        self.debug_print(f"⚠️ Error auto-loading subject: {e}")
        else:
            self.subject_manager.hide()
            self.set_message("✓ Subject features hidden")

    def show_backup_restore_dialog(self):
        """Show dialog with backup and restore options"""
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QPushButton, QLabel

        dialog = QDialog(self)
        dialog.setWindowTitle("Backup & Restore Subjects")
        dialog.setMinimumWidth(400)

        layout = QVBoxLayout(dialog)

        # Info label
        info = QLabel("Backup your subjects, verses, and comments to share with others\nor restore from a backup file.")
        info.setWordWrap(True)
        info.setStyleSheet("padding: 10px; color: #666;")
        layout.addWidget(info)

        # Create Backup button
        backup_btn = QPushButton("📦 Create Backup")
        backup_btn.setMinimumHeight(50)
        backup_btn.setStyleSheet("""
            QPushButton {
                background-color: #2196F3;
                color: white;
                font-size: 12px;
                font-weight: bold;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #1976D2;
            }
        """)
        backup_btn.clicked.connect(lambda: [dialog.accept(), self.create_backup()])
        layout.addWidget(backup_btn)

        # Restore Backup button
        restore_btn = QPushButton("📥 Restore from Backup")
        restore_btn.setMinimumHeight(50)
        restore_btn.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                font-size: 12px;
                font-weight: bold;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #388E3C;
            }
        """)
        restore_btn.clicked.connect(lambda: [dialog.accept(), self.restore_backup()])
        layout.addWidget(restore_btn)

        layout.addSpacing(20)

        # Close button
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn)

        dialog.exec()

    def create_backup(self):
        """Create a backup zip file of all subjects, verses, and comments"""
        from PyQt6.QtWidgets import QFileDialog, QMessageBox
        import json
        import zipfile
        from datetime import datetime

        if not self.subject_manager:
            self.set_message("⚠️  Subject features not available")
            return

        # Ask user where to save backup
        default_filename = f"bible_subjects_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Save Backup File",
            default_filename,
            "Zip Files (*.zip)"
        )

        if not filename:
            return

        try:
            # Export subjects data from database
            cursor = self.subject_manager.db_conn.cursor()

            # Get all subjects
            cursor.execute("SELECT id, name FROM subjects ORDER BY name")
            subjects = cursor.fetchall()

            backup_data = {
                "version": "1.0",
                "created": datetime.now().isoformat(),
                "subjects": []
            }

            # Build a book-order lookup from the main Bible database so
            # each subject's verses can be written to the backup file in
            # biblical order (book, then chapter, then verse) instead of
            # the order they happened to be added to the subject.
            import sqlite3 as _sqlite3
            book_order = {}
            try:
                _bible_conn = _sqlite3.connect(self.search_controller.bible_search.database_path)
                _bible_cursor = _bible_conn.cursor()
                _bible_cursor.execute("SELECT abbreviation, order_index FROM books")
                book_order = {row[0]: row[1] for row in _bible_cursor.fetchall()}
                _bible_conn.close()
            except Exception as e:
                self.debug_print(f"⚠️  Could not load book order for backup: {e}")

            def _biblical_key(verse_row):
                """Sort key: (book position, chapter, verse) parsed from 'Gen 1:1'."""
                try:
                    book, chap_verse = verse_row['verse_reference'].rsplit(' ', 1)
                    chapter_str, verse_str = chap_verse.split(':', 1)
                    return (book_order.get(book, 999), int(chapter_str), int(verse_str))
                except (ValueError, AttributeError):
                    return (999, 0, 0)

            # For each subject, get its verses and comments
            for subject in subjects:
                subject_id = subject['id']
                subject_name = subject['name']

                # Get verses for this subject.
                # NOTE: the column is named verse_reference (the old code
                # queried a nonexistent verse_ref column, which made the
                # backup fail silently).
                cursor.execute("""
                    SELECT verse_reference, verse_text, translation, comments
                    FROM subject_verses
                    WHERE subject_id = ?
                """, (subject_id,))
                verses = cursor.fetchall()

                # Write the verses in biblical order
                verses = sorted(verses, key=_biblical_key)

                subject_data = {
                    "name": subject_name,
                    "verses": [
                        {
                            "reference": v['verse_reference'],
                            "text": v['verse_text'],
                            "translation": v['translation'],
                            "comments": v['comments'] or ""
                        }
                        for v in verses
                    ]
                }

                backup_data["subjects"].append(subject_data)

            # Create zip file with JSON data
            with zipfile.ZipFile(filename, 'w', zipfile.ZIP_DEFLATED) as zipf:
                json_data = json.dumps(backup_data, indent=2)
                zipf.writestr("subjects_backup.json", json_data)

            subject_count = len(backup_data["subjects"])
            verse_count = sum(len(s["verses"]) for s in backup_data["subjects"])

            self.set_message(f"✓ Backup created: {subject_count} subjects, {verse_count} verses")
            self.debug_print(f"✓ Backup saved to: {filename}")

            QMessageBox.information(
                self,
                "Backup Complete",
                f"Successfully backed up:\n\n"
                f"• {subject_count} subjects\n"
                f"• {verse_count} verses with comments\n\n"
                f"File: {filename}"
            )

        except Exception as e:
            self.set_message(f"⚠️  Error creating backup: {e}")
            self.debug_print(f"⚠️  Backup error: {e}")
            QMessageBox.critical(self, "Backup Error", f"Failed to create backup:\n{e}")

    def restore_backup(self):
        """Restore subjects from a backup zip file"""
        from PyQt6.QtWidgets import QFileDialog, QMessageBox, QDialog, QVBoxLayout, QLabel, QPushButton, QRadioButton, QButtonGroup, QLineEdit
        import json
        import zipfile

        if not self.subject_manager:
            self.set_message("⚠️  Subject features not available")
            return

        # Ask user to select backup file
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Select Backup File",
            "",
            "Zip Files (*.zip)"
        )

        if not filename:
            return

        try:
            # Extract and read JSON from zip
            with zipfile.ZipFile(filename, 'r') as zipf:
                json_data = zipf.read("subjects_backup.json").decode('utf-8')
                backup_data = json.loads(json_data)

            self.debug_print(f"✓ Loaded backup file: {filename}")
            self.debug_print(f"✓ Backup version: {backup_data.get('version', 'unknown')}")
            self.debug_print(f"✓ Backup created: {backup_data.get('created', 'unknown')}")

            cursor = self.subject_manager.db_conn.cursor()

            # Get existing subjects
            cursor.execute("SELECT name FROM subjects")
            existing_subjects = {row['name'] for row in cursor.fetchall()}

            restored_count = 0
            merged_count = 0
            renamed_count = 0

            # Process each subject in backup
            for subject_data in backup_data["subjects"]:
                subject_name = subject_data["name"]
                verses = subject_data["verses"]

                # Check if subject already exists
                if subject_name in existing_subjects:
                    # Show conflict resolution dialog
                    action, new_name = self.show_conflict_dialog(subject_name, len(verses))

                    if action == "cancel":
                        continue
                    elif action == "rename":
                        subject_name = new_name
                        renamed_count += 1
                    elif action == "merge":
                        merged_count += 1

                # Get or create subject
                if subject_name in existing_subjects and action != "rename":
                    # Merge into existing subject
                    cursor.execute("SELECT id FROM subjects WHERE name = ?", (subject_name,))
                    subject_id = cursor.fetchone()['id']
                else:
                    # Create new subject
                    cursor.execute("INSERT INTO subjects (name) VALUES (?)", (subject_name,))
                    subject_id = cursor.lastrowid
                    existing_subjects.add(subject_name)

                # Add all verses
                for verse in verses:
                    # Check if verse already exists in this subject
                    # NOTE: the column is named verse_reference (the old
                    # code queried a nonexistent verse_ref column, which
                    # made restoring a backup fail)
                    cursor.execute("""
                        SELECT id FROM subject_verses
                        WHERE subject_id = ? AND verse_reference = ? AND translation = ?
                    """, (subject_id, verse['reference'], verse['translation']))

                    existing_verse = cursor.fetchone()

                    if existing_verse:
                        # Update existing verse (merge comments)
                        verse_id = existing_verse['id']
                        cursor.execute("""
                            UPDATE subject_verses
                            SET comments = ?
                            WHERE id = ?
                        """, (verse['comments'], verse_id))
                    else:
                        # Insert new verse
                        cursor.execute("""
                            INSERT INTO subject_verses (subject_id, verse_reference, verse_text, translation, comments)
                            VALUES (?, ?, ?, ?, ?)
                        """, (subject_id, verse['reference'], verse['text'], verse['translation'], verse['comments']))

                restored_count += 1

            self.subject_manager.db_conn.commit()

            # Reload subjects in dropdowns
            if hasattr(self, 'reading_subject_combo'):
                self.load_subjects_for_reading()
            if self.subject_manager.verse_manager:
                self.subject_manager.verse_manager.load_subjects()

            self.set_message(f"✓ Restored {restored_count} subjects from backup")
            self.debug_print(f"✓ Restore complete: {restored_count} subjects, {merged_count} merged, {renamed_count} renamed")

            QMessageBox.information(
                self,
                "Restore Complete",
                f"Successfully restored backup:\n\n"
                f"• {restored_count} subjects restored\n"
                f"• {merged_count} subjects merged\n"
                f"• {renamed_count} subjects renamed"
            )

        except Exception as e:
            self.set_message(f"⚠️  Error restoring backup: {e}")
            self.debug_print(f"⚠️  Restore error: {e}")
            QMessageBox.critical(self, "Restore Error", f"Failed to restore backup:\n{e}")

    def show_conflict_dialog(self, subject_name, verse_count):
        """Show dialog to resolve subject name conflict"""
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QLabel, QPushButton, QRadioButton, QButtonGroup, QLineEdit, QHBoxLayout

        dialog = QDialog(self)
        dialog.setWindowTitle("Subject Name Conflict")
        dialog.setMinimumWidth(400)

        layout = QVBoxLayout(dialog)

        # Info message
        info = QLabel(f"The subject '{subject_name}' already exists in your database.\n"
                     f"The backup contains {verse_count} verses for this subject.\n\n"
                     f"How would you like to proceed?")
        info.setWordWrap(True)
        info.setStyleSheet("padding: 10px;")
        layout.addWidget(info)

        # Radio button group
        button_group = QButtonGroup(dialog)

        merge_radio = QRadioButton(f"Merge with existing '{subject_name}' (add new verses, keep existing)")
        merge_radio.setChecked(True)
        button_group.addButton(merge_radio, 1)
        layout.addWidget(merge_radio)

        rename_radio = QRadioButton("Import as new subject with different name:")
        button_group.addButton(rename_radio, 2)
        layout.addWidget(rename_radio)

        # Name input for rename option
        name_layout = QHBoxLayout()
        name_layout.addSpacing(30)
        name_input = QLineEdit(f"{subject_name} (imported)")
        name_input.setEnabled(False)
        name_layout.addWidget(name_input)
        layout.addLayout(name_layout)

        rename_radio.toggled.connect(name_input.setEnabled)

        skip_radio = QRadioButton("Skip this subject (don't import)")
        button_group.addButton(skip_radio, 3)
        layout.addWidget(skip_radio)

        layout.addSpacing(20)

        # Buttons
        button_layout = QHBoxLayout()

        ok_btn = QPushButton("OK")
        ok_btn.clicked.connect(dialog.accept)
        button_layout.addWidget(ok_btn)

        button_layout.addStretch()

        cancel_btn = QPushButton("Cancel Restore")
        cancel_btn.clicked.connect(dialog.reject)
        button_layout.addWidget(cancel_btn)

        layout.addLayout(button_layout)

        result = dialog.exec()

        if not result:
            return ("cancel", None)

        if merge_radio.isChecked():
            return ("merge", subject_name)
        elif rename_radio.isChecked():
            new_name = name_input.text().strip()
            if not new_name:
                new_name = f"{subject_name} (imported)"
            return ("rename", new_name)
        else:  # skip
            return ("cancel", None)

    def on_subject_toggle_clicked(self, checked):
        """Handle toggle button click for Windows 4 & 5"""
        self.toggle_subject_features(checked)
        self.update_subject_toggle_style(checked)

    def update_subject_toggle_style(self, is_active):
        """Update the toggle button styling based on state"""
        if is_active:
            # Green/highlighted when active
            self.subject_toggle_btn.setStyleSheet("""
                QPushButton {
                    background-color: #4CAF50;
                    color: white;
                    border: 2px solid #45a049;
                    border-radius: 3px;
                    font-size: 14px;
                    padding: 0px;
                }
                QPushButton:hover {
                    background-color: #45a049;
                    border: 2px solid #3d8b40;
                }
                QPushButton:checked {
                    background-color: #4CAF50;
                    color: white;
                    border: 2px solid #45a049;
                }
            """)
        else:
            # Normal white style when inactive (matches other title buttons)
            self.subject_toggle_btn.setStyleSheet("""
                QPushButton {
                    background-color: white;
                    color: #333;
                    border: 1px solid #999;
                    border-radius: 3px;
                    font-size: 14px;
                    padding: 0px;
                }
                QPushButton:hover {
                    background-color: #f0f0f0;
                    border: 1px solid #666;
                }
                QPushButton:checked {
                    background-color: white;
                    color: #333;
                    border: 1px solid #999;
                }
            """)

    def show_filter_dialog(self):
        """Show filter dialog to select which word variations to include"""
        self.debug_print("🔍 Filter button clicked!")

        # If the filter dialog is already open, close it (toggle behavior)
        if hasattr(self, 'filter_dialog') and self.filter_dialog and self.filter_dialog.isVisible():
            self.debug_print("📦 Filter dialog already open - closing it")
            self.filter_dialog.reject()  # Close as if user clicked Close/X
            return

        # Check if there are search results
        if 'search' not in self.verse_lists:
            self.debug_print("❌ 'search' not in verse_lists")
            self.set_message("No search results to filter. Perform a search first.")
            return

        if not self.verse_lists['search'].verse_items:
            self.debug_print(f"❌ No verse items in search window (count: {len(self.verse_lists['search'].verse_items)})")
            self.set_message("No search results to filter. Perform a search first.")
            return

        self.debug_print(f"✅ Found {len(self.verse_lists['search'].verse_items)} verses in search results")

        # Check if we have cached word counts (to avoid re-extraction delay)
        if hasattr(self, '_cached_word_counts') and self._cached_word_counts:
            self.debug_print("📦 Using cached word counts (instant)")
            word_counts = self._cached_word_counts
        else:
            # Show "Analyzing..." message while extracting word variations
            self.set_message("Analyzing word variations...")
            QApplication.processEvents()  # Force UI update

            # Extract word counts from current search results
            word_counts = self.extract_word_counts()
            self.debug_print(f"📊 Extracted {len(word_counts)} unique words")

            if not word_counts:
                self.set_message("No words found in search results")
                return

            # Cache the word counts for quick reopening
            self._cached_word_counts = word_counts
            self.debug_print("💾 Cached word counts for fast reopening")

            # Note: Don't clear message - let it stay in message history

        # Store the count of available word variations
        self.available_word_variations = len(word_counts)

        self.debug_print("📦 Opening SearchFilterDialog...")
        # Show the filter dialog and store reference for toggle behavior
        # Words chosen earlier for this same search are shown ticked,
        # the rest unticked (all ticked when no filter is set)
        self.filter_dialog = SearchFilterDialog(self, word_counts, self.filtered_words)
        if self.filter_dialog.exec():
            # Get selected words
            selected_words = self.filter_dialog.get_selected_words()

            # Keep the choice for this search text until it changes
            self.set_word_filter(selected_words)

            # Display message about filter
            if self.filtered_words:
                self.set_message(f"Filter applied: {len(self.filtered_words)} word(s) selected. Click Search to re-filter results.")
            else:
                self.set_message("All words unchecked - filter cleared")

        # Clear the dialog reference when it closes
        self.filter_dialog = None

    def _extract_phrase_patterns(self, all_results, query):
        """Extract phrase patterns for word placeholder queries.

        For example, query "who & sent" would extract:
        - "who had sent": 5
        - "who hath sent": 3
        - "who was sent": 2
        etc.

        Returns:
            dict: Mapping of complete phrase -> count
        """
        import re

        phrase_counts = {}

        # Build regex pattern from query with & placeholders
        regex_parts = []
        parts = query.split()

        for part in parts:
            if part == '&':
                # & matches any single word - capture it
                regex_parts.append(r'(\w+)')
            else:
                # Regular word - convert wildcards to regex and capture
                # Both * and % are stem/root wildcards
                word_pattern = part.replace('*', r'\w*').replace('%', r'\w*').replace('?', r'\w')
                regex_parts.append(f'({word_pattern})')

        # Join with \s+ (one or more whitespace)
        regex_pattern = r'\b' + r'\s+'.join(regex_parts) + r'\b'

        self.debug_print(f"📊 Extracting phrase patterns with regex: {regex_pattern}")

        # Extract matching phrases from all results
        for result in all_results:
            # Get text from result
            if isinstance(result, dict):
                text = result.get('Text', '')
            elif hasattr(result, 'text'):
                text = result.text
            else:
                text = str(result)

            # Remove highlight brackets
            text_cleaned = text.replace('[', '').replace(']', '')

            # Find all matches in this verse
            for match in re.finditer(regex_pattern, text_cleaned, flags=re.IGNORECASE):
                # Build the complete matched phrase
                matched_words = match.groups()
                # Capitalize each word for consistent display
                phrase = ' '.join(word.capitalize() for word in matched_words)
                phrase_counts[phrase] = phrase_counts.get(phrase, 0) + 1

        # Print summary
        self.debug_print(f"📊 Found {len(phrase_counts)} unique phrase pattern(s) from {len(all_results)} verses:")
        for phrase, count in sorted(phrase_counts.items(), key=lambda x: (-x[1], x[0]))[:20]:
            self.debug_print(f"   {phrase}: {count}")
        if len(phrase_counts) > 20:
            self.debug_print(f"   ... and {len(phrase_counts) - 20} more")

        return phrase_counts

    def extract_word_counts(self):
        """
        Extract unique words and their counts from ALL search results.
        Re-queries the database to get complete results, not just displayed verses.
        Handles AND searches by extracting patterns for each search term.

        Returns:
            dict: Mapping of word -> count
        """
        import re

        word_counts = {}

        # Get ALL search results from search controller's cached results
        # The search_controller stores all results in all_search_results
        # This is MUCH more efficient than re-querying the database
        all_results = self.search_controller.all_search_results

        if not all_results:
            self.debug_print("⚠️  No search results available in controller")
            self.debug_print("   Falling back to displayed verses only")
            # Fallback: use displayed verses
            all_results = []
            for verse_id, verse_item in self.verse_lists['search'].verse_items.items():
                _, widget = verse_item
                # Create a simple object with text attribute
                class FallbackResult:
                    def __init__(self, text):
                        self.text = text
                all_results.append(FallbackResult(widget.text))

        self.debug_print(f"📊 Extracting from {len(all_results)} total search results (not just displayed {len(self.verse_lists['search'].verse_items)})")

        # Check if query contains & (word placeholder)
        query = self.current_search_query if hasattr(self, 'current_search_query') else ""
        contains_word_placeholder = '&' in query and ' & ' in query

        if contains_word_placeholder:
            # Extract phrase patterns for word placeholder queries
            # For "who & sent", extract patterns like "who had sent", "who hath sent", etc.
            self.debug_print(f"🔍 Query contains word placeholder: '{query}'")
            return self._extract_phrase_patterns(all_results, query)

        # Original logic for non-placeholder queries
        # Get search patterns from current search query
        search_patterns = []
        if hasattr(self, 'current_search_query') and self.current_search_query:
            # Parse the search query to get individual search terms
            search_term = self.current_search_query

            # Split on AND/OR (case insensitive)
            terms = re.split(r'\s+(?:AND|OR)\s+', search_term, flags=re.IGNORECASE)

            # If no AND/OR was found, split on spaces (each word is a separate term)
            # For example: "who sen*" → ["who", "sen*"]
            # But keep quoted phrases together: '"love one another"' → ['"love one another"']
            if len(terms) == 1 and ' ' in terms[0]:
                # Split on spaces, but keep quoted phrases together
                # Use regex to match quoted strings or individual words
                terms = re.findall(r'"[^"]*"|\'[^\']*\'|\S+', terms[0])

            for term in terms:
                term = term.strip()
                if not term:
                    continue

                # Strip parentheses from terms (they're used for grouping in queries)
                term = term.strip('()')
                if not term:
                    continue

                # Check if term is quoted (for exact matching)
                is_quoted = (term.startswith('"') and term.endswith('"')) or \
                           (term.startswith("'") and term.endswith("'"))

                # Remove quotes for pattern building
                term_clean = term.strip('"\'')
                if not term_clean:
                    continue

                term_lower = term_clean.lower()

                # Check if this is a multi-word phrase (contains spaces)
                is_phrase = ' ' in term_lower

                # Build pattern based on whether term is quoted
                if is_quoted:
                    if is_phrase:
                        # Multi-word quoted phrase like "love one another"
                        # Don't add to search_patterns - we'll extract the whole phrase below
                        # Store phrase pattern for later extraction
                        if not hasattr(self, '_phrase_patterns_for_filter'):
                            self._phrase_patterns_for_filter = []
                        # Escape the phrase and match it as a whole
                        phrase_pattern = re.compile(re.escape(term_lower), re.IGNORECASE)
                        self._phrase_patterns_for_filter.append((term_lower, phrase_pattern))
                        continue
                    else:
                        # Single-word quoted term
                        # Check if quoted term contains wildcards
                        # "sing*" should match words starting with "sing"
                        if '*' in term_lower or '%' in term_lower or '?' in term_lower:
                            # Quoted wildcard - build pattern with word boundaries
                            pattern_parts = []
                            pattern_parts.append(r'^')

                            for char in term_lower:
                                if char in ('*', '%'):
                                    # Match word characters including apostrophes
                                    pattern_parts.append(r"[a-zA-Z]*(?:[''][a-zA-Z]*)*")
                                elif char == '?':
                                    pattern_parts.append(r'\w')
                                else:
                                    pattern_parts.append(re.escape(char))

                            pattern_parts.append(r'$')
                            pattern = ''.join(pattern_parts)
                            search_patterns.append(re.compile(pattern))
                        else:
                            # Quoted term without wildcards: exact word match only (strict)
                            # Pattern: ^word$ matches only the exact word
                            pattern = r'^' + re.escape(term_lower) + r'$'
                            search_patterns.append(re.compile(pattern))
                else:
                    # Unquoted term: partial match (matches word containing the term)
                    # Wildcards are NOT supported for unquoted terms - treat as literal characters
                    # For unquoted terms, match words CONTAINING the search term
                    # Example: "sent" matches "sent", "presents", "sentries", "resent"
                    # Example: "sing*" (with asterisk) matches literal "sing*" text
                    # Pattern: ^\w*term\w*$ matches any word containing "term"
                    pattern = r'^\w*' + re.escape(term_lower) + r'\w*$'
                    search_patterns.append(re.compile(pattern))

            self.debug_print(f"🔍 Search patterns for filtering: {[p.pattern for p in search_patterns]}")

        # Check if we have phrase patterns to extract
        has_phrase_patterns = hasattr(self, '_phrase_patterns_for_filter') and self._phrase_patterns_for_filter

        if has_phrase_patterns:
            # Extract phrase occurrences instead of individual words
            phrase_counts = {}
            for result in all_results:
                if isinstance(result, dict):
                    text = result.get('Text', '')
                elif hasattr(result, 'text'):
                    text = result.text
                else:
                    text = str(result)
                text_cleaned = text.replace('[', '').replace(']', '')

                # Search for each phrase pattern
                for phrase_text, phrase_pattern in self._phrase_patterns_for_filter:
                    # Find all occurrences of the phrase in this verse
                    matches = phrase_pattern.findall(text_cleaned)
                    for match in matches:
                        # Normalize phrase to title case for display
                        phrase_normalized = ' '.join(word.capitalize() for word in match.split())
                        phrase_counts[phrase_normalized] = phrase_counts.get(phrase_normalized, 0) + 1

            # Clean up temporary phrase patterns
            del self._phrase_patterns_for_filter

            self.debug_print(f"📊 Found {len(phrase_counts)} unique phrase(s) from {len(all_results)} verses:")
            for phrase, count in sorted(phrase_counts.items(), key=lambda x: (-x[1], x[0])):
                self.debug_print(f"   {phrase}: {count}")

            return phrase_counts

        # Extract words from all results (non-phrase queries)
        for result in all_results:
            # Extract words from verse text
            # IMPORTANT: Remove highlight brackets [  ] and curly braces {  } from text before word extraction
            # Our bracket notation uses [base]{variation} format
            # Results from controller are dicts with 'Text' key
            if isinstance(result, dict):
                text = result.get('Text', '')
            elif hasattr(result, 'text'):
                text = result.text
            else:
                text = str(result)
            text_cleaned = text.replace('[', '').replace(']', '').replace('{', '').replace('}', '')

            # Split on word boundaries, keep alphanumeric words including possessives (father's)
            # Pattern matches: word or word's or word'
            words = re.findall(r"\b[a-zA-Z]+(?:[''][a-zA-Z]*)?\b", text_cleaned)

            for word in words:
                # Only include words that match one of the search patterns
                word_lower = word.lower()
                matches_pattern = False

                if search_patterns:
                    for pattern in search_patterns:
                        if pattern.match(word_lower):
                            matches_pattern = True
                            break
                else:
                    # If no search patterns, include all words (fallback)
                    matches_pattern = True

                if matches_pattern:
                    # Normalize to title case for display
                    word_normalized = word.capitalize()
                    word_counts[word_normalized] = word_counts.get(word_normalized, 0) + 1

        # Print summary of matched words
        self.debug_print(f"📊 Found {len(word_counts)} unique word(s) from {len(all_results)} verses:")
        for word, count in sorted(word_counts.items(), key=lambda x: (-x[1], x[0]))[:20]:
            self.debug_print(f"   {word}: {count}")
        if len(word_counts) > 20:
            self.debug_print(f"   ... and {len(word_counts) - 20} more")

        return word_counts

    def parse_search_patterns(self, search_term):
        """
        Parse search term and extract individual patterns for filtering.
        Handles AND, OR, wildcards, and phrases.

        Args:
            search_term (str): Original search term (e.g., "who AND sent*")

        Returns:
            list: List of regex patterns to match
        """
        import re

        if not search_term:
            return []

        patterns = []

        # Remove quotes
        search_term = search_term.strip().strip('"\'')

        # Split on AND/OR (case insensitive)
        terms = re.split(r'\s+(?:AND|OR)\s+', search_term, flags=re.IGNORECASE)

        for term in terms:
            term = term.strip()
            if not term:
                continue

            # Convert wildcard pattern to regex with word boundaries
            # Handle *, %, and ? wildcards properly
            term_lower = term.lower()
            pattern_parts = []

            # Add start anchor
            pattern_parts.append(r'^')

            # Convert term character by character
            i = 0
            while i < len(term_lower):
                char = term_lower[i]
                if char in ('*', '%'):
                    pattern_parts.append(r'\w*')  # Match word characters
                elif char == '?':
                    pattern_parts.append(r'\w')   # Match single word character
                else:
                    pattern_parts.append(re.escape(char))
                i += 1

            # Add end anchor
            pattern_parts.append(r'$')

            pattern = ''.join(pattern_parts)
            patterns.append(pattern)
            self.debug_print(f"   Pattern: {term} → {pattern}")

        return patterns

    def convert_search_to_regex(self, search_term):
        """
        Convert a search term with wildcards to a regex pattern.

        Args:
            search_term (str): Search term (may include * wildcards)

        Returns:
            str: Regex pattern for matching words
        """
        import re

        if not search_term:
            return None

        # Remove quotes and extra spaces
        search_term = search_term.strip().strip('"\'')

        # If it's a phrase (contains spaces), just use the first word
        if ' ' in search_term:
            search_term = search_term.split()[0]

        # Convert wildcard pattern to regex with word boundaries
        # Handle *, %, and ? wildcards properly
        pattern_parts = []
        starts_with_wildcard = search_term.startswith('*') or search_term.startswith('%')

        # Add word boundary at start if not starting with wildcard
        if not starts_with_wildcard:
            pattern_parts.append(r'\b')

        # Convert term character by character
        i = 0
        while i < len(search_term):
            char = search_term[i]
            if char in ('*', '%'):
                pattern_parts.append(r'\w*')  # Match word characters
            elif char == '?':
                pattern_parts.append(r'\w')   # Match single word character
            else:
                pattern_parts.append(re.escape(char))
            i += 1

        # Always add word boundary at end
        pattern_parts.append(r'\b')

        pattern = ''.join(pattern_parts)
        return pattern

    def apply_word_filter(self, verses):
        """
        Filter verses to only include those containing selected words.
        Also re-applies highlighting to show only the filtered words.

        Args:
            verses (list): List of SearchResult objects

        Returns:
            list: Filtered list of SearchResult objects with updated highlighting
        """
        import re

        if not self.filtered_words:
            return verses

        filtered = []

        # Convert filtered words to lowercase set for case-insensitive matching
        allowed_words_lower = {word.lower() for word in self.filtered_words}
        self.debug_print(f"🔍 Filtering for words: {allowed_words_lower}")

        for verse in verses:
            # IMPORTANT: Remove highlight brackets AND curly braces before word extraction
            # Our bracket notation uses [base]{variation} format for two-color highlighting
            text_cleaned = verse.text.replace('[', '').replace(']', '').replace('{', '').replace('}', '')

            # Extract words from verse text, including possessives (father's)
            # Pattern matches: word or word's or word'
            words = re.findall(r"\b[a-zA-Z]+(?:[''][a-zA-Z]*)?\b", text_cleaned)
            # Normalize to lowercase
            verse_words_lower = {word.lower() for word in words}

            # Check if any of the verse's words are in the allowed set
            matched_words = verse_words_lower & allowed_words_lower
            if matched_words:
                # Re-highlight the verse text to show only the filtered words
                # Build a pattern that matches any of the filtered words (case-insensitive)
                patterns = []
                for word in self.filtered_words:
                    # Escape special regex characters (including apostrophes) and add word boundaries
                    escaped_word = re.escape(word)
                    patterns.append(escaped_word)

                # Combine patterns with OR
                combined_pattern = r'\b(' + '|'.join(patterns) + r')\b'

                # Find all matches and their positions in the cleaned text
                matches = []
                for match in re.finditer(combined_pattern, text_cleaned, re.IGNORECASE):
                    matches.append((match.start(), match.end(), match.group(0)))

                # Sort by position in reverse order to preserve indices when inserting brackets
                matches.sort(key=lambda x: x[0], reverse=True)

                # Apply new highlighting (single-color green only)
                highlighted_text = text_cleaned
                for start, end, matched_text in matches:
                    highlighted_text = highlighted_text[:start] + '[' + matched_text + ']' + highlighted_text[end:]

                # Update the verse text with new highlighting
                verse.text = highlighted_text
                filtered.append(verse)

        self.debug_print(f"✅ Filter kept {len(filtered)} of {len(verses)} verses")
        return filtered

    def apply_font_settings(self):
        """Apply the current font settings to all UI elements"""
        title_size = self.title_font_sizes[self.title_font_size]
        verse_size = self.verse_font_sizes[self.verse_font_size]

        # Update all section titles
        for widget in self.findChildren(SectionWidget):
            for label in widget.findChildren(QLabel):
                if "font-weight: bold" in label.styleSheet():
                    label.setStyleSheet(f"""
                        QLabel {{
                            font-family: "IBM Plex Mono";
                            font-weight: bold;
                            font-size: {title_size}pt;
                            color: #333;
                            background-color: transparent;
                            padding: 2px;
                        }}
                    """)

        # Update all verse items
        for verse_list in self.verse_lists.values():
            for verse_item in verse_list.verse_items.values():
                # Unpack tuple: (QListWidgetItem, VerseItemWidget)
                _, widget = verse_item

                # Update the combined text label (reference + text)
                verse_font = QFont("IBM Plex Mono")
                verse_font.setBold(False)
                verse_font.setPointSizeF(verse_size)  # Use setPointSizeF for fractional sizes
                widget.text_label.setFont(verse_font)
                # Keep the comparison lines (Compare search) in step
                widget.update_comparison_font()

            # Recalculate verse heights after font change
            verse_list.update_item_sizes()

    # ------------------------------------------------------------------
    # Window 1 pages and Ask AI (questions about the search results)
    # ------------------------------------------------------------------

    def show_message_page(self, page):
        """
        Switch Window 1 between its Messages page and its Ask AI page.

        When the Ask AI page is shown and Window 1 is only a few lines
        tall, Window 1 is made taller so the answers can be read. The
        earlier heights are put back on returning to Messages, unless the
        dividers were moved by hand in the meantime.

        Args:
            page (str): 'messages' or 'ask'
        """
        on_ask = (page == 'ask')
        self.message_stack.setCurrentIndex(1 if on_ask else 0)
        self.messages_page_btn.setChecked(not on_ask)
        self.ask_page_btn.setChecked(on_ask)
        for chat_button in (self.chat_copy_btn, self.chat_save_btn, self.chat_clear_btn):
            chat_button.setVisible(on_ask)

        sizes = self.main_splitter.sizes()
        if on_ask:
            self.update_ask_status()
            wanted = 340   # a readable height for a conversation, in pixels
            if sizes and sizes[0] < wanted - 60 and self._splitter_before_eval is None:
                extra = wanted - sizes[0]
                # Take the extra height from Windows 2 and 3 in proportion
                donors = [i for i in (1, 2) if i < len(sizes) and sizes[i] > 0]
                donor_total = sum(sizes[i] for i in donors)
                if donor_total > extra + 200:
                    new_sizes = list(sizes)
                    new_sizes[0] = wanted
                    for i in donors:
                        new_sizes[i] = sizes[i] - int(extra * sizes[i] / donor_total)
                    self._splitter_before_eval = (list(sizes), new_sizes[0])
                    self.main_splitter.setSizes(new_sizes)
        elif self._splitter_before_eval is not None:
            old_sizes, height_given = self._splitter_before_eval
            self._splitter_before_eval = None
            # Only put the heights back if Window 1 was not resized by hand
            if sizes and abs(sizes[0] - height_given) <= 8:
                self.main_splitter.setSizes(old_sizes)

    def get_api_key_store(self):
        """Return the object that reads and writes the API key file."""
        from verse_evaluator import ApiKeyStore
        if not hasattr(self, '_api_key_store'):
            self._api_key_store = ApiKeyStore()
        return self._api_key_store

    def show_ask_settings(self):
        """
        Open the Ask AI Settings window (API key, model and the
        instruction the Summarize button sends) and store what was entered.
        """
        from verse_evaluator import (AskSettingsDialog, DEFAULT_MODEL_LABEL,
                                     DEFAULT_INSTRUCTION)
        store = self.get_api_key_store()
        dialog = AskSettingsDialog(
            self, store.load(),
            self.eval_model_label or DEFAULT_MODEL_LABEL,
            self.eval_instruction or DEFAULT_INSTRUCTION,
            store.path)
        if not dialog.exec():
            return   # Cancel: change nothing

        try:
            store.save(dialog.api_key())
        except OSError as e:
            QMessageBox.warning(self, "Ask AI Settings",
                                f"The API key could not be saved:\n{e}")
            return
        self.eval_model_label = dialog.model_label()
        self.eval_instruction = dialog.instruction()
        if dialog.api_key():
            self.set_message("Ask AI settings saved. Click Ask to put questions about the search results.")
        else:
            self.set_message("Ask AI settings saved (no API key entered).")

    def on_ask_clicked(self):
        """
        Ask button (Window 2): open the Ask AI page of Window 1 and put
        the cursor in the question box, ready to type.
        """
        self.show_message_page('ask')
        self.ask_input.setFocus()

        # Without a key nothing can be asked: explain and offer the settings
        if not self.get_api_key_store().load():
            reply = QMessageBox.question(
                self, "Ask AI",
                "Asking questions needs an API key from Anthropic (the makers of Claude).\n\n"
                "Open the Ask AI Settings to enter one now?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes)
            if reply == QMessageBox.StandardButton.Yes:
                self.show_ask_settings()

    def collect_verses_for_ai(self):
        """
        Gather what is showing in the Search Results window for the AI.

        Returns:
            tuple: (verses, focus_refs)
              verses      one dict per verse, in the order shown, with
                          'reference', 'text', 'translation', 'key'
                          (book, chapter, verse) and, after a Compare
                          search, 'summary' and 'detail' (the translation
                          differences as plain text)
              focus_refs  references of the verses whose boxes are
                          checked, e.g. ["KJV Ezk 7:15", "KJV Ezk 7:16"]
        """
        from verse_evaluator import ContextBuilder
        to_text = ContextBuilder.html_to_text

        verses, focus_refs = [], []
        for item, widget in self.verse_lists['search'].verse_items.values():
            reference = widget.get_verse_reference(True)
            verses.append({
                'reference': reference,
                'text': widget.get_clean_text(),
                'translation': widget.translation,
                'key': (widget.book_abbrev, widget.chapter, widget.verse_number),
                'summary': to_text(widget.compare_summary_html),
                'detail': to_text(widget.compare_detail_html),
            })
            if widget.is_selected():
                focus_refs.append(reference)
        return verses, focus_refs

    def chapters_for_context(self, verses, focus_refs):
        """
        Decide which whole chapters to send along as context.

        The chapters are those of the focus (checked) verses, or of all
        the verses when none are checked. Nothing is added when the
        "Include whole chapter" box is off, when the verses come from
        more than a few chapters, or when a chapter is already complete
        on screen.

        Args:
            verses (list): From collect_verses_for_ai().
            focus_refs (list): References of the checked verses.

        Returns:
            list: Dicts with 'title' (e.g. "Ezk 7 (KJV)") and 'verses'
            (list of (number, text)); empty when nothing is to be added.
        """
        from verse_evaluator import ChapterSource, MAX_CONTEXT_CHAPTERS

        if not self.ask_chapter_cb.isChecked() or not verses:
            return []

        wanted = [v for v in verses if v['reference'] in focus_refs] or verses
        chapter_keys = []
        for verse in wanted:
            chapter_key = (verse['key'][0], verse['key'][1])
            if chapter_key not in chapter_keys:
                chapter_keys.append(chapter_key)
        if len(chapter_keys) > MAX_CONTEXT_CHAPTERS:
            return []   # verses from all over: whole chapters would be too much

        # Read the chapter in the KJV when the database has it, otherwise
        # in the translation of the first verse shown
        available = [t.abbreviation for t in self.search_controller.bible_search.translations]
        translation = "KJV" if "KJV" in available else verses[0]['translation']

        source = ChapterSource(self.search_controller.bible_search.database_path)
        chapters = []
        for book, chapter in chapter_keys:
            try:
                chapter_verses = source.chapter(translation, book, chapter)
            except Exception as e:
                self.debug_print(f"⚠️  Could not read {book} {chapter} for context: {e}")
                continue
            # Skip a chapter that is already complete on screen
            on_screen = {v['key'][2] for v in verses
                         if v['key'][:2] == (book, chapter) and v['translation'] == translation}
            if chapter_verses and len(on_screen) < len(chapter_verses):
                chapters.append({'title': f"{book} {chapter} ({translation})",
                                 'verses': chapter_verses})
        return chapters

    def update_ask_status(self):
        """
        Refresh the small line under the question box that says what a
        question would be about: how many verses are on screen, which
        are the focus, and whether whole chapters will be added.
        """
        if self.message_stack.currentIndex() != 1:
            return   # the Ask AI page is not on show
        if self.ask_worker is not None and self.ask_worker.isRunning():
            return   # leave the "waiting" text alone

        verses, focus_refs = self.collect_verses_for_ai()
        if not verses:
            self.ask_status_label.setText("No verses in the Search Results window yet. Run a Search or Compare first.")
            return

        parts = [f"{len(verses)} verses on screen"]
        if focus_refs:
            shown = ", ".join(focus_refs[:6]) + (" ..." if len(focus_refs) > 6 else "")
            parts.append(f"focus: {shown}")
        else:
            parts.append("no focus verses (tick boxes to set a focus)")
        chapters = self.chapters_for_context(verses, focus_refs)
        if chapters:
            parts.append("with " + ", ".join(c['title'] for c in chapters))
        if self.chat_cost_total > 0:
            from verse_evaluator import format_cost
            parts.append(f"questions so far: {format_cost(self.chat_cost_total)}")
        self.ask_status_label.setText(" | ".join(parts))

    def on_ask_summarize(self):
        """Summarize button: ask the standard summary question."""
        from verse_evaluator import DEFAULT_INSTRUCTION
        self.send_question(self.eval_instruction or DEFAULT_INSTRUCTION)

    def on_ask_send(self):
        """Send button / Enter key: send the question in the question box."""
        question = self.ask_input.text().strip()
        if question:
            self.send_question(question)

    def send_question(self, question):
        """
        Send a question about the verses in Window 2 to Claude.

        The first question about a set of verses starts a new
        conversation and carries the verses with it. Later questions
        about the same verses continue that conversation. A new search
        (different verses on screen) starts a new conversation.

        The request runs in a background thread (AskWorker); the answer
        arrives in on_ask_succeeded() or on_ask_failed().

        Args:
            question (str): The question to ask.
        """
        from datetime import datetime
        from verse_evaluator import (ClaudeClient, AskWorker, ContextBuilder,
                                     Conversation, MODELS, DEFAULT_MODEL_LABEL,
                                     estimate_tokens, cost_in_dollars, format_cost)

        if self.ask_worker is not None and self.ask_worker.isRunning():
            self.ask_status_label.setText("Still waiting for the last answer. Please wait.")
            return

        verses, focus_refs = self.collect_verses_for_ai()
        if not verses:
            self.ask_status_label.setText("Nothing to ask about. Run a Search or Compare first.")
            return

        api_key = self.get_api_key_store().load()
        if not api_key:
            self.on_ask_clicked()   # explains and offers the settings
            return

        model_label = self.eval_model_label if self.eval_model_label in MODELS else DEFAULT_MODEL_LABEL
        search_term = getattr(self, 'current_search_query', '') or self.search_input.currentText().strip()

        # Does this question belong to the conversation in progress? It
        # does when the same verses are on screen as when it started.
        signature = (tuple(v['reference'] for v in verses), self.compare_mode,
                     self.ask_chapter_cb.isChecked())
        conversation = self.conversation
        heading = ""
        if conversation is None or conversation.signature != signature:
            chapters = self.chapters_for_context(verses, focus_refs)
            context_text, verses_sent, level = ContextBuilder().build(
                search_term, verses, compare_mode=self.compare_mode, chapters=chapters)
            conversation = Conversation(context_text, signature)

            # A long list costs more, so ask before sending it
            if len(verses) > 100:
                estimate = cost_in_dollars(model_label, estimate_tokens(len(context_text)), 2500)
                reply = QMessageBox.question(
                    self, "Ask AI",
                    f"Send {verses_sent} verses to Claude with this question?\n\n"
                    f"Model: {model_label}\n"
                    f"Estimated cost of the first question: {format_cost(estimate)}",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.Yes)
                if reply != QMessageBox.StandardButton.Yes:
                    return

            # Heading for the new conversation, so a saved or copied chat
            # explains itself: what was searched, when, and what was sent
            facts = [datetime.now().strftime("%d %b %Y, %I:%M %p"), f"{verses_sent} verses"]
            if verses_sent < len(verses):
                facts[-1] += f" (of {len(verses)} shown)"
            if self.compare_mode and level != "verses":
                facts.append("with translation differences")
            if chapters:
                facts.append("chapter context: " + ", ".join(c['title'] for c in chapters))
            facts.append(model_label.split(' (')[0])
            heading = (f"## Questions about \"{search_term}\"\n\n"
                       f"*{' | '.join(facts)}*\n\n")
            if self.chat_markdown:
                heading = "\n---\n\n" + heading

        messages, question_as_sent = conversation.messages_for(question, focus_refs)

        # How the question appears in the conversation on screen
        shown_question = f"**You asked:** {question}\n\n"
        if question_as_sent.startswith("FOCUS VERSES:"):
            shown_question = f"*Focus: {', '.join(focus_refs)}*\n\n" + shown_question

        self.ask_pending = {
            'conversation': conversation,
            'question': question,
            'question_as_sent': question_as_sent,
            'focus_refs': list(focus_refs),
            'model_label': model_label,
            'transcript': heading + shown_question,
        }

        client = ClaudeClient(api_key, MODELS[model_label][0])
        self.ask_worker = AskWorker(client, messages, self)
        self.ask_worker.succeeded.connect(self.on_ask_succeeded)
        self.ask_worker.failed.connect(self.on_ask_failed)

        # Show the question at once with a "waiting" line under it
        self.show_chat(self.chat_markdown + self.ask_pending['transcript']
                       + "*Waiting for the answer...*\n")
        self.ask_input.clear()
        self.set_ask_controls_enabled(False)
        self.ask_status_label.setText(
            f"Question sent to {model_label.split(' (')[0]}. This can take up to a minute...")
        self.show_message_page('ask')
        self.ask_worker.start()

    def set_ask_controls_enabled(self, enabled):
        """Enable or disable the question controls while a question is out."""
        self.ask_send_btn.setEnabled(enabled)
        self.ask_summarize_btn.setEnabled(enabled)
        self.ask_input.setEnabled(enabled)
        if enabled:
            self.ask_input.setFocus()

    def show_chat(self, markdown):
        """Put conversation text on the Ask AI page and scroll to its end."""
        self.chat_view.setMarkdown(markdown)
        scrollbar = self.chat_view.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def on_ask_succeeded(self, answer, usage):
        """
        The answer came back: add the question and answer to the
        conversation and show what the question cost.

        Args:
            answer (str): Claude's answer (Markdown text).
            usage (dict): 'input_tokens' and 'output_tokens' used.
        """
        from verse_evaluator import cost_in_dollars, format_cost

        info = self.ask_pending or {}
        self.ask_pending = None
        conversation = info.get('conversation')
        if conversation is not None:
            conversation.record(info['question_as_sent'], answer, info['focus_refs'])
            self.conversation = conversation

        self.chat_markdown += info.get('transcript', '') + answer.strip() + "\n\n"
        self.show_chat(self.chat_markdown)
        self.set_ask_controls_enabled(True)

        tokens_in = usage.get('input_tokens', 0)
        tokens_out = usage.get('output_tokens', 0)
        cost = cost_in_dollars(info.get('model_label'), tokens_in, tokens_out)
        self.chat_cost_total += cost
        self.ask_status_label.setText(
            f"Last question: {tokens_in:,} tokens sent, {tokens_out:,} received, "
            f"{format_cost(cost)} at list price | questions so far: {format_cost(self.chat_cost_total)}"
            f" | AI answers can be mistaken; check them against the verses")
        # Keep a record in the message log without switching pages
        self.log_message(f"Ask AI: question answered ({tokens_in:,} tokens in, {tokens_out:,} out, {format_cost(cost)})")

    def on_ask_failed(self, reason):
        """
        The question did not get an answer: say why, and put the question
        back in the box so it can be sent again.

        Args:
            reason (str): Plain-language explanation.
        """
        info = self.ask_pending or {}
        self.ask_pending = None
        self.show_chat(self.chat_markdown)          # take the unanswered question off
        self.set_ask_controls_enabled(True)
        self.ask_input.setText(info.get('question', ''))
        self.ask_status_label.setText(f"⚠️ No answer: {reason}")
        self.set_message(f"⚠️ Ask AI: {reason}")

    def on_copy_chat(self):
        """Copy Chat button: copy the questions and answers to the clipboard."""
        text = self.chat_view.toPlainText().strip()
        if not text:
            self.ask_status_label.setText("There is nothing to copy yet")
            return
        self.copy_text_to_clipboard(text)
        self.ask_status_label.setText("Questions and answers copied to the clipboard")

    def on_save_chat(self):
        """
        Save Chat button: save the questions and answers to a file. The
        file type is chosen in the save window: plain text, Markdown or a
        web page.
        """
        import re
        from PyQt6.QtWidgets import QFileDialog

        if not self.chat_markdown.strip():
            self.ask_status_label.setText("There is nothing to save yet")
            return

        # Suggest a file name built from the search words
        term = re.sub(r"[^A-Za-z0-9]+", "_", getattr(self, 'current_search_query', '') or "").strip("_")
        suggested = os.path.join(os.path.expanduser("~"), f"questions_{term or 'results'}.txt")
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Questions and Answers", suggested,
            "Text file (*.txt);;Markdown file (*.md);;Web page (*.html)")
        if not path:
            return   # cancelled

        if path.lower().endswith(".md"):
            content = self.chat_markdown
        elif path.lower().endswith((".html", ".htm")):
            content = self.chat_view.toHtml()
        else:
            content = self.chat_view.toPlainText()
        try:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(content)
            self.ask_status_label.setText(f"Saved to {path}")
        except OSError as e:
            QMessageBox.warning(self, "Save Questions and Answers", f"Could not save the file:\n{e}")

    def on_clear_chat(self):
        """
        Clear Chat button: remove the questions and answers. The next
        question starts a new conversation.
        """
        if self.ask_worker is not None and self.ask_worker.isRunning():
            self.ask_status_label.setText("Wait for the answer before clearing.")
            return
        self.chat_markdown = ""
        self.conversation = None
        self.chat_view.clear()
        self.update_ask_status()

    def perform_compare_search(self):
        """
        Run a Compare search (the Compare button).

        A Compare search looks for the search terms in the King James
        Version AND in the translations being compared. Every verse found
        is then shown once, as the King James verse, with a line under it
        that gives the different wording of the other translations. The
        work of comparing is done in on_search_results_ready().
        """
        self._compare_requested = True
        self.perform_search()

    def get_compare_source(self):
        """
        Return the ComparisonSource that reads verse texts for comparing,
        creating it the first time it is needed.
        """
        from translation_compare import ComparisonSource
        if self.compare_source is None:
            db_path = self.search_controller.bible_search.database_path
            self.compare_source = ComparisonSource(db_path, self.compare_base)
        return self.compare_source

    def choose_compare_translations(self):
        """
        Decide which translations a Compare search compares with the KJV.

        Rule: if translations other than the KJV are ticked in the
        Translations dialog, those are used. If only the KJV is ticked,
        the standard comparison set is used (modern-spelling translations;
        see DEFAULT_COMPARE_TRANSLATIONS in translation_compare.py).

        Returns:
            list: Translation abbreviations, without the KJV. Empty when
            the database has no KJV or nothing to compare it with.
        """
        from translation_compare import DEFAULT_COMPARE_TRANSLATIONS

        available = self.get_compare_source().available_translations()
        if self.compare_base not in available:
            return []

        ticked = [t for t in self.selected_translations
                  if t != self.compare_base and t in available]
        if ticked:
            return ticked
        return [t for t in DEFAULT_COMPARE_TRANSLATIONS if t in available]

    def perform_search(self):
        """Perform a Bible search using SearchController"""
        import time

        # Was this search started by the Compare button? The request is
        # good for one search only, so it is cleared straight away.
        compare_requested = self._compare_requested
        self._compare_requested = False

        self.debug_print(f"\n{'='*60}")
        self.debug_print(f"🔍 SEARCH BUTTON CLICKED")
        self.debug_print(f"{'='*60}")

        # A new search always starts with an empty Search Results window,
        # so old results are never left showing after a mistake.
        self.verse_lists['search'].clear_verses()

        search_term = self.search_input.currentText().strip()
        if not search_term:
            self.set_message("Please enter search terms", error=True)
            self.debug_print("❌ No search term entered")
            return

        # Check for unquoted wildcards and show helpful message
        # Wildcards * and ? must be inside quotes to work
        import re

        # Better approach: extract all quoted sections, then check if wildcards exist outside them
        # Find all quoted sections (content between quotes)
        quoted_sections = re.findall(r'"[^"]*"', search_term)

        # Remove all quoted sections temporarily to get unquoted portion
        unquoted_portion = search_term
        for quoted in quoted_sections:
            unquoted_portion = unquoted_portion.replace(quoted, '', 1)

        # A whole-chapter reference such as "Dan 11:*" uses the star to
        # mean "every verse". That is not a word wildcard, so it is let
        # through without quotation marks.
        is_reference = (self.search_controller.bible_search.detect_search_type(search_term)
                        == "verse_reference")

        # Now check if there are any wildcards in the unquoted portion
        if not is_reference and ('*' in unquoted_portion or '?' in unquoted_portion):
            # Find the specific wildcard term to show in the message
            wildcard_match = re.search(r'(\w*[*?]+\w*)', unquoted_portion)
            if wildcard_match:
                term = wildcard_match.group(1)
                self.set_message(f"💡 Wildcards (* or ?) need quotation marks to work. Try: \"{term}\"", error=True)
                self.debug_print(f"⚠️  Unquoted wildcard detected: {term}")
                return

        # Word window: check the query can be used with it before searching
        word_window = self.get_word_window()
        if word_window and not is_reference:
            if self.word_window_cb.isChecked() and not self.word_window_input.text().strip():
                self.set_message("💡 Enter a word window size (1 to 99) in the box beside Word Window", error=True)
                return
            try:
                self.search_controller.bible_search.window_terms(search_term)
            except ValueError as e:
                self.set_message(f"💡 {e}", error=True)
                return
        elif self.word_window_cb.isChecked() and not is_reference and not self.word_window_input.text().strip():
            self.set_message("💡 Enter a word window size (1 to 99) in the box beside Word Window", error=True)
            return
        # A verse reference search never uses the window
        self.current_word_window = 0 if is_reference else word_window

        # Record search start time and search query
        self.search_start_time = time.time()
        self.current_search_query = search_term

        # Clear cached word counts since we're doing a new search
        self._cached_word_counts = None
        self.debug_print("🗑️  Cleared word counts cache for new search")

        self.debug_print(f"📝 Search term: '{search_term}'")

        # Note: Search history is now added in on_search_results_ready(),
        # and only if the search returns results

        # Get selected book filter
        selected_book_group = self.selected_book_filter
        if selected_book_group == "Custom Selection":
            # Custom set of books picked in the "Select Books" dialog
            book_filter = list(self.custom_book_selection or [])
        elif selected_book_group in BOOK_GROUPS:
            # A named group (All Books, OT, NT, Gospels, ...)
            book_filter = BOOK_GROUPS.get(selected_book_group, [])
        else:
            # Individual book selected
            book_filter = [selected_book_group]

        # Save search parameters for potential re-filtering
        self.last_search_term = search_term
        self.last_search_params = {
            'case_sensitive': self.case_sensitive_cb.isChecked(),
            'unique_verses': self.unique_verse_cb.isChecked(),
            'abbreviate_results': self.abbreviate_results_cb.isChecked(),
            'word_window': self.current_word_window,
            'translations': self.selected_translations,
            'book_filter': book_filter
        }

        # Build search message
        search_msg = f"Searching for: {search_term}"
        if selected_book_group != "All Books":
            search_msg += f" in {selected_book_group}"
        if self.filtered_words is not None:
            search_msg += f" (filtered by {len(self.filtered_words)} word(s))"
        self.set_message(search_msg + "...")

        self.debug_print(f"📚 Book filter: {selected_book_group} ({len(book_filter)} books)")
        if self.filtered_words is not None:
            self.debug_print(f"🔍 Word filter: {len(self.filtered_words)} word(s) selected: {self.filtered_words}")
        else:
            self.debug_print(f"🔍 Word filter: None (no filter active)")

        # Detect if this is a verse reference search
        # For verse references like "John 1:1", automatically disable unique verses
        # so user sees all translations
        search_type = self.search_controller.bible_search.detect_search_type(search_term)
        is_verse_reference = (search_type == "verse_reference")

        # Use unique_verses setting from checkbox, but override to False for verse references
        unique_verses_setting = self.unique_verse_cb.isChecked() and not is_verse_reference

        if is_verse_reference and self.unique_verse_cb.isChecked():
            self.debug_print(f"📖 Verse reference detected - automatically disabling 'Unique Verse' for this search")

        # Normal search: use the ticked translations and check boxes
        search_translations = self.selected_translations
        abbreviate_setting = self.abbreviate_results_cb.isChecked()
        self.compare_mode = False

        if compare_requested:
            # Compare search: look in the KJV and in every translation
            # being compared, so a verse is found even when only another
            # translation uses the searched-for word. Every match must be
            # kept (no "Unique Verse") and the full verse text is needed
            # (no "Abbreviate Results") for the comparison.
            try:
                self.compare_translations = self.choose_compare_translations()
            except Exception as e:
                self.compare_translations = []
                self.debug_print(f"❌ Could not prepare Compare search: {e}")
            if not self.compare_translations:
                self.set_message("Compare search needs the KJV and at least one other translation in the database")
                return
            self.compare_mode = True
            search_translations = [self.compare_base] + self.compare_translations
            unique_verses_setting = False
            abbreviate_setting = False
            self.set_message(f"Compare search for: {search_term} "
                             f"(KJV and {len(self.compare_translations)} other translations)...")

        self.debug_print(f"🚀 Calling search_controller.search()...")

        # Delegate to search controller
        try:
            self.search_controller.search(
                search_term=search_term,
                case_sensitive=self.case_sensitive_cb.isChecked(),
                unique_verses=unique_verses_setting,
                abbreviate_results=abbreviate_setting,
                translations=search_translations,
                book_filter=book_filter,
                word_window=self.current_word_window
            )
            self.debug_print(f"✅ search_controller.search() called successfully")
        except Exception as e:
            self.debug_print(f"❌ ERROR in search_controller.search(): {e}")
            import traceback
            traceback.print_exc()
            self.set_message(f"Search error: {e}", error=True)

        # Keep filtered_words active until user clicks Filter again or clears it
        # (filter persists across multiple searches)
        self.debug_print(f"{'='*60}\n")


    def populate_reading_versions(self):
        """Fill the Reading window's version drop-down with every translation, once."""
        if not hasattr(self, 'reading_version_combo') or self.reading_version_combo.count():
            return
        try:
            translations = self.search_controller.bible_search.translations
        except AttributeError:
            return
        self.reading_version_combo.blockSignals(True)
        for trans in translations:
            self.reading_version_combo.addItem(f"{trans.abbreviation}: {trans.full_name}", trans.abbreviation)
        self.reading_version_combo.setCurrentIndex(-1)
        self.reading_version_combo.blockSignals(False)

    def set_reading_version_box(self, translation_abbrev):
        """Show the version in the Reading window's drop-down (empty clears it)."""
        if not hasattr(self, 'reading_version_combo'):
            return
        self.populate_reading_versions()
        self.reading_version_combo.blockSignals(True)
        index = self.reading_version_combo.findData(translation_abbrev) if translation_abbrev else -1
        self.reading_version_combo.setCurrentIndex(index)
        self.reading_version_combo.blockSignals(False)

    def reading_translation_for(self, clicked_translation):
        """The version to show in the Reading window: the held one when Hold is ticked."""
        if hasattr(self, 'reading_hold_cb') and self.reading_hold_cb.isChecked() and self.reading_hold_translation:
            return self.reading_hold_translation
        return clicked_translation

    def on_reading_hold_toggled(self, checked):
        """Hold the version now shown (or the one chosen in the drop-down)."""
        self.reading_hold_translation = self.reading_version_combo.currentData() if checked else None
        if checked and not self.reading_hold_translation:
            self.set_message("💡 Choose a version in the drop-down beside Create to hold")
        elif checked:
            self.set_message(f"📌 Reading window held in {self.reading_version_combo.currentText()}")

    def on_reading_version_chosen(self, index):
        """Show the passage now in the Reading window in the version just chosen."""
        abbrev = self.reading_version_combo.itemData(index)
        if not abbrev:
            return
        if self.reading_hold_cb.isChecked():
            self.reading_hold_translation = abbrev
        current = getattr(self, '_reading_current', None)
        if not current:
            return                      # nothing shown yet: the choice is used for the next verse
        _old, book, chapter, first_verse, focus = current
        self._reading_focus = focus
        self.search_controller.load_context(
            translation=abbrev,
            book=book,
            chapter=chapter,
            start_verse=first_verse,
            num_verses=50 + max(0, (focus[2] - first_verse) if focus and focus[1] == chapter else 0)
        )

    def load_context_verses(self, center_verse_id):
        """Load context verses around a selected verse - delegates to SearchController"""
        # Get the verse widget from search results to extract its info
        if center_verse_id not in self.verse_lists['search'].verse_items:
            self.debug_print(f"Verse {center_verse_id} not found in search results")
            return

        # Clear previous highlights in Window 2 (search)
        from PyQt6.QtGui import QColor, QBrush
        for verse_id, verse_item in self.verse_lists['search'].verse_items.items():
            list_item, verse_widget = verse_item
            verse_widget.set_highlighted(False)
            # Clear the QListWidgetItem background
            list_item.setBackground(QBrush(QColor(255, 255, 255)))  # White

        # Get the clicked verse information
        # verse_items now returns (QListWidgetItem, VerseItemWidget) tuple
        item, clicked_verse = self.verse_lists['search'].verse_items[center_verse_id]

        # Highlight the clicked verse in Window 2 (blue tint)
        clicked_verse.set_highlighted(True)
        # Set blue background on the QListWidgetItem
        item.setBackground(QBrush(QColor(214, 233, 255)))  # #D6E9FF blue tint
        self.debug_print(f"🔵 Highlighted clicked verse in Window 2: {center_verse_id}")

        translation = self.reading_translation_for(clicked_verse.translation)
        book = clicked_verse.book_abbrev
        chapter = clicked_verse.chapter
        start_verse = clicked_verse.verse_number

        self.debug_print(f"Loading context for {translation} {book} {chapter}:{start_verse}")

        # Show the two verses before the clicked one as well, so it is read in
        # its setting. The clicked verse is still the one highlighted (see
        # on_context_verses_ready). At the start of a chapter it starts at verse 1.
        self._reading_focus = (book, chapter, start_verse)
        # A new verse from the Search Results starts a fresh trail of
        # cross-references, so Go Back only appears after a reference is chosen
        self._reading_from_search = True
        READING_VERSES_BEFORE = 2
        first_shown = max(1, start_verse - READING_VERSES_BEFORE)

        # Delegate to search controller (2 extra verses keep 50 after the start)
        self.search_controller.load_context(
            translation=translation,
            book=book,
            chapter=chapter,
            start_verse=first_shown,
            num_verses=50 + (start_verse - first_shown)
        )

    def extract_highlight_terms(self, search_query):
        """
        Extract terms to highlight from search query.
        Preserves quoted phrases as single terms, removes operators and wildcards.

        Args:
            search_query (str): The original search query

        Returns:
            list: List of terms/phrases to highlight
        """
        import re

        if not search_query:
            return []

        # Normalize apostrophes: Convert standard apostrophe (U+0027) to right single quotation mark (U+2019)
        # The database uses U+2019 for apostrophes
        search_query = search_query.replace("'", "\u2019")

        # "new + spirit" means "new AND spirit" (see
        # BibleSearch.normalize_plus_operator), so treat + the same way here
        search_query = self.search_controller.bible_search.normalize_plus_operator(search_query)

        highlight_terms = []

        # Extract quoted phrases first (keep them as complete phrases)
        quoted_pattern = r'"([^"]+)"|\'([^\']+)\''
        quoted_matches = re.finditer(quoted_pattern, search_query)

        for match in quoted_matches:
            # Get the quoted phrase (from either single or double quotes)
            phrase = match.group(1) or match.group(2)
            if phrase and phrase.strip():
                # Keep quotes around the phrase to indicate exact matching
                # This tells the UI to use word boundaries, not partial matching
                # "sent" will be treated differently from sent (without quotes)
                highlight_terms.append(f'"{phrase.strip()}"')

        # Remove quoted phrases from query to process remaining terms
        query_without_quotes = re.sub(quoted_pattern, '', search_query)

        # Split on AND/OR operators (as whole words)
        terms = re.split(r'\b(?:AND|OR)\b', query_without_quotes, flags=re.IGNORECASE)

        # Process remaining individual words (non-quoted terms)
        for term in terms:
            term = term.strip()
            if not term:
                continue
            # Keep wildcards for proper highlighting
            # *sing? should highlight matching patterns
            # Remove special operators like ~, >, & (but keep wildcards *, %, ?)
            term = re.sub(r'[~>&]', '', term)
            # Split multi-word terms
            words = term.split()
            for word in words:
                word = word.strip()
                if word and len(word) > 1:  # Only highlight words longer than 1 char
                    highlight_terms.append(word)

        return highlight_terms

    def on_search_results_ready(self, verses, metadata):
        """Handle initial search results from SearchController"""
        self.debug_print(f"\n{'='*60}")
        self.debug_print(f"📥 ON_SEARCH_RESULTS_READY CALLED")
        self.debug_print(f"{'='*60}")
        self.debug_print(f"Received {len(verses)} initial search results")
        self.debug_print(f"Total results in controller: {len(self.search_controller.all_search_results)}")

        # Track whether a filter was actually applied in this search
        # This is different from just checking filtered_words, because filtered_words
        # gets cleared after use, but we need to know if it WAS used for the message
        self.filter_was_applied = False

        # Get ALL results from controller and format them
        all_raw_results = self.search_controller.all_search_results

        # Only add to search history if there are results
        # This prevents failed/empty searches from cluttering the history
        search_term = self.current_search_query
        if search_term and len(all_raw_results) > 0:
            # Remove from search_history if it already exists (to avoid duplicates)
            if search_term in self.search_history:
                self.search_history.remove(search_term)

            # Add to the beginning of search_history list
            self.search_history.insert(0, search_term)

            # Limit search history to 50 items maximum
            if len(self.search_history) > 50:
                self.search_history = self.search_history[:50]

            # Update the combo box to match search_history. The box is
            # emptied and refilled with the same text, which is not the
            # user typing, so the Filter choice is left alone meanwhile.
            self._refilling_search_box = True
            try:
                self.search_input.clear()
                self.search_input.addItems(self.search_history)
                self.search_input.setCurrentIndex(0)
            finally:
                self._refilling_search_box = False

            # Save config with updated search history
            try:
                self.debug_print(f"💾 Saving search to history (found {len(all_raw_results)} results)...")
                self.save_config()
                self.debug_print(f"✅ Search history saved")
            except Exception as e:
                self.debug_print(f"⚠️  Error saving config: {e}")
                # Don't let config save errors block the search display
        else:
            if search_term and len(all_raw_results) == 0:
                self.debug_print(f"⚠️  Not saving '{search_term}' to history (no results found)")

        self.debug_print(f"📝 Formatting ALL {len(all_raw_results)} results...")
        all_formatted_verses = []
        for i, result in enumerate(all_raw_results):
            verse_id = f"search_{i}"
            # Format the result (using same logic as search_controller)
            formatted = self.search_controller._format_search_result(result, verse_id)
            if formatted:
                all_formatted_verses.append(formatted)

        self.debug_print(f"✅ Formatted {len(all_formatted_verses)} verses")

        # If filter is active, apply it to ALL results
        if self.filtered_words is not None:
            self.filter_was_applied = True  # Mark that filter is being applied
            self.debug_print(f"🔍 Filter active! Applying to {len(all_formatted_verses)} results...")
            self.debug_print(f"🔍 Word filter: {self.filtered_words}")

            # Apply filter to ALL formatted verses
            original_count = len(all_formatted_verses)
            try:
                verses = self.apply_word_filter(all_formatted_verses)
                self.debug_print(f"After word filtering: {len(verses)} results (from {original_count} total)")
            except Exception as e:
                self.debug_print(f"❌ ERROR in apply_word_filter: {e}")
                import traceback
                traceback.print_exc()
                self.set_message(f"Filter error: {e}")
                return

            # Update message if filter produced no results
            if len(verses) == 0 and original_count > 0:
                self.set_message(f"Filter active: 0 results from {original_count} verses. No verses contain the selected {len(self.filtered_words)} word(s).")
        else:
            # No filter - use all formatted verses
            verses = all_formatted_verses
            self.debug_print(f"🔍 No word filter active - loading ALL {len(verses)} results")

        # Compare search: fold the matches from all translations into one
        # King James verse per Bible verse (in Bible order)
        if self.compare_mode:
            try:
                verses = self.build_compare_verses(verses)
            except Exception as e:
                self.debug_print(f"❌ ERROR building compare results: {e}")
                import traceback
                traceback.print_exc()
                self.compare_mode = False   # fall back to the plain list

        # Clear previous results
        self.verse_lists['search'].clear_verses()

        # Smart loading: For large result sets, load in batches to prevent freezing
        # Initial load: one batch of verses (300 unless changed in Settings)
        # The Load Next button brings in the following batches
        max_initial_load = self.results_batch_size
        verses_to_load = verses[:max_initial_load]
        remaining_verses = verses[max_initial_load:] if len(verses) > max_initial_load else []

        # Extract terms to highlight from the search query
        highlight_terms = self.extract_highlight_terms(self.current_search_query)

        # Add initial batch to search window with highlighting
        for verse in verses_to_load:
            self.verse_lists['search'].add_verse(
                verse.verse_id,
                verse.translation,
                verse.book_abbrev,
                verse.chapter,
                verse.verse,
                verse.text,
                highlight_terms=highlight_terms
            )

        # Compare search: add the comparison line under each verse shown
        if self.compare_mode:
            self.attach_comparisons(verses_to_load)

        # Store remaining verses for lazy loading
        self.remaining_search_results = remaining_verses
        self.all_formatted_verses = verses  # Store all for reference

        # Force Qt to process events to ensure widgets are fully rendered
        from PyQt6.QtWidgets import QApplication
        QApplication.processEvents()

        # Apply saved font settings to newly loaded search results
        self.apply_font_settings()
        self.debug_print(f"✓ Applied font settings to search results (verse_font_size={self.verse_font_size}, size={self.verse_font_sizes[self.verse_font_size]}pt)")

        # QListWidget handles rendering automatically, no refresh needed
        self.debug_print(f"🔄 Loaded {len(verses_to_load)} verses into search window")
        if remaining_verses:
            self.debug_print(f"⏳ {len(remaining_verses)} more results available (scroll to load more)")

        # Note: Message will be set by on_search_status() which is called after this method
        # We don't set it here because it would be immediately overwritten

        # Don't use scroll-based loading - it slows down scrolling
        # Instead, show a "Load More" prompt in the message
        if remaining_verses:
            self.debug_print(f"⏳ {len(remaining_verses)} more results available - use message bar to load more")
        else:
            self.debug_print("✅ All results loaded - scroll bar enabled")

        # Automatically activate Window 2 (Search Results) after search completes
        # This allows user to immediately use Ctrl+A or Copy without clicking
        if len(verses) > 0:
            self.set_active_window('search')
            self.debug_print("🎯 Auto-activated Window 2 (Search Results)")

        # Extract word counts to update filter button with available variations count
        if len(verses) > 0:
            word_counts = self.extract_word_counts()
            self.available_word_variations = len(word_counts)
            self.debug_print(f"📊 Updated available word variations: {self.available_word_variations}")

        # The filter is kept for further searches of the same text, so the
        # Filter window opens with the same ticks. It is cleared when the
        # search text changes (on_search_text_changed_for_filter) or by Clear.
        self.update_filter_button_state()

    def build_compare_verses(self, verses):
        """
        Turn the raw matches of a Compare search into one King James
        verse per Bible verse.

        The search looked in the KJV and in every compared translation,
        so the same verse can come back many times, once per translation
        that matched. Here those are folded together:

          * the verse is shown with its KJV text (with the search words
            highlighted when the KJV itself matched);
          * when only other translations matched, their names are
            remembered so the comparison line can say "Found in BSB, WEB";
          * the words that matched are remembered so they can be
            highlighted in the comparison line;
          * the verses are put into Bible order.

        Args:
            verses (list): FormattedVerse objects from the search.

        Returns:
            list: FormattedVerse objects, one per Bible verse. Details
            needed later are stored in self.compare_info by verse_id.
        """
        import re
        from bible_search_ui.controllers.search_controller import FormattedVerse

        source = self.get_compare_source()
        marker = re.compile(r'\[([^\]]+)\](?:\{([^\}]+)\})?')   # [word] or [base]{ending}

        # Gather the matches for each Bible verse
        groups = {}
        for verse in verses:
            key = (verse.book_abbrev, verse.chapter, verse.verse)
            group = groups.setdefault(key, {'base': None, 'found_in': [], 'words': set()})
            # Words the search marked in this translation's text
            for base_part, ending in marker.findall(verse.text or ""):
                for word in (base_part + ending).lower().replace("\u2019", "'").split():
                    group['words'].add(re.sub(r"[^a-z0-9']", "", word))
            if verse.translation == self.compare_base:
                group['base'] = verse
            elif verse.translation not in group['found_in']:
                group['found_in'].append(verse.translation)

        # Bible order: book, then chapter, then verse
        book_order = self.search_controller.bible_search.book_order
        ordered_keys = sorted(groups, key=lambda k: (book_order.get(k[0], 999), k[1], k[2]))

        self.compare_info = {}
        compare_verses = []
        for key in ordered_keys:
            group = groups[key]
            if group['base'] is not None:
                # The KJV matched: keep its text with the highlight marks
                text = group['base'].text
                found_in = None
            else:
                # Only other translations matched: show the plain KJV verse
                text = source.base_text(*key)
                found_in = group['found_in']
                if text is None:
                    continue    # the KJV does not have this verse at all
            verse_id = f"search_{len(compare_verses)}"
            compare_verses.append(FormattedVerse(
                verse_id=verse_id, translation=self.compare_base,
                book_abbrev=key[0], chapter=key[1], verse=key[2], text=text))
            self.compare_info[verse_id] = (key, found_in, group['words'])

        self.debug_print(f"🔀 Compare search: {len(verses)} matches folded into {len(compare_verses)} KJV verses")
        return compare_verses

    def attach_comparisons(self, verses):
        """
        Work out and show the translation comparison for a batch of
        verses that has just been added to Window 2.

        For each verse the same verse is read in every compared
        translation, lined up against the KJV wording, and the result is
        shown under the verse as a one-line summary that can be opened
        into the full list (see VerseItemWidget.set_comparison).

        Args:
            verses (list): FormattedVerse objects just put on screen.
        """
        from translation_compare import (VerseComparer, WordNormalizer,
                                         ComparisonFormatter)

        try:
            source = self.get_compare_source()
            comparer = VerseComparer(WordNormalizer(fold_routine=self.compare_hide_routine))
            formatter = ComparisonFormatter()
            search_list = self.verse_lists['search']

            # Read all the needed verse texts with one database query
            keys = [self.compare_info[v.verse_id][0] for v in verses
                    if v.verse_id in self.compare_info]
            texts = source.texts_for(keys, self.compare_translations)

            for verse in verses:
                if verse.verse_id not in self.compare_info:
                    continue
                key, found_in, match_words = self.compare_info[verse.verse_id]
                base_text = source.base_text(*key) or verse.text
                comparison = comparer.compare(base_text, texts.get(key, {}), self.compare_base)

                summary = formatter.summary_html(comparison, match_words, found_in)
                # The full list is only offered when there is something to list
                detail = formatter.detail_html(comparison, match_words) if comparison.has_differences else ""
                hidden = formatter.hidden_region_count(comparison, match_words)
                search_list.set_verse_comparison(verse.verse_id, summary, detail, hidden)

        except Exception as e:
            # A problem with the comparison must never lose the search results
            self.debug_print(f"❌ ERROR attaching comparisons: {e}")
            import traceback
            traceback.print_exc()

    def on_scroll_load_more(self, value):
        """Load more results when user scrolls near the bottom"""
        # Only load if there are remaining results
        if not hasattr(self, 'remaining_search_results') or not self.remaining_search_results:
            return

        # Check if scrolled near bottom (within 10% of max)
        scroll_bar = self.verse_lists['search'].list_widget.verticalScrollBar()
        if value < scroll_bar.maximum() * 0.9:
            return  # Not near bottom yet

        # Load next batch (200 at a time when scrolling)
        batch_size = 200
        next_batch = self.remaining_search_results[:batch_size]
        self.remaining_search_results = self.remaining_search_results[batch_size:]

        self.debug_print(f"📥 Loading {len(next_batch)} more results on scroll...")

        # Add to window
        for verse in next_batch:
            self.verse_lists['search'].add_verse(
                verse.verse_id,
                verse.translation,
                verse.book_abbrev,
                verse.chapter,
                verse.verse,
                verse.text
            )

        # Apply font settings
        self.apply_font_settings()

        # Update message
        self.on_search_status("More results loaded")

        # If no more remaining, disconnect scroll handler
        if not self.remaining_search_results:
            self.debug_print("✅ All results now loaded")
            scroll_bar.valueChanged.disconnect(self.on_scroll_load_more)

    def load_more_results_batch(self):
        """Load the next batch of results when the Load Next button is clicked"""
        if not hasattr(self, 'remaining_search_results') or not self.remaining_search_results:
            self.debug_print("⚠️  No more results to load")
            self.load_more_btn.setVisible(False)
            return

        self.debug_print(f"📥 Loading next batch of results...")

        # Load the next batch (or whatever's left); size is set in Settings
        batch_size = self.results_batch_size
        next_batch = self.remaining_search_results[:batch_size]
        self.remaining_search_results = self.remaining_search_results[batch_size:]

        # Get current displayed count
        current_displayed = len(self.verse_lists['search'].verse_items)

        # Extract terms to highlight (same as initial load)
        highlight_terms = self.extract_highlight_terms(self.current_search_query)

        # Add to search window with highlighting
        for verse in next_batch:
            self.verse_lists['search'].add_verse(
                verse.verse_id,
                verse.translation,
                verse.book_abbrev,
                verse.chapter,
                verse.verse,
                verse.text,
                highlight_terms=highlight_terms
            )

        # Compare search: add the comparison line under each new verse
        if self.compare_mode:
            self.attach_comparisons(next_batch)

        # Apply font settings
        self.apply_font_settings()

        # Update displayed count
        new_displayed = len(self.verse_lists['search'].verse_items)
        total_results = len(self.all_formatted_verses) if hasattr(self, 'all_formatted_verses') else new_displayed

        # Update message
        if self.remaining_search_results:
            # More results still available
            remaining = len(self.remaining_search_results)
            self.set_message(f"Displaying {new_displayed} of {total_results} results | {remaining} more available")
            self.load_more_btn.setVisible(True)
            self.debug_print(f"✅ Loaded {len(next_batch)} more results. {remaining} remaining.")
        else:
            # All results now loaded
            self.set_message(f"All {total_results} results loaded")
            self.load_more_btn.setVisible(False)
            self.debug_print(f"✅ All {total_results} results now loaded")

    def load_next_results(self):
        """Load the next batch of search results when Next button is clicked"""
        self.debug_print("🔵 Next button clicked - loading more results")

        # Get current displayed count
        current_count = len(self.verse_lists['search'].verse_items)
        total_count = len(self.search_controller.all_search_results)

        # Calculate how many more to load (100 at a time)
        batch_size = 100
        remaining = total_count - current_count
        to_load = min(batch_size, remaining)

        if to_load <= 0:
            self.debug_print("⚠️  No more results to load")
            self.next_results_btn.setVisible(False)
            return

        # Get next batch
        next_batch = self.search_controller.all_search_results[current_count:current_count + to_load]

        self.debug_print(f"📥 Loading results {current_count + 1} to {current_count + to_load} of {total_count}")

        # Format and add to search window
        for i, result in enumerate(next_batch):
            verse_id = f"search_{current_count + i}"
            formatted = self.search_controller._format_search_result(result, verse_id)
            if formatted:
                self.verse_lists['search'].add_verse(
                    formatted.verse_id,
                    formatted.translation,
                    formatted.book_abbrev,
                    formatted.chapter,
                    formatted.verse,
                    formatted.text
                )

        # Apply saved font settings to newly added verses
        self.apply_font_settings()

        # Update message with new displayed count
        self.on_search_status("Results loaded")

        self.debug_print(f"✅ Loaded {to_load} more results. Now displaying {current_count + to_load} of {total_count}")

    def on_search_more_results_ready(self, verses, metadata):
        """Handle additional search results from lazy loading"""
        self.debug_print(f"Received {len(verses)} more search results")

        # Add verses to search window (don't clear existing ones)
        for verse in verses:
            self.verse_lists['search'].add_verse(
                verse.verse_id,
                verse.translation,
                verse.book_abbrev,
                verse.chapter,
                verse.verse,
                verse.text
            )

        # Apply saved font settings to newly added verses
        self.apply_font_settings()

        # Update message with new displayed count
        self.on_search_status("More results loaded")

    def on_search_failed(self, error_message):
        """Handle search failure"""
        # Failing to load the Reading window is not a search mistake,
        # so only real search errors are shown in red.
        is_search_error = not error_message.startswith("Failed to load context")
        self.set_message(f"Search error: {error_message}", error=is_search_error)
        self.debug_print(f"Search error details: {error_message}")

    def on_search_status(self, message):
        """Handle search status updates - build comprehensive message format"""
        import time

        # Get counts from search_controller
        # IMPORTANT: all_search_results might be deduplicated if Unique Verse checkbox is checked
        # So we need to get the ORIGINAL total_count from metadata
        # A search error is already shown in red by on_search_failed,
        # so the same line is not repeated here in black.
        if message.startswith("Search error:"):
            return

        if not self.search_controller.all_search_results:
            self.set_message(message)
            return

        # Calculate search time
        search_time = 0.0
        if hasattr(self, 'search_start_time'):
            search_time = time.time() - self.search_start_time

        # Get search query
        search_query = getattr(self, 'current_search_query', 'Unknown')

        # Compare search has its own message: the count is of King James
        # verses, not of matches in every translation.
        if getattr(self, 'compare_mode', False):
            total_verses = len(getattr(self, 'all_formatted_verses', []))
            displayed = len(self.verse_lists['search'].verse_items)
            compare_message = (f'Compare: "{search_query}" | KJV verses: {total_verses} | '
                               f'Compared with {len(self.compare_translations)} translations')
            if displayed < total_verses:
                compare_message += f' | Displayed: {displayed}'
            compare_message += f' | Time: {search_time:.2f}s'
            if getattr(self, 'remaining_search_results', None):
                compare_message += f' | {len(self.remaining_search_results)} more available'
                self.load_more_btn.setVisible(True)
            else:
                self.load_more_btn.setVisible(False)
            self.set_message(compare_message)
            return

        # Get total_count from metadata (before unique filtering)
        # This is the TRUE total - even if Unique Verse checkbox reduced the results
        first_result = self.search_controller.all_search_results[0]
        total_before_unique = len(self.search_controller.all_search_results)
        unique_count = total_before_unique

        if isinstance(first_result, dict):
            # Check if unique verses filtering was enabled
            total_from_metadata = first_result.get('total_count', None)
            unique_from_metadata = first_result.get('unique_count', None)
            unique_enabled = first_result.get('unique_verses_enabled', False)

            self.debug_print(f"🔍 Metadata: total_count={total_from_metadata}, unique_count={unique_from_metadata}, unique_enabled={unique_enabled}")

            # If unique verses was enabled, use the metadata counts
            if unique_enabled and total_from_metadata is not None:
                # Total = original count before deduplication
                total_results = total_from_metadata
                # Unique = deduplicated count
                unique_count = unique_from_metadata if unique_from_metadata else total_before_unique
                self.debug_print(f"✅ Using metadata: total={total_results}, unique={unique_count}")
            else:
                # Unique verses NOT enabled - total and unique are the same
                total_results = total_before_unique
                unique_count = total_before_unique
                self.debug_print(f"✅ No unique filtering: total={total_results}, unique={unique_count}")
        else:
            # No metadata, use length of results
            total_results = total_before_unique
            unique_count = total_before_unique

        # Get filtered count from displayed verses
        displayed_count = len(self.verse_lists['search'].verse_items) if 'search' in self.verse_lists else 0

        self.debug_print(f"📊 Status message: total={total_results}, unique={unique_count}, displayed={displayed_count}")

        # Build comprehensive message
        # Format: Search: "query" | Books: Exodus | Total: 5809 | Displayed: 300 | Time: 2.45s (scroll for more)
        filter_was_used = hasattr(self, 'filter_was_applied') and self.filter_was_applied

        # Start with search query
        custom_message = f'Search: "{search_query}"'

        # Add book filter if not "All Books"
        if hasattr(self, 'selected_book_filter') and self.selected_book_filter != "All Books":
            if self.selected_book_filter == "Custom Selection":
                # Show how many books the custom selection includes
                count = len(self.custom_book_selection or [])
                custom_message += f' | Books: Custom ({count} books)'
            else:
                custom_message += f' | Books: {self.selected_book_filter}'

        # Word window: say how wide it was and how many places were found
        if getattr(self, 'current_word_window', 0):
            places = getattr(getattr(self.search_controller.search_service, 'bible_search', None),
                             'last_window_matches', None)
            custom_message += f' | Word window: {self.current_word_window} words'
            if places is not None:
                custom_message += f', {places} place(s)'

        # Add total count
        custom_message += f' | Total: {total_results}'

        # Only show Unique count if it's different from Total (i.e., unique filtering was applied)
        if unique_count != total_results:
            custom_message += f' | Unique: {unique_count}'

        # Show displayed count if not all results are loaded
        if displayed_count < total_results:
            if filter_was_used:
                custom_message += f' | Filtered: {displayed_count}'
            else:
                custom_message += f' | Displayed: {displayed_count}'

        # Add search time
        custom_message += f' | Time: {search_time:.2f}s'

        # Show/hide Load More button based on whether there are remaining results
        if hasattr(self, 'remaining_search_results') and self.remaining_search_results:
            remaining = len(self.remaining_search_results)
            custom_message += f' | {remaining} more available'
            self.load_more_btn.setVisible(True)
        else:
            self.load_more_btn.setVisible(False)

        self.debug_print(f"📝 Custom message: {custom_message}")
        self.set_message(custom_message)

    def on_context_verses_ready(self, verses):
        """Handle context verses for reading window"""
        self.debug_print(f"Received {len(verses)} context verses for reading window")

        # Which verse was clicked: the reading window may start a couple of
        # verses before it (see load_context_verses), so find it in the list
        focus = getattr(self, '_reading_focus', None)
        self._reading_focus = None
        focus_verse = verses[0] if verses else None
        if focus and verses:
            for v in verses:
                if (v.book_abbrev, v.chapter, v.verse) == focus:
                    focus_verse = v
                    break

        # Save current Window 3 state to history BEFORE clearing
        # (This must happen before clearing so we save the OLD verses, not the new ones).
        # Only a cross-reference adds to the Go Back trail; a verse clicked in the
        # Search Results starts a new trail.
        from_search = getattr(self, '_reading_from_search', False)
        self._reading_from_search = False
        if from_search:
            self.cross_ref_history = []
        elif verses:
            new_verse_reference = f"{focus_verse.book_abbrev} {focus_verse.chapter}:{focus_verse.verse}"
            self.save_window3_to_history_before_update(new_verse_reference)

        # Clear reading window
        self.verse_lists['reading'].clear_verses()

        # Update translation label in Reading Window header
        if verses and hasattr(self, 'reading_section') and hasattr(self.reading_section, 'translation_label') and self.reading_section.translation_label:
            # Get translation abbreviation from first verse
            translation_abbrev = verses[0].translation
            # Look up full name from translations list
            translation_name = translation_abbrev  # Default to abbreviation
            for trans in self.search_controller.bible_search.translations:
                if trans.abbreviation == translation_abbrev:
                    translation_name = trans.full_name
                    break
            self.reading_section.translation_label.setText(translation_name)
            self.debug_print(f"✓ Updated Reading Window translation label: {translation_name}")
        if verses:
            self.set_reading_version_box(verses[0].translation)
            first = verses[0]
            self._reading_current = (first.translation, first.book_abbrev, first.chapter, first.verse,
                                     (focus_verse.book_abbrev, focus_verse.chapter, focus_verse.verse))
        elif focus:
            self.set_message("⚠️ That passage is not in the chosen version")

        # Add verses to reading window and immediately apply font to each
        from PyQt6.QtGui import QFont
        verse_size = self.verse_font_sizes[self.verse_font_size]

        for verse in verses:
            self.verse_lists['reading'].add_verse(
                verse.verse_id,
                verse.translation,
                verse.book_abbrev,
                verse.chapter,
                verse.verse,
                verse.text
            )

            # Immediately apply font to this verse
            verse_id = verse.verse_id
            if verse_id in self.verse_lists['reading'].verse_items:
                _, verse_widget = self.verse_lists['reading'].verse_items[verse_id]
                verse_font = QFont("IBM Plex Mono")
                verse_font.setBold(False)
                verse_font.setPointSizeF(verse_size)
                verse_widget.text_label.setFont(verse_font)

        self.debug_print(f"✓ Applied {verse_size}pt font to {len(verses)} context verses individually")

        # Update size hints after font changes to prevent text cutoff
        self.verse_lists['reading'].update_item_sizes()
        self.debug_print(f"✓ Updated size hints for all verses in reading window")

        # Highlight the first verse (the one that was clicked)
        if verses:
            # Clear any previous highlights in Window 3 first
            from PyQt6.QtGui import QColor, QBrush
            for verse_id, verse_item in self.verse_lists['reading'].verse_items.items():
                list_item, verse_widget = verse_item
                verse_widget.set_highlighted(False)
                list_item.setBackground(QBrush(QColor(255, 255, 255)))  # White

            # Highlight the clicked verse; the list starts at the first verse
            # shown (up to two verses before it), which is scrolled to the top
            focus_id = focus_verse.verse_id
            first_verse_id = verses[0].verse_id
            if focus_id in self.verse_lists['reading'].verse_items:
                # verse_items now returns (QListWidgetItem, VerseItemWidget) tuple
                item, verse_widget = self.verse_lists['reading'].verse_items[focus_id]
                verse_widget.set_highlighted(True)
                # Set blue background on the QListWidgetItem
                item.setBackground(QBrush(QColor(214, 233, 255)))  # #D6E9FF blue tint
            if first_verse_id in self.verse_lists['reading'].verse_items:
                # Scroll so the verses before the clicked one show at the top
                self.verse_lists['reading'].scroll_to_verse(first_verse_id)

            # Load cross-references for the clicked verse
            first_verse = focus_verse
            verse_reference = f"{first_verse.book_abbrev} {first_verse.chapter}:{first_verse.verse}"
            self.update_cross_references_dropdown(verse_reference)
            self.debug_print(f"🔗 Loading cross-references for {verse_reference}")

            # NOTE: We used to auto-activate Window 3 here, but that prevented
            # Window 2 from staying active when clicking verses in it.
            # Users can click Window 3 if they want to work there.
            # self.set_active_window('reading')
            # self.debug_print("🎯 Auto-activated Window 3 (Reading Window)")

    def on_tips_clicked(self):
        """Show context-sensitive tips based on active window"""
        from PyQt6.QtWidgets import QMessageBox, QDialog, QVBoxLayout, QPushButton, QLabel
        from PyQt6.QtCore import Qt

        # Determine which window is active
        active_window = None
        for window_id, verse_list in self.verse_lists.items():
            if hasattr(verse_list, 'is_active') and verse_list.is_active:
                active_window = window_id
                self.debug_print(f"✓ Active window detected: {window_id}")
                break

        self.debug_print(f"Active window result: {active_window}")

        # If we can detect active window, show specific help
        if active_window == 'search':
            self.show_search_window_tips()
        elif active_window == 'reading':
            self.show_reading_window_tips()
        elif active_window == 'subject':
            self.show_subject_window_tips()
        else:
            # Show menu to choose which help to view
            self.show_help_menu()

    def show_help_menu(self):
        """Show a menu to select which help screen to view"""
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QPushButton, QLabel
        from PyQt6.QtCore import Qt
        from PyQt6.QtGui import QFont

        dialog = QDialog(self)
        dialog.setWindowTitle("Bible Search Help")
        dialog.setMinimumSize(400, 300)

        layout = QVBoxLayout(dialog)

        # Title
        title = QLabel("Select Help Topic")
        title_font = QFont()
        title_font.setPointSize(14)
        title_font.setBold(True)
        title.setFont(title_font)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        # Instruction
        instruction = QLabel("Choose which window's help you'd like to view:")
        instruction.setAlignment(Qt.AlignmentFlag.AlignCenter)
        instruction.setWordWrap(True)
        layout.addWidget(instruction)

        layout.addSpacing(20)

        # Button for the newer features (Compare, Ask AI, selection bar ...)
        new_btn = QPushButton("New Features: Compare, Ask AI, Selection Bar")
        new_btn.setMinimumHeight(50)
        new_btn.setStyleSheet("""
            QPushButton {
                background-color: #00897B;
                color: white;
                font-size: 12px;
                font-weight: bold;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #00695C;
            }
        """)
        new_btn.clicked.connect(lambda: (dialog.accept(), self.show_new_features_help()))
        layout.addWidget(new_btn)

        # Button for Window 2 (Search)
        search_btn = QPushButton("Window 2: Search Results Help")
        search_btn.setMinimumHeight(50)
        search_btn.setStyleSheet("""
            QPushButton {
                background-color: #2196F3;
                color: white;
                font-size: 12px;
                font-weight: bold;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #1976D2;
            }
        """)
        search_btn.clicked.connect(lambda: (dialog.accept(), self.show_search_window_tips()))
        layout.addWidget(search_btn)

        # Button for Window 3 (Reading)
        reading_btn = QPushButton("Window 3: Reading Window Help")
        reading_btn.setMinimumHeight(50)
        reading_btn.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                font-size: 12px;
                font-weight: bold;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #388E3C;
            }
        """)
        reading_btn.clicked.connect(lambda: (dialog.accept(), self.show_reading_window_tips()))
        layout.addWidget(reading_btn)

        # Button for Window 4 (Subject)
        subject_btn = QPushButton("Window 4: Subject Window Help")
        subject_btn.setMinimumHeight(50)
        subject_btn.setStyleSheet("""
            QPushButton {
                background-color: #FF9800;
                color: white;
                font-size: 12px;
                font-weight: bold;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #F57C00;
            }
        """)
        subject_btn.clicked.connect(lambda: (dialog.accept(), self.show_subject_window_tips()))
        layout.addWidget(subject_btn)

        # Button for Export Feature
        export_btn = QPushButton("Export Feature Help")
        export_btn.setMinimumHeight(50)
        export_btn.setStyleSheet("""
            QPushButton {
                background-color: #9C27B0;
                color: white;
                font-size: 12px;
                font-weight: bold;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #7B1FA2;
            }
        """)
        export_btn.clicked.connect(lambda: (dialog.accept(), self.show_export_help()))
        layout.addWidget(export_btn)

        # Button for Comprehensive Documentation
        docs_btn = QPushButton("📚 Comprehensive Documentation")
        docs_btn.setMinimumHeight(50)
        docs_btn.setStyleSheet("""
            QPushButton {
                background-color: #00897B;
                color: white;
                font-size: 12px;
                font-weight: bold;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #00695C;
            }
        """)
        docs_btn.clicked.connect(lambda: (dialog.accept(), self.show_comprehensive_docs()))
        layout.addWidget(docs_btn)

        # Button for License Information
        license_btn = QPushButton("📜 License Information")
        license_btn.setMinimumHeight(50)
        license_btn.setStyleSheet("""
            QPushButton {
                background-color: #607D8B;
                color: white;
                font-size: 12px;
                font-weight: bold;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #455A64;
            }
        """)
        license_btn.clicked.connect(lambda: (dialog.accept(), self.show_license_info()))
        layout.addWidget(license_btn)

        # Button for Message Log
        log_btn = QPushButton("📋 View Message Log")
        log_btn.setMinimumHeight(50)
        log_btn.setStyleSheet("""
            QPushButton {
                background-color: #3F51B5;
                color: white;
                font-size: 12px;
                font-weight: bold;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #303F9F;
            }
        """)
        log_btn.clicked.connect(lambda: (dialog.accept(), self.show_message_log()))
        layout.addWidget(log_btn)

        # Button for Debug Log
        debug_btn = QPushButton("🔧 View Debug Log")
        debug_btn.setMinimumHeight(50)
        debug_btn.setStyleSheet("""
            QPushButton {
                background-color: #795548;
                color: white;
                font-size: 12px;
                font-weight: bold;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #5D4037;
            }
        """)
        debug_btn.clicked.connect(lambda: (dialog.accept(), self.show_debug_log()))
        layout.addWidget(debug_btn)

        layout.addSpacing(20)

        # Cancel button
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(dialog.reject)
        layout.addWidget(cancel_btn)

        dialog.exec()

    def show_new_features_help(self):
        """
        Show help for the newer features in one tabbed window:
        the selection bar, Compare search, Ask AI, the new ways of
        typing verse references, and the new settings.

        Each tab is a block of simple HTML, the same as the other help
        windows, so the text is easy to edit.
        """
        from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QTabWidget,
                                     QTextEdit, QLabel, QPushButton, QWidget)
        from PyQt6.QtCore import Qt
        from PyQt6.QtGui import QFont

        dialog = QDialog(self)
        dialog.setWindowTitle("Bible Search Help - New Features")
        dialog.setMinimumSize(750, 650)
        layout = QVBoxLayout(dialog)

        title = QLabel("New Features")
        title_font = QFont()
        title_font.setPointSize(14)
        title_font.setBold(True)
        title.setFont(title_font)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        tabs = QTabWidget()

        def add_tab(tab_title, html_text):
            """Add one read-only page of help text to the tabs."""
            page = QWidget()
            page_layout = QVBoxLayout(page)
            text = QTextEdit()
            text.setReadOnly(True)
            text.setHtml(html_text)
            page_layout.addWidget(text)
            tabs.addTab(page, tab_title)

        # ---- Tab 1: overview ----
        add_tab("What's New", """
        <h2>What's New</h2>
        <p>A short list of what has been added. Each item has its own tab with the details.</p>
        <table border="1" cellpadding="6" cellspacing="0">
            <tr><th>Feature</th><th>What it does</th><th>Where</th></tr>
            <tr><td><b>Selection bar</b></td>
                <td>Copy, Export, Acquire, Select All and Clear All for the verses you have checked</td>
                <td>Bottom of Windows 2, 3 and 4, when a box is checked</td></tr>
            <tr><td><b>Compare search</b></td>
                <td>Shows each King James verse once, with the different wording of the other translations under it</td>
                <td><b>Compare</b> button, Window 2</td></tr>
            <tr><td><b>Ask AI</b></td>
                <td>Put questions to an AI about the verses on screen, with follow-up questions</td>
                <td><b>Ask</b> button, Window 2; answers on the <b>Ask AI</b> page of Window 1</td></tr>
            <tr><td><b>Verse lists and runs</b></td>
                <td>Ezk 7:15 - 20 &nbsp; Ezk 7:15, 16 &nbsp; Ezk 7 &nbsp; Dan 11:*</td>
                <td>Search box</td></tr>
            <tr><td><b>Plus sign</b></td>
                <td>new + spirit means new AND spirit</td>
                <td>Search box</td></tr>
            <tr><td><b>Paragraph format</b></td>
                <td>Copies, exports and prints a run of verses as one paragraph: the first verse has its full reference (Gen 3:1), the rest only their number (2, 3 ...)</td>
                <td>Settings, under Copy &amp; Export Options (with the translation code choice)</td></tr>
            <tr><td><b>No blank lines</b></td>
                <td>Copies, exports and prints verses (or paragraphs) one under another, with no blank line between them</td>
                <td>Settings, under Copy &amp; Export Options: Remove blank lines between verses and paragraphs</td></tr>
            <tr><td><b>Word Window</b></td>
                <td>Finds all your search words within a set number of words, even when they run on into the next verse or verses</td>
                <td><b>Word Window</b> box and number, right of the search box</td></tr>
            <tr><td><b>Two pages in Window 1</b></td>
                <td>Messages and Ask AI are kept apart; the text fills the window</td>
                <td><b>Messages</b> and <b>Ask AI</b> buttons, Window 1 title bar</td></tr>
            <tr><td><b>New settings</b></td>
                <td>How many results load at a time, Compare options, Ask AI key and model</td>
                <td>Gear button</td></tr>
        </table>

        <h3>Things that changed</h3>
        <ul>
            <li>The <b>Copy</b> and <b>Export</b> buttons that used to be in Window 1 are now on the selection bar of each window</li>
            <li>The <b>Acquire</b> buttons are now on the selection bar of Windows 2 and 3</li>
            <li>The blinking reminder and the lock while boxes were checked are gone. You can click verses and switch windows with boxes checked</li>
            <li><b>Export Messages</b> in Window 1 exports the message database</li>
            <li>An <b>OR</b> between quoted words, such as "war" OR "wars", now finds verses with either word</li>
        </ul>
        """)

        # ---- Tab 2: selection bar ----
        add_tab("Selection Bar", """
        <h2>The Selection Bar</h2>
        <p>Check the box beside any verse in Window 2, 3 or 4 and a yellow bar appears at the bottom of that window. It shows how many verses are checked and holds everything you can do with them.</p>

        <h3>The buttons</h3>
        <ul>
            <li><b>Copy:</b> copies the checked verses to the clipboard, then unchecks them</li>
            <li><b>Export:</b> opens the Export window, already set to this window and to "Selected verses only". The boxes are unchecked after a successful export or print</li>
            <li><b>Acquire:</b> adds the checked verses to the subject chosen in Window 3's subject box (or the subject showing in Window 4), then unchecks them. Windows 2 and 3 only</li>
            <li><b>Select All:</b> checks every verse in the window (same as Ctrl+A)</li>
            <li><b>Clear All:</b> unchecks every verse in the window (same as Ctrl+D). The bar disappears</li>
        </ul>

        <h3>Good to know</h3>
        <ul>
            <li><b>Each window is separate.</b> A bar's buttons act only on the verses checked in its own window. Verses checked in another window are left alone</li>
            <li><b>Nothing is locked.</b> You can keep clicking verses and switching windows while boxes are checked. The bar stays until you choose a button or uncheck the boxes</li>
            <li>A new search, or loading a different passage, replaces the list and so clears its check boxes</li>
            <li>Copying or acquiring more than 50 verses asks you to confirm first</li>
            <li>Checked verses are also the <b>focus verses</b> for Ask AI (see that tab)</li>
        </ul>
        """)

        # ---- Tab 3: Compare search ----
        add_tab("Compare Search", """
        <h2>Compare Search</h2>
        <p>Type a search as usual and click <b>Compare</b> instead of Search. It answers the question: how do the translations differ in these verses?</p>

        <h3>What you see</h3>
        <ul>
            <li>Each verse appears <b>once</b>, in the King James Version, in Bible order</li>
            <li>Under it is a line with the wording other translations use. The number in brackets is how many translations use that wording:<br>
                &nbsp;&nbsp;<i>without form: formless (5), waste (3)</i></li>
            <li>Click <b>[+ 4 more]</b> or <b>[details]</b> at the end of the line to open the full list, with the translation codes. Click <b>[show less]</b> to close it</li>
            <li>A translation that words the whole verse differently is shown in full in the opened list, under "Worded differently throughout"</li>
        </ul>

        <h3>It searches the other translations too</h3>
        <p>A verse is found even when only another translation uses your word. Search for <b>hovering</b> and Genesis 1:2 is returned, marked "Found in ... (not in the KJV wording)", with the word highlighted in the alternatives.</p>

        <h3>Which translations are compared</h3>
        <ul>
            <li>The ones ticked under <b>Translations</b></li>
            <li>If only the KJV is ticked, a standard set of modern-spelling translations is used</li>
        </ul>

        <h3>Routine differences</h3>
        <p>Differences that are only old and modern English are hidden, so the real ones stand out: thee/you, hath/has, shall/will, cometh/comes, LORD/Jehovah/Yahweh. To see them, untick the Compare option in Settings (gear button).</p>

        <h3>Works with</h3>
        <ul>
            <li>Verse references: <b>Ezk 7:15, 16</b> or <b>Dan 11:*</b> with Compare shows the differences for just those verses</li>
            <li>Check boxes, Copy, Export and Acquire, which use the King James verse</li>
            <li>Ask AI, which is sent the differences along with the verses</li>
        </ul>

        <h3>Speed</h3>
        <p>A Compare search looks in every compared translation, so a common word takes longer than a normal search.</p>
        """)

        # ---- Tab 4: Ask AI ----
        add_tab("Ask AI", """
        <h2>Ask AI</h2>
        <p>Put questions to Claude, an AI model, about the verses showing in Window 2, and carry on with follow-up questions.</p>

        <h3>Setting up (once)</h3>
        <ol>
            <li>Get an API key from the Claude Platform website (platform.claude.com). This is a separate account from a Claude subscription, and each question is charged to it</li>
            <li>Click the gear button, then <b>Ask AI Settings (API key)</b></li>
            <li>Paste the key and click Save</li>
        </ol>
        <p>The key is kept in a file in your home folder, not in the program folder.</p>

        <h3>Asking</h3>
        <ol>
            <li>Run a Search or Compare so the verses are in Window 2</li>
            <li>Tick the verses your questions are about (optional)</li>
            <li>Click <b>Ask</b>. Window 1 switches to its Ask AI page</li>
            <li>Type a question in the box and press Enter</li>
            <li>Ask follow-up questions. The AI is given the earlier questions and answers each time</li>
        </ol>

        <h3>Focus verses and context</h3>
        <ul>
            <li><b>Ticked verses are the focus.</b> The other verses on screen are sent as context</li>
            <li><b>Include whole chapter</b> also sends the rest of the chapter. So you can search just <i>Ezk 7:15, 16</i>, tick both, and have them read in the light of all of chapter 7. It is used when the verses come from 4 chapters or fewer</li>
            <li>The line under the question box shows what will be sent, for example: <i>2 verses on screen | focus: KJV Ezk 7:15, KJV Ezk 7:16 | with Ezk 7 (KJV)</i></li>
            <li>Changing the ticks during a conversation keeps the conversation going and tells the AI the new focus</li>
            <li>After a <b>Compare</b> search the translation differences are sent as well</li>
        </ul>

        <h3>The buttons</h3>
        <ul>
            <li><b>Send:</b> sends the question (same as Enter)</li>
            <li><b>Summarize:</b> asks for a standard overview of the verses. Its wording can be changed in Ask AI Settings</li>
            <li><b>Copy Chat / Save Chat:</b> copy or save the questions and answers. Save offers a text file, Markdown or a web page</li>
            <li><b>Clear Chat:</b> removes the questions and answers and starts afresh</li>
            <li><b>Messages / Ask AI</b> (Window 1 title bar): switch between the program's messages and the Ask AI page</li>
        </ul>

        <h3>Conversations</h3>
        <ul>
            <li>A conversation belongs to the verses that were showing when it started</li>
            <li>A new search starts a new conversation under its own heading. Earlier ones stay on the page until you click Clear Chat</li>
        </ul>

        <h3>Cost</h3>
        <ul>
            <li>The cost of the last question and the running total are shown under the question box</li>
            <li>The standard model is the lowest cost one. A deeper, dearer model can be chosen in Ask AI Settings</li>
            <li>More than 100 verses asks you to confirm before sending</li>
            <li>Only the verses loaded in Window 2 are sent</li>
        </ul>

        <h3>A caution</h3>
        <p>An AI answer is a study aid and can be mistaken. It is given English translations only, so what it says about the Hebrew or Greek comes from its general knowledge. Check its answers against the verses.</p>
        """)

        # ---- Tab 5: references and operators ----
        add_tab("References && Operators", """
        <h2>Verse References</h2>
        <p>Type a reference in the search box instead of words. These work with both Search and Compare.</p>
        <table border="1" cellpadding="6" cellspacing="0">
            <tr><th>You type</th><th>You get</th></tr>
            <tr><td><b>Ezk 7:15</b></td><td>one verse</td></tr>
            <tr><td><b>Ezk 7:15 - 20</b></td><td>verses 15 through 20 (spaces around the dash are optional)</td></tr>
            <tr><td><b>Ezk 7:15, 16</b></td><td>verses 15 and 16</td></tr>
            <tr><td><b>Ezk 7:15-17, 20</b></td><td>15 through 17, and 20</td></tr>
            <tr><td><b>Ezk 7:25 - 8:3</b></td><td>a run that carries on into the next chapter</td></tr>
            <tr><td><b>Ezk 7</b></td><td>the whole chapter</td></tr>
            <tr><td><b>Dan 11:*</b></td><td>the whole chapter (the star means every verse)</td></tr>
        </table>
        <ul>
            <li>Quotation marks around a reference are ignored</li>
            <li>A run cannot cross from one book into the next</li>
            <li>The star in <b>Dan 11:*</b> does not need quotation marks. A star in a word search, such as "lov*", still does</li>
        </ul>

        <h2>The Plus Sign</h2>
        <ul>
            <li><b>new + spirit + Christ</b> means the same as <b>new AND spirit AND Christ</b></li>
            <li>Spaces around the plus are optional: <b>new+spirit</b></li>
            <li>Words typed with nothing between them are also treated as AND</li>
        </ul>

        <h2>OR Between Quoted Words</h2>
        <ul>
            <li><b>"war" OR "wars"</b> finds verses with either word</li>
            <li><b>"war" OR "sing*"</b> mixes an exact word and a wildcard</li>
            <li><b>("war" OR "wars") AND "peace"</b> uses brackets to group</li>
            <li>Quoted words match whole words only: "war" does not match "warfare". Without quotes, <b>war</b> matches any word containing those letters</li>
        </ul>
        """)

        # ---- Tab 6: settings ----
        add_tab("Word Window", """
        <h2>Word Window</h2>
        <p>A normal search only finds words that are in the same verse. <b>Word Window</b> lets the words be spread over two or more verses, as long as they are close together.</p>

        <h3>How to use it</h3>
        <ol>
            <li>Tick <b>Word Window</b> (right of the search box)</li>
            <li>Type the window size in the small box beside it: 1 to 99 words (it starts at 10)</li>
            <li>Type your words, joined by spaces, AND or the plus sign, and click <b>Search</b></li>
        </ol>

        <h3>What is found</h3>
        <p>Every place where all your words fall inside a stretch of that many words. The stretch may start in one verse and end in the next, or run across a chapter break, but it never runs into the next book or mixes two translations.</p>
        <p>Every verse the stretch touches is shown, in order, with your words highlighted. If one place spreads over three verses, all three are shown. Places that overlap share their verses, so no verse is shown twice.</p>
        <p>The message line shows the window size and how many places were found, for example <i>Word window: 15 words, 8 place(s)</i>.</p>

        <h3>Examples</h3>
        <table border="1" cellpadding="6" cellspacing="0">
            <tr><th>Search</th><th>Window</th><th>Finds</th></tr>
            <tr><td>new + spirit</td><td>15</td><td>new and spirit within 15 words, as in Ezk 11:19 and Ezk 36:26</td></tr>
            <tr><td>"living water" + thirst</td><td>40</td><td>the phrase living water and the word thirst within 40 words: John 4:11 to 4:13</td></tr>
            <tr><td>"bless*" AND fertile</td><td>30</td><td>bless, blessed, blessing ... within 30 words of fertile</td></tr>
        </table>

        <h3>Good to know</h3>
        <ul>
            <li>The window counts every word from the first search word to the last, both included. A window of 2 means the words stand side by side</li>
            <li>Words are matched the same way as in a normal search: new without quotation marks also finds renew, while "new" in quotation marks finds only the whole word</li>
            <li>Words in quotation marks stay together as a phrase, and wildcards (* and ?) work inside quotation marks as usual</li>
            <li>OR, NOT, ! , &gt; and &amp; are not used with Word Window. If your search has one, the message line says so</li>
            <li>A ~N in the search is ignored; the window size takes its place</li>
            <li>Verse references (Ezk 7:15 - 20, Dan 11:*) are not affected</li>
            <li>Untick the box to go back to the normal search</li>
        </ul>
        """)

        add_tab("Settings", """
        <h2>New Settings</h2>
        <p>Click the gear button in the Window 1 title bar.</p>

        <h3>Search results loaded at a time</h3>
        <ul>
            <li>How many verses are put into Window 2 at once: 300, 500, 1000 or 2000</li>
            <li>The first batch appears after a search. The <b>Load Next</b> button beside the messages brings in the next batch</li>
            <li>Larger batches take longer to appear, and the window waits while they load</li>
        </ul>

        <h3>Compare search: hide routine differences</h3>
        <ul>
            <li>Ticked (the standard setting): thee/you, hath/has, LORD/Jehovah and similar pairs are treated as the same word</li>
            <li>Unticked: every difference is listed</li>
            <li>Takes effect on the next Compare search</li>
        </ul>

        <h3>Ask AI Settings (API key)</h3>
        <ul>
            <li><b>API key:</b> needed for Ask AI. Kept in your home folder. Clear the box to remove it</li>
            <li><b>Model:</b> the lowest cost model is standard; a deeper model costs about 20 times as much</li>
            <li><b>What the Summarize button asks:</b> the wording of the standard summary request</li>
        </ul>

        <h3>Window 1</h3>
        <ul>
            <li>The message text now fills the whole height of Window 1. Drag the bar under Window 1 to see more</li>
            <li>When an answer arrives and Window 1 is short, it is made taller so the answer can be read. It goes back when you return to Messages</li>
        </ul>
        """)

        layout.addWidget(tabs)

        close_layout = QHBoxLayout()
        close_layout.addStretch()
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(dialog.accept)
        close_layout.addWidget(close_btn)
        layout.addLayout(close_layout)

        dialog.exec()

    def show_search_window_tips(self):
        """Show comprehensive search help with tabbed dialog"""
        from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QTabWidget,
                                     QTextEdit, QLabel, QPushButton, QWidget)
        from PyQt6.QtCore import Qt
        from PyQt6.QtGui import QFont

        dialog = QDialog(self)
        dialog.setWindowTitle("Bible Search Help")
        dialog.setMinimumSize(750, 650)

        layout = QVBoxLayout(dialog)

        # Title
        title = QLabel("Bible Search Help & Reference")
        title_font = QFont()
        title_font.setPointSize(14)
        title_font.setBold(True)
        title.setFont(title_font)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        # Create tabbed interface
        tabs = QTabWidget()

        # Tab 1: Basic Usage
        tab1 = QWidget()
        tab1_layout = QVBoxLayout(tab1)
        text1 = QTextEdit()
        text1.setReadOnly(True)
        text1.setHtml("""
        <h2>Window 2: Search Results</h2>

        <h3>Purpose</h3>
        <p>Displays Bible verses matching your search query from selected translations.</p>

        <h3>How to Search</h3>
        <ol>
            <li>Enter search terms in the search box</li>
            <li>Select options (translations, filters, etc.)</li>
            <li>Click <b>Search</b> button or press Enter</li>
            <li>Results appear in this window</li>
        </ol>

        <h3>Compare Search</h3>
        <p>Click <b>Compare</b> instead of Search to see how the translations differ.</p>
        <ul>
            <li>Each verse is shown once, in the King James Version</li>
            <li>A line under the verse gives the wording other translations use, with the number of translations in brackets, for example <i>without form: formless (5), waste (3)</i></li>
            <li>Click <b>[+ more]</b> or <b>[details]</b> at the end of that line to open the full list with the translation codes. Click <b>[show less]</b> to close it</li>
            <li>The search also looks in the other translations, so a verse is found even when only another translation uses your word. Those verses are marked "Found in ..."</li>
            <li>A translation that words the whole verse differently is shown in full in the opened list</li>
            <li>Which translations are compared: the ones ticked under <b>Translations</b>. If only the KJV is ticked, a standard set of modern-spelling translations is used</li>
            <li>Routine differences (thee/you, hath/has, LORD/Jehovah) are hidden. This can be changed in Settings</li>
            <li>Check boxes, Copy, Export and Acquire work on the King James verse as usual</li>
        </ul>

        <h3>Ask AI (Ask button)</h3>
        <p>Click <b>Ask</b> to put questions to Claude, an AI model, about the verses showing in this window. The questions and answers appear on the <b>Ask AI</b> page of Window 1.</p>
        <ul>
            <li>It needs an API key from Anthropic. Enter it under Settings (gear button), <b>Ask AI Settings</b>. Each question is charged to that account; the cost is shown under the question box</li>
            <li>Type a question and press Enter. Then ask follow-up questions; the AI is given the earlier questions and answers each time</li>
            <li><b>Focus verses:</b> tick the boxes of the verses your questions are about. The other verses on screen are sent as context</li>
            <li><b>Include whole chapter:</b> also sends the rest of the chapter, so you can search just <i>Ezk 7:15, 16</i> and still have them read in the light of chapter 7. Used when the verses come from 4 chapters or fewer</li>
            <li>A whole chapter can be searched by typing the book and chapter, for example <b>Ezk 7</b> or <b>Dan 11:*</b></li>
            <li>After a <b>Compare</b> search the translation differences are sent as well</li>
            <li><b>Summarize</b> asks for a standard overview. Its wording can be changed in the settings window</li>
            <li>A new search starts a new conversation. Earlier ones stay on the page until you click <b>Clear Chat</b></li>
            <li><b>Copy Chat</b> and <b>Save Chat</b> take the questions and answers only, never the program's messages</li>
            <li>An AI answer can be mistaken. Check it against the verses</li>
        </ul>

        <h3>Working with Results</h3>
        <ul>
            <li><b>Click a verse:</b> Loads context in Window 3 (Reading Window)</li>
            <li><b>Check boxes:</b> Select verses for Copy, Export or Acquire, or as the focus verses for Ask AI</li>
            <li><b>Ctrl+A:</b> Select all verses (same as Select All on the selection bar)</li>
            <li><b>Ctrl+D:</b> Deselect all verses</li>
        </ul>

        <h3>Selection Modes</h3>
        <ul>
            <li><b>Selection bar:</b> As soon as you check a box, a bar appears at the bottom of that window showing how many verses are checked</li>
            <li><b>Bar buttons:</b> Copy, Export, Acquire, Select All and Clear All. Copy, Export and Acquire do the job and then uncheck the boxes</li>
            <li><b>No lock:</b> You can keep clicking verses and switching windows while boxes are checked. The bar stays until you choose a button or uncheck the boxes</li>
            <li><b>Each window is separate:</b> A bar's buttons only act on the verses checked in its own window</li>
        </ul>

        <h3>Buttons</h3>
        <ul>
            <li><b>Search:</b> Execute search with current settings</li>
            <li><b>Compare:</b> Search, then show each King James verse once with the other translations' wording under it</li>
            <li><b>Ask:</b> Open the Ask AI page of Window 1 to put questions about the verses showing here</li>
            <li><b>Clear:</b> Remove all search results</li>
            <li><b>Copy, Export, Acquire:</b> On the selection bar at the bottom of this window, which appears when a box is checked</li>
            <li><b>Load Next:</b> Beside the messages in Window 1. Loads the next batch of results (the batch size is in Settings)</li>
            <li><b>Translations:</b> Choose which Bible versions to search</li>
            <li><b>Filter:</b> Shows word variations found in search results. Click to select which variations to include.</li>
        </ul>

        <h3>Filter Button Tips</h3>
        <ul>
            <li><b>Word Variations:</b> The Filter button shows the count of unique word variations found (e.g., "sing", "singing", "singer")</li>
            <li><b>With Unique Verse checked:</b> Filter extracts variations from all results but displays only unique verses</li>
            <li><b>💡 Pro Tip:</b> To see ALL word variations from ALL verses (including duplicates across translations), uncheck the "Unique Verse" checkbox before searching. This gives you the complete list of every word variation without deduplication.</li>
        </ul>

        <h3>Window Activation</h3>
        <ul>
            <li>Active window has a <b>blue border</b></li>
            <li>Click anywhere in the window to activate it</li>
            <li>Copy, Export and Acquire are on each window's own selection bar and act on that window's checked verses</li>
        </ul>
        """)
        tab1_layout.addWidget(text1)
        tabs.addTab(tab1, "Basic Usage")

        # Tab 2: Wildcards & Operators
        tab2 = QWidget()
        tab2_layout = QVBoxLayout(tab2)
        text2 = QTextEdit()
        text2.setReadOnly(True)
        text2.setHtml("""
        <h2>Wildcards & Search Operators</h2>

        <h3>Understanding Search Operators</h3>
        <p style="background-color: #e8f5e9; padding: 10px; border-left: 4px solid #4caf50;">
        <b>Two Types of Search Control:</b><br>
        • <b>Word Structure Operators (* and ?)</b> - Control what the word itself looks like (requires quotes)<br>
        • <b>Word Relationship Operators (>, ~, &)</b> - Control how words relate to each other in order and distance (no quotes needed)
        </p>

        <h3>Word Structure Operators (Wildcards)</h3>
        <p style="color: #d32f2f;"><b>⚠️ IMPORTANT: Wildcards REQUIRE quotation marks to work!</b></p>

        <h4>Asterisk (*) - Multiple Characters</h4>
        <p>Matches any number of characters (including zero). Modifies the structure of a word. <b>Automatically includes possessive forms (with apostrophes).</b></p>
        <ul>
            <li><b>"love*"</b> → love, loved, loves, loving, lovingkindness, love's</li>
            <li><b>"father*"</b> → father, fathers, father's, fathers'</li>
            <li><b>"*tion"</b> → salvation, nation, redemption</li>
            <li><b>"righ*ness"</b> → righteousness, richness</li>
        </ul>
        <p style="color: #d32f2f;"><b>✗ Wrong:</b> love* (treats asterisk as literal character - finds nothing)<br>
        <span style="color: #388e3c;"><b>✓ Correct:</b> "love*" (wildcard works - finds variations including possessives)</span></p>

        <h4>Question Mark (?) - Single Character</h4>
        <p>Matches exactly one character. Modifies the structure of a word.</p>
        <ul>
            <li><b>"l?ve"</b> → love, live (not leave or believe)</li>
            <li><b>"m?n"</b> → man, men, min, mon</li>
            <li><b>"s?ng"</b> → sing, sang, sung, song</li>
        </ul>
        <p style="color: #d32f2f;"><b>✗ Wrong:</b> bles? (treats ? as literal character - finds nothing)<br>
        <span style="color: #388e3c;"><b>✓ Correct:</b> "bles?" (wildcard works - finds bless, blest)</span></p>

        <h4>Understanding Quote Requirements</h4>
        <p><b>Unquoted terms</b> = simple and forgiving (partial matching):</p>
        <ul>
            <li><b>sing</b> → finds words <i>containing</i> "sing" (singing, singers, blessing)</li>
        </ul>
        <p><b>Quoted terms</b> = precision and control (exact matching + wildcards):</p>
        <ul>
            <li><b>"sing"</b> → finds only the exact word "sing"</li>
            <li><b>"sing*"</b> → finds words <i>starting with</i> "sing" (sing, singing, singers)</li>
        </ul>

        <h4>Wildcards with Relationship Operators</h4>
        <p>You can use quoted wildcards with relationship operators:</p>
        <ul>
            <li><b>"bless*" > fertile</b> → blessed/blessing before fertile</li>
            <li><b>"love*" ~4 God</b> → love/loved/loving within 4 words of God</li>
            <li><b>who & "sen*"</b> → who [word] sent/send/sending</li>
        </ul>

        <h3>Word Relationship Operators</h3>
        <p>These operators control how words relate to each other in order, distance, and placement. <b>No quotes needed</b> - they work directly on words.</p>

        <h4>Ampersand (&) - Word Placeholder</h4>
        <p>Matches any single word. Controls word relationships by specifying gaps between terms.</p>
        <ul>
            <li><b>who & sent</b> → "who had sent", "who hath sent", "who will send"</li>
            <li><b>I & you</b> → "I tell you", "I command you", "I say you"</li>
            <li><b>who & & sent</b> → "who will then send" (two words between)</li>
            <li><b>love & & God</b> → "love dwelleth in God", "love is of God"</li>
        </ul>
        <p><i>Tip: Combine with quoted wildcards: <b>who & "sen*"</b> → "who had sent", "who will send"</i></p>

        <h4>Greater Than (>) - Ordered Words</h4>
        <p>Controls word order - ensures words appear in the specified sequence (but not necessarily consecutive).</p>
        <ul>
            <li><b>love > neighbour</b> → "love thy neighbour" (love before neighbour)</li>
            <li><b>faith > works</b> → verses where "faith" comes before "works"</li>
            <li><b>God > love > man</b> → three words in sequence</li>
            <li><b>"bless*" > fertile</b> → blessed/blessing before fertile (with quoted wildcard)</li>
        </ul>
        <p><i>Note: Order matters! "love > God" gives different results than "God > love"</i></p>

        <h4>Tilde (~N) - Proximity Operator</h4>
        <p>Controls word distance - finds words within N words or less of each other.</p>
        <ul>
            <li><b>love ~0 God</b> → "love God" (adjacent words only)</li>
            <li><b>love ~2 God</b> → "love of God", "love the God" (0-2 words between)</li>
            <li><b>love ~4 God</b> → "love the Lord thy God" (0-4 words between)</li>
            <li><b>faith ~5 works</b> → "faith" and "works" within 5 words</li>
            <li><b>"believ*" ~3 Jesus</b> → any "believe" form within 3 words of "Jesus" (with quoted wildcard)</li>
        </ul>
        <p><i>Tip: Smaller numbers give more precise matches. ~0 means adjacent, ~10 allows wide spacing.</i></p>

        <h3>Boolean Operators</h3>

        <h4>AND</h4>
        <p>Both terms must appear in the verse (in any order).</p>
        <ul>
            <li><b>faith AND works</b> → verses containing both words</li>
            <li><b>prayer AND fasting</b> → both terms present</li>
            <li><b>new + spirit + Christ</b> → the plus sign means the same as AND and is quicker to type. Spaces around it are optional (<b>new+spirit</b>)</li>
        </ul>
        <p><i>Note: Use CAPITAL letters for AND/OR operators</i></p>

        <h3>Verse References</h3>
        <p>Type a reference instead of words to go straight to those verses.</p>
        <ul>
            <li><b>Ezk 7:15</b> → one verse</li>
            <li><b>Ezk 7:15 - 20</b> → a run of verses (the spaces around the dash are optional)</li>
            <li><b>Ezk 7:15, 16</b> → a list of verses</li>
            <li><b>Ezk 7:15-17, 20</b> → runs and single verses mixed</li>
            <li><b>Ezk 7:25 - 8:3</b> → a run that carries on into the next chapter</li>
            <li><b>Ezk 7</b> or <b>Dan 11:*</b> → the whole chapter</li>
        </ul>

        <h4>OR</h4>
        <p>Either term (or both) must appear.</p>
        <ul>
            <li><b>peace OR joy</b> → verses with either or both</li>
            <li><b>angel OR messenger</b> → either term</li>
        </ul>

        <h4>Parentheses ( ) - Control Operator Precedence</h4>
        <p>Use parentheses to control the order of operations when mixing AND and OR.</p>
        <p style="background-color: #fff3e0; padding: 10px; border-left: 4px solid #ff9800;">
        <b>Why you need them:</b><br>
        • Without parentheses: <b>"sleep*" OR "slep*" AND father</b><br>
        &nbsp;&nbsp;→ Evaluated as: "sleep*" OR ("slep*" AND father) due to AND having higher precedence<br>
        &nbsp;&nbsp;→ Returns: verses with sleep*, OR verses with BOTH slep* and father<br><br>
        • With parentheses: <b>("sleep*" OR "slep*") AND father</b><br>
        &nbsp;&nbsp;→ Evaluated as: ("sleep*" OR "slep*") AND father<br>
        &nbsp;&nbsp;→ Returns: verses with father AND (sleep* OR slep*)
        </p>
        <p><b>Examples:</b></p>
        <ul>
            <li><b>("faith" OR "belief") AND works</b> → verses with works AND either faith or belief</li>
            <li><b>("Holy Spirit" OR "Spirit of God") AND power</b> → verses with power AND either phrase</li>
            <li><b>("love*" OR "charity") AND neighbor</b> → verses with neighbor AND any love form or charity</li>
        </ul>
        <p><i>Note: Parentheses only work with AND/OR operators, not with special operators like >, ~, or &</i></p>

        <h3>Exact Phrases</h3>
        <p>Use quotation marks for exact word order or to enable wildcards.</p>
        <ul>
            <li><b>"in the beginning"</b> → exact phrase only</li>
            <li><b>"love the Lord"</b> → exact phrase in this order</li>
            <li><b>"I am"</b> → exact two-word phrase</li>
        </ul>

        <h3>Combining Operators</h3>
        <p>Mix different operators for powerful searches:</p>
        <ul>
            <li><b>"faith without" AND works</b> → exact phrase plus word</li>
            <li><b>"love*" AND neighbor</b> → any form of "love" with "neighbor" (quoted wildcard)</li>
            <li><b>"Holy Spirit" OR "Spirit of God"</b> → either phrase</li>
            <li><b>("love*" OR "charity") AND neighbor</b> → verses with neighbor AND either love or charity (parentheses)</li>
            <li><b>"believ*" > Jesus</b> → any "believe" form before "Jesus" (quoted wildcard with operator)</li>
            <li><b>I & "lov*" > God</b> → "I [word] love/loved God" (quoted wildcard)</li>
            <li><b>"believ*" ~3 Jesus</b> → any "believe" form within 3 words of "Jesus" (quoted wildcard)</li>
            <li><b>"pray*" ~5 faith</b> → any "pray" form within 5 words of "faith" (quoted wildcard)</li>
            <li><b>("faith" OR "belief") AND ("works" OR "deeds")</b> → complex AND/OR combinations (parentheses)</li>
        </ul>

        <h3>Important Limitations</h3>
        <p style="background-color: #fff3cd; padding: 10px; border-left: 4px solid #ffc107;">
        <b>⚠️ Cannot Mix > and ~ Operators:</b><br>
        You cannot combine ordered (>) and proximity (~) operators in the same query.<br>
        ✓ <b>"bless*" > fertile > increase</b> (multiple ordered words)<br>
        ✓ <b>fertile ~4 increase</b> (proximity search)<br>
        ✗ <b>"bless*" > fertile ~4 increase</b> (mixing operators - NOT supported)
        </p>

        <h3>Quick Reference</h3>
        <table border="1" cellpadding="5" cellspacing="0" style="border-collapse: collapse;">
            <tr style="background-color: #e0e0e0;">
                <th>Operator</th>
                <th>Type</th>
                <th>Example</th>
                <th>Quotes?</th>
            </tr>
            <tr>
                <td><b>*</b></td>
                <td>Word structure - multiple chars</td>
                <td>"love*" → loved, loving</td>
                <td style="color: #d32f2f;"><b>Required</b></td>
            </tr>
            <tr>
                <td><b>?</b></td>
                <td>Word structure - single char</td>
                <td>"m?n" → man, men</td>
                <td style="color: #d32f2f;"><b>Required</b></td>
            </tr>
            <tr>
                <td><b>&</b></td>
                <td>Word relationship - placeholder</td>
                <td>who & sent → "who had sent"</td>
                <td style="color: #388e3c;">No</td>
            </tr>
            <tr>
                <td><b>></b></td>
                <td>Word relationship - order</td>
                <td>love > God → love before God</td>
                <td style="color: #388e3c;">No</td>
            </tr>
            <tr>
                <td><b>~N</b></td>
                <td>Word relationship - distance</td>
                <td>love ~4 God → within 4 words</td>
                <td style="color: #388e3c;">No</td>
            </tr>
            <tr>
                <td><b>AND</b></td>
                <td>Both terms required</td>
                <td>faith AND works</td>
            </tr>
            <tr>
                <td><b>+</b></td>
                <td>Same as AND</td>
                <td>new + spirit + Christ</td>
            </tr>
            <tr>
                <td><b>OR</b></td>
                <td>Either term (or both)</td>
                <td>peace OR joy</td>
            </tr>
            <tr>
                <td><b>" "</b></td>
                <td>Exact phrase</td>
                <td>"in the beginning"</td>
            </tr>
        </table>
        """)
        tab2_layout.addWidget(text2)
        tabs.addTab(tab2, "Wildcards")

        # Tab 3: Search Examples
        tab3 = QWidget()
        tab3_layout = QVBoxLayout(tab3)
        text3 = QTextEdit()
        text3.setReadOnly(True)
        text3.setHtml("""
        <h2>Search Examples</h2>

        <h3>Basic Searches</h3>
        <ul>
            <li><b>love</b> → all verses containing "love"</li>
            <li><b>salvation</b> → all verses with "salvation"</li>
            <li><b>faith hope</b> → both words near each other</li>
        </ul>

        <h3>Wildcard Examples</h3>
        <ul>
            <li><b>bless*</b> → blessed, blessing, blessings, blessedness</li>
            <li><b>righ*</b> → right, righteous, righteousness, rightly</li>
            <li><b>*ness</b> → righteousness, holiness, goodness, kindness</li>
            <li><b>believ%</b> → believe, believed, believer, believing (stem/root)</li>
            <li><b>pray%</b> → pray, prayed, prayer, prayers, praying (stem/root)</li>
        </ul>

        <h3>Word Placeholder Examples (&)</h3>
        <ul>
            <li><b>who & sent</b> → "who had sent", "who hath sent", "who will send"</li>
            <li><b>I & you</b> → "I tell you", "I command you", "I pray you"</li>
            <li><b>God & love</b> → "God so loved", "God is love"</li>
            <li><b>who & & sent</b> → "who will then send" (two words between)</li>
            <li><b>love & & God</b> → "love dwelleth in God", "love is of God"</li>
        </ul>

        <h3>Ordered Words Examples (>)</h3>
        <ul>
            <li><b>love > neighbour</b> → "love thy neighbour" (love before neighbour)</li>
            <li><b>faith > works</b> → faith mentioned before works in verse</li>
            <li><b>God > love > man</b> → all three words in this sequence</li>
            <li><b>lov% > God</b> → "love the Lord thy God" (with wildcard)</li>
            <li><b>I > love > you</b> → "But I say unto you, Love your enemies"</li>
        </ul>

        <h3>Proximity Examples (~N)</h3>
        <ul>
            <li><b>love ~0 God</b> → "love God" (words must be adjacent)</li>
            <li><b>love ~2 God</b> → "love of God", "love the God" (0-2 words between)</li>
            <li><b>love ~4 God</b> → "love the Lord thy God" (0-4 words between)</li>
            <li><b>faith ~5 works</b> → "faith" and "works" within 5 words</li>
            <li><b>believ% ~3 Jesus</b> → any "believe" form within 3 words of "Jesus"</li>
            <li><b>pray% ~5 faith</b> → any "pray" form within 5 words of "faith"</li>
        </ul>

        <h3>Exact Phrase Examples</h3>
        <ul>
            <li><b>"in the beginning"</b> → Genesis 1:1, John 1:1, etc.</li>
            <li><b>"love the Lord"</b> → exact phrase matches</li>
            <li><b>"I am"</b> → the exact two-word phrase</li>
        </ul>

        <h3>Boolean Examples</h3>
        <ul>
            <li><b>faith AND works</b> → James 2:14-26 area</li>
            <li><b>prayer AND fasting</b> → Matthew 17:21, Mark 9:29</li>
            <li><b>peace OR joy</b> → verses with either concept</li>
            <li><b>"war" OR "wars"</b> → verses with either exact word</li>
            <li><b>new + spirit</b> → the plus sign means AND</li>
        </ul>

        <h3>Verse Reference Examples</h3>
        <ul>
            <li><b>Ezk 7:15 - 20</b> → Ezekiel 7, verses 15 through 20</li>
            <li><b>Ezk 7:15, 16</b> → just those two verses</li>
            <li><b>Dan 11:*</b> or <b>Dan 11</b> → the whole of Daniel 11</li>
            <li><b>Ezk 7:25 - 8:3</b> → from one chapter into the next</li>
        </ul>

        <h3>Compare and Ask Examples</h3>
        <ul>
            <li>Type <b>hovering</b> and click <b>Compare</b> → Genesis 1:2 in the KJV, with "moved upon → was hovering over" shown beneath</li>
            <li>Type <b>Ezk 7:15, 16</b>, click <b>Compare</b>, tick both verses, click <b>Ask</b> and type a question → the AI answers about those two verses in the light of chapter 7</li>
        </ul>

        <h3>Combined Advanced Examples</h3>
        <ul>
            <li><b>"Holy Spirit" OR "Spirit of God"</b> → either phrase</li>
            <li><b>love* AND neighbor</b> → "love your neighbor" passages</li>
            <li><b>believ% > Jesus</b> → believe forms before Jesus</li>
            <li><b>I & lov% > God</b> → complex pattern with placeholder + wildcard + order</li>
            <li><b>who & sen* > Israel</b> → "who [word] sent/send to Israel"</li>
            <li><b>believ% ~3 Jesus</b> → any "believe" form within 3 words of "Jesus"</li>
            <li><b>pray% ~5 faith</b> → any "pray" form within 5 words of "faith"</li>
        </ul>

        <h3>Advanced Thematic Searches</h3>
        <ul>
            <li><b>prayer AND (answer* OR hear*)</b> → answered prayers</li>
            <li><b>David AND (king OR shepherd)</b> → David's roles</li>
            <li><b>Moses AND (law OR commandment*)</b> → Mosaic law</li>
            <li><b>faith > lov%</b> → faith mentioned before any form of love</li>
        </ul>

        <h3>Using Filters</h3>
        <p>Combine searches with filters for precision:</p>
        <ul>
            <li><b>"I am"</b> + Filter: Gospel of John</li>
            <li><b>wisdom</b> + Filter: Proverbs</li>
            <li><b>covenant</b> + Filter: Old Testament</li>
        </ul>
        """)
        tab3_layout.addWidget(text3)
        tabs.addTab(tab3, "Examples")

        # Tab 4: Tips & Tricks
        tab4 = QWidget()
        tab4_layout = QVBoxLayout(tab4)
        text4 = QTextEdit()
        text4.setReadOnly(True)
        text4.setHtml("""
        <h2>Tips & Tricks</h2>

        <h3>Search Strategy</h3>
        <ol>
            <li><b>Start broad, then narrow:</b> Begin with simple search, then add filters</li>
            <li><b>Use wildcards for concepts:</b> "righ*" finds all righteousness-related words</li>
            <li><b>Check context:</b> Click verses to see surrounding text in Reading Window</li>
        </ol>

        <h3>Efficient Searching</h3>
        <ul>
            <li><b>Search history:</b> Recent searches saved in dropdown for quick re-use</li>
            <li><b>Multiple translations:</b> Search KJV, NIV, ESV simultaneously</li>
            <li><b>Filter by testament:</b> Reduce noise by limiting to OT or NT</li>
            <li><b>Unique verses:</b> Enable to see each reference only once</li>
        </ul>

        <h3>Working with Results</h3>
        <ol>
            <li>Search for main topic → Check relevant verses</li>
            <li>Click a verse → Reading Window shows context</li>
            <li>Check additional context verses if needed</li>
            <li>Acquire all to Subject for organized study</li>
        </ol>

        <h3>Common Patterns</h3>
        <ul>
            <li><b>Commandments:</b> "thou shalt" OR "you shall"</li>
            <li><b>Messianic prophecy:</b> messiah OR christ (OT filter)</li>
            <li><b>Prayer examples:</b> pray* AND (Lord OR God OR Father)</li>
        </ul>

        <h3>Troubleshooting</h3>
        <h4>No Results?</h4>
        <ul>
            <li>Check spelling</li>
            <li>Try wildcards: pray* instead of prayer</li>
            <li>Remove filters and restrictions</li>
            <li>Use OR instead of AND</li>
        </ul>

        <h4>Too Many Results?</h4>
        <ul>
            <li>Add more specific terms with AND</li>
            <li>Use exact phrases instead of single words</li>
            <li>Apply book or testament filters</li>
            <li>Remove wildcards for precision</li>
        </ul>

        <h4>Only Part of the Results Showing?</h4>
        <ul>
            <li>Results load a batch at a time. Click <b>Load Next</b> beside the messages in Window 1 for the next batch</li>
            <li>The batch size (300 to 2000) can be changed in Settings</li>
        </ul>

        <h4>Want to See How Translations Differ?</h4>
        <ul>
            <li>Click <b>Compare</b> instead of Search</li>
        </ul>

        <h3>Best Practices</h3>
        <ul>
            <li>Always check context before using verses</li>
            <li>Compare multiple translations</li>
            <li>Organize findings in Subject Verses</li>
            <li>Add comments to document insights</li>
            <li>Export important research</li>
        </ul>
        """)
        tab4_layout.addWidget(text4)
        tabs.addTab(tab4, "Tips & Tricks")

        layout.addWidget(tabs)

        # Close button
        close_button = QPushButton("Close")
        close_button.clicked.connect(dialog.accept)
        close_button.setMaximumWidth(100)

        button_layout = QHBoxLayout()
        button_layout.addStretch()
        button_layout.addWidget(close_button)
        layout.addLayout(button_layout)

        dialog.exec()

    def show_reading_window_tips(self):
        """Show comprehensive Reading Window help with tabbed dialog"""
        from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QTabWidget,
                                     QTextEdit, QLabel, QPushButton, QWidget)
        from PyQt6.QtCore import Qt
        from PyQt6.QtGui import QFont

        dialog = QDialog(self)
        dialog.setWindowTitle("Reading Window Help")
        dialog.setMinimumSize(750, 650)

        layout = QVBoxLayout(dialog)

        # Title
        title = QLabel("Reading Window Help & Reference")
        title_font = QFont()
        title_font.setPointSize(14)
        title_font.setBold(True)
        title.setFont(title_font)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        # Create tabbed interface
        tabs = QTabWidget()

        # Tab 1: Basic Usage
        tab1 = QWidget()
        tab1_layout = QVBoxLayout(tab1)
        text1 = QTextEdit()
        text1.setReadOnly(True)
        text1.setHtml("""
        <h2 style='color: #4CAF50;'>Window 3: Reading Window</h2>

        <h3>Purpose</h3>
        <p>Provides context verses for in-depth reading and cross-reference exploration. This window helps you understand verses in their surrounding context.</p>

        <h3>How It Works</h3>
        <ol>
            <li>Search for a topic in Window 2 (Search Results)</li>
            <li>Click on any verse that interests you</li>
            <li>Window 3 loads ~50 verses of context around that verse</li>
            <li>The clicked verse is highlighted for easy reference</li>
            <li>Explore cross-references to discover related passages</li>
        </ol>

        <h3>Controls</h3>
        <ul>
            <li><b>Translation Dropdown (Left):</b> Choose which Bible version to display (KJV, NIV, ESV, etc.)</li>
            <li><b>References Dropdown (Right):</b> Navigate to cross-referenced verses</li>
        </ul>

        <h3>Working with Verses</h3>
        <ul>
            <li><b>Read context:</b> Scroll to read surrounding verses</li>
            <li><b>Check boxes:</b> Select verses to save or copy</li>
            <li><b>Click verses:</b> Re-activate the window</li>
            <li><b>Ctrl+A:</b> Select all verses (same as Select All on the selection bar)</li>
            <li><b>Ctrl+D:</b> Deselect all verses</li>
        </ul>

        <h3>Selection Modes</h3>
        <ul>
            <li><b>Selection bar:</b> Check a box and a bar appears at the bottom of this window with Copy, Export, Acquire, Select All and Clear All</li>
            <li><b>No lock:</b> You can keep reading and navigating while boxes are checked</li>
        </ul>

        <h3>Window Features</h3>
        <ul>
            <li><b>Highlighted verse:</b> Yellow background shows the verse you clicked</li>
            <li><b>Active border:</b> Green border when this window is active</li>
            <li><b>17 Translations:</b> All available translations can be displayed</li>
            <li><b>Context length:</b> Shows 50 verses centered on your selection</li>
        </ul>
        """)
        tab1_layout.addWidget(text1)
        tabs.addTab(tab1, "Basic Usage")

        # Tab 2: Cross-References
        tab2 = QWidget()
        tab2_layout = QVBoxLayout(tab2)
        text2 = QTextEdit()
        text2.setReadOnly(True)
        text2.setHtml("""
        <h2 style='color: #4CAF50;'>Cross-References Feature</h2>

        <h3>What Are Cross-References?</h3>
        <p>Cross-references are related Bible verses that share themes, prophecies, parallel accounts, or theological connections. They help you discover how Scripture interprets Scripture.</p>

        <h3>How to Use Cross-References</h3>
        <ol>
            <li>Click a verse in Window 2 to load it in Window 3</li>
            <li>Look at the <b>References dropdown</b> on the right side</li>
            <li><b>Green dropdown</b> = Cross-references available</li>
            <li><b>Gray dropdown</b> = No references for this verse</li>
            <li>Click the dropdown to see the list</li>
            <li>Select any reference to jump to that verse</li>
            <li>The new verse loads with its own cross-references</li>
            <li>Keep exploring to follow chains of related verses!</li>
        </ol>

        <h3>Understanding the Dropdown</h3>
        <ul>
            <li><b>"References (6)"</b> → 6 cross-references found</li>
            <li><b>Green background</b> → References available, ready to use</li>
            <li><b>Light blue highlight</b> → Hovering over a reference</li>
            <li><b>Black text always</b> → Easy to read at all times</li>
        </ul>

        <h3>Cross-Reference Display</h3>
        <p>Each reference shows:</p>
        <ul>
            <li><b>Reference:</b> "Genesis 3:19" (book chapter:verse)</li>
            <li><b>Text preview:</b> First 80 characters of the verse</li>
            <li><b>Relevance score:</b> Higher scores = stronger connections</li>
        </ul>

        <h3>Navigation Flow</h3>
        <ol>
            <li>Start at Genesis 3:23 (Adam expelled from Eden)</li>
            <li>See 6 references available</li>
            <li>Select "Genesis 3:19" (consequence of the Fall)</li>
            <li>Window loads Genesis 3:19 with context</li>
            <li>New cross-references load for Genesis 3:19</li>
            <li>Continue exploring connected passages</li>
        </ol>

        <h3>Benefits of Cross-References</h3>
        <ul>
            <li><b>Discover connections:</b> Find related themes across Scripture</li>
            <li><b>Understand context:</b> See how verses relate to each other</li>
            <li><b>Study themes:</b> Follow topics through the Bible</li>
            <li><b>Parallel passages:</b> Compare Gospel accounts or OT/NT parallels</li>
            <li><b>Prophecy fulfillment:</b> See OT prophecies and NT fulfillments</li>
        </ul>
        """)
        tab2_layout.addWidget(text2)
        tabs.addTab(tab2, "Cross-References")

        # Tab 3: Examples
        tab3 = QWidget()
        tab3_layout = QVBoxLayout(tab3)
        text3 = QTextEdit()
        text3.setReadOnly(True)
        text3.setHtml("""
        <h2>Cross-Reference Examples</h2>

        <h3>Example 1: Genesis 3:23</h3>
        <p><b>Original Verse:</b> "Therefore the LORD God sent him forth from the garden of Eden, to till the ground from whence he was taken."</p>

        <p><b>Cross-References Found (6):</b></p>
        <ul>
            <li><b>Genesis 4:2</b> (score: 5) - "Abel was a keeper of sheep..."
                <br><i>Why related: Both mention tilling/working the ground</i></li>
            <li><b>Genesis 4:12</b> (score: 4) - "When thou tillest the ground..."
                <br><i>Why related: Consequences of sin affecting ground work</i></li>
            <li><b>Genesis 3:19</b> (score: 4) - "In the sweat of thy face shalt thou eat bread..."
                <br><i>Why related: Same chapter, consequences of the Fall</i></li>
            <li><b>Genesis 2:5</b> (score: 3) - "Every plant of the field before it was in the earth..."
                <br><i>Why related: Pre-Fall ground conditions</i></li>
            <li><b>Ecclesiastes 5:9</b> (score: 3) - "The profit of the earth is for all..."
                <br><i>Why related: Theological reflection on working the ground</i></li>
            <li><b>Genesis 9:20</b> (score: 2) - "Noah began to be a husbandman..."
                <br><i>Why related: Working/tilling the ground after judgment</i></li>
        </ul>

        <h3>Example 2: John 3:16</h3>
        <p><b>Original Verse:</b> "For God so loved the world, that he gave his only begotten Son..."</p>

        <p><b>Cross-References Include:</b></p>
        <ul>
            <li><b>Romans 5:8</b> - God's love demonstrated in Christ's death</li>
            <li><b>1 John 4:9-10</b> - God's love manifested by sending His Son</li>
            <li><b>Romans 8:32</b> - God who spared not His own Son</li>
        </ul>

        <h3>Example 3: Psalm 23:1</h3>
        <p><b>Original Verse:</b> "The LORD is my shepherd; I shall not want."</p>

        <p><b>Cross-References Include:</b></p>
        <ul>
            <li><b>John 10:11</b> - "I am the good shepherd"</li>
            <li><b>Ezekiel 34:11-12</b> - God as shepherd of Israel</li>
            <li><b>Isaiah 40:11</b> - "He shall feed his flock like a shepherd"</li>
        </ul>

        <h3>Using Cross-References for Study</h3>

        <h4>Thematic Study Example:</h4>
        <ol>
            <li>Search for "faith" in Window 2</li>
            <li>Click on Hebrews 11:1</li>
            <li>Check cross-references for related faith passages</li>
            <li>Follow chain through Romans, James, Galatians</li>
            <li>Build comprehensive understanding of Biblical faith</li>
        </ol>

        <h4>Prophecy Study Example:</h4>
        <ol>
            <li>Search for messianic prophecy (e.g., Isaiah 53)</li>
            <li>Check cross-references</li>
            <li>See NT fulfillments in Gospels and Acts</li>
            <li>Follow connections between prophecy and fulfillment</li>
        </ol>
        """)
        tab3_layout.addWidget(text3)
        tabs.addTab(tab3, "Examples")

        # Tab 4: Tips & Best Practices
        tab4 = QWidget()
        tab4_layout = QVBoxLayout(tab4)
        text4 = QTextEdit()
        text4.setReadOnly(True)
        text4.setHtml("""
        <h2>Tips & Best Practices</h2>

        <h3>Reading Strategy</h3>
        <ol>
            <li><b>Start with search:</b> Find verses in Window 2</li>
            <li><b>Load context:</b> Click verse to see it in Window 3</li>
            <li><b>Read surrounding verses:</b> Understand the full context</li>
            <li><b>Explore cross-references:</b> Discover related passages</li>
            <li><b>Follow connections:</b> Build comprehensive understanding</li>
        </ol>

        <h3>Translation Comparison</h3>
        <ul>
            <li>Read a verse in KJV (traditional language)</li>
            <li>Switch to NIV or ESV (modern language)</li>
            <li>Compare how different translations render the passage</li>
            <li>Gain deeper understanding from multiple perspectives</li>
        </ul>

        <h3>Cross-Reference Workflow</h3>
        <ol>
            <li><b>Primary verse:</b> Start with your main verse of interest</li>
            <li><b>Check references:</b> Look for green References dropdown</li>
            <li><b>Review list:</b> Scan all available cross-references</li>
            <li><b>Select most relevant:</b> Click references with highest scores first</li>
            <li><b>Read context:</b> Don't just read the cross-reference, read its context too</li>
            <li><b>Follow chains:</b> Each reference may have its own references</li>
            <li><b>Take notes:</b> Use comments feature to record insights</li>
        </ol>

        <h3>Efficient Exploration</h3>
        <ul>
            <li><b>Relevance scores:</b> Higher scores (5-10) = stronger connections</li>
            <li><b>Text preview:</b> Read preview to decide if relevant before jumping</li>
            <li><b>Keep main window active:</b> Click back to Window 2 to try different verses</li>
            <li><b>Acquire key verses:</b> Save important discoveries to Subject window</li>
        </ul>

        <h3>Study Patterns</h3>

        <h4>Word Study:</h4>
        <p>Search for "righteousness" → Click key verses → Follow cross-references to build comprehensive understanding of the concept</p>

        <h4>Character Study:</h4>
        <p>Search for "David" → Read context of events → Follow cross-references to see prophecies about David's line</p>

        <h4>Doctrine Study:</h4>
        <p>Search for "salvation" → Follow cross-references through OT prophecy → NT fulfillment → Epistles explanation</p>

        <h3>Keyboard Efficiency</h3>
        <ul>
            <li><b>Ctrl+A:</b> Quick select all for copying entire context</li>
            <li><b>Ctrl+D:</b> Quick deselect if you change your mind</li>
            <li><b>Tab key:</b> Navigate between dropdowns</li>
            <li><b>Arrow keys:</b> Navigate dropdown items</li>
            <li><b>Enter:</b> Select highlighted dropdown item</li>
        </ul>

        <h3>Best Practices</h3>
        <ul>
            <li><b>Always read context:</b> Don't rely on single verses alone</li>
            <li><b>Follow multiple references:</b> Get full picture of a theme</li>
            <li><b>Compare translations:</b> Deepen understanding</li>
            <li><b>Document insights:</b> Use comments or export findings</li>
            <li><b>Build subject collections:</b> Acquire verses for organized study</li>
            <li><b>Cross-check interpretations:</b> Use multiple cross-references</li>
        </ul>

        <h3>Common Questions</h3>
        <p><b>Q: Why is the dropdown gray?</b></p>
        <p>A: No cross-references exist for this particular verse in the database.</p>

        <p><b>Q: Can I go back to previous verses?</b></p>
        <p>A: Yes, click the original verse in Window 2 again, or use your search history.</p>

        <p><b>Q: How are relevance scores determined?</b></p>
        <p>A: Based on shared themes, parallel passages, prophecy-fulfillment, and theological connections.</p>
        """)
        tab4_layout.addWidget(text4)
        tabs.addTab(tab4, "Tips & Best Practices")

        layout.addWidget(tabs)

        # Close button
        close_button = QPushButton("Close")
        close_button.clicked.connect(dialog.accept)
        close_button.setMaximumWidth(100)

        button_layout = QHBoxLayout()
        button_layout.addStretch()
        button_layout.addWidget(close_button)
        layout.addLayout(button_layout)

        dialog.exec()

    def show_subject_window_tips(self):
        """Show comprehensive Subject Window help with tabbed dialog"""
        from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QTabWidget,
                                     QTextEdit, QLabel, QPushButton, QWidget)
        from PyQt6.QtCore import Qt
        from PyQt6.QtGui import QFont

        dialog = QDialog(self)
        dialog.setWindowTitle("Subject Window Help")
        dialog.setMinimumSize(750, 650)

        layout = QVBoxLayout(dialog)

        # Title
        title = QLabel("Subject Window Help & Reference")
        title_font = QFont()
        title_font.setPointSize(14)
        title_font.setBold(True)
        title.setFont(title_font)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        # Create tabbed interface
        tabs = QTabWidget()

        # Tab 1: Basic Usage
        tab1 = QWidget()
        tab1_layout = QVBoxLayout(tab1)
        text1 = QTextEdit()
        text1.setReadOnly(True)
        text1.setHtml("""
        <h2 style='color: #FF9800;'>Window 4: Subject Window</h2>

        <h3>Purpose</h3>
        <p>Store and organize Bible verses for specific topics, themes, or studies. Think of it as your personal verse collection organized by subject matter.</p>

        <h3>Structure</h3>
        <p>The Subject Window uses a two-level organization:</p>
        <ul>
            <li><b>Groups:</b> Top-level categories (e.g., "Theology", "Sermon Prep", "Personal Study")</li>
            <li><b>Subjects:</b> Specific topics within each group (e.g., under "Theology" → "Grace", "Faith", "Salvation")</li>
        </ul>

        <h3>Basic Workflow</h3>
        <ol>
            <li><b>Create a Group:</b> Click + next to Groups dropdown</li>
            <li><b>Create a Subject:</b> Click + next to Subjects dropdown</li>
            <li><b>Search for verses:</b> Use Window 2 to find relevant verses</li>
            <li><b>Check verses:</b> Select verses in Window 2 or 3</li>
            <li><b>Acquire:</b> Click Acquire on the selection bar at the bottom of that window to save to the current subject</li>
            <li><b>View collection:</b> All saved verses appear in Window 4</li>
        </ol>

        <h3>Controls</h3>
        <ul>
            <li><b>Groups dropdown:</b> Select which group to work with</li>
            <li><b>+ (Groups):</b> Create new group</li>
            <li><b>- (Groups):</b> Delete current group and all its subjects</li>
            <li><b>Subjects dropdown:</b> Select which subject to view/edit</li>
            <li><b>+ (Subjects):</b> Create new subject in current group</li>
            <li><b>- (Subjects):</b> Delete current subject and all its verses</li>
            <li><b>Acquire:</b> On the selection bar of Window 2 or 3. Adds that window's checked verses to the current subject</li>
            <li><b>Copy / Export:</b> On Window 4's own selection bar, which appears when a subject verse is checked</li>
            <li><b>Delete Verses:</b> Remove checked verses from subject</li>
            <li><b>Clear button:</b> Remove all verses from current subject</li>
        </ul>

        <h3>Data Persistence</h3>
        <p>All groups, subjects, and verses are stored in the database and persist between sessions. Your collections are saved automatically.</p>
        """)
        tab1_layout.addWidget(text1)
        tabs.addTab(tab1, "Basic Usage")

        # Tab 2: Organization
        tab2 = QWidget()
        tab2_layout = QVBoxLayout(tab2)
        text2 = QTextEdit()
        text2.setReadOnly(True)
        text2.setHtml("""
        <h2>Organization Strategies</h2>

        <h3>Topical Organization</h3>
        <p>Group by theological themes:</p>
        <ul>
            <li><b>Group: "Theology"</b>
                <ul>
                    <li>Subject: "Grace"</li>
                    <li>Subject: "Faith"</li>
                    <li>Subject: "Salvation"</li>
                    <li>Subject: "Sanctification"</li>
                </ul>
            </li>
            <li><b>Group: "Christian Living"</b>
                <ul>
                    <li>Subject: "Prayer"</li>
                    <li>Subject: "Wisdom"</li>
                    <li>Subject: "Love for Others"</li>
                </ul>
            </li>
        </ul>

        <h3>Study-Based Organization</h3>
        <p>Group by Bible study series:</p>
        <ul>
            <li><b>Group: "Romans Study 2024"</b>
                <ul>
                    <li>Subject: "Week 1: Introduction"</li>
                    <li>Subject: "Week 2: Sin and Righteousness"</li>
                    <li>Subject: "Week 3: Justification by Faith"</li>
                </ul>
            </li>
        </ul>

        <h3>Ministry Organization</h3>
        <p>Group by ministry purpose:</p>
        <ul>
            <li><b>Group: "Sermon Prep"</b>
                <ul>
                    <li>Subject: "January 7: New Beginnings"</li>
                    <li>Subject: "January 14: Faith in Trials"</li>
                </ul>
            </li>
            <li><b>Group: "Counseling"</b>
                <ul>
                    <li>Subject: "Anxiety and Fear"</li>
                    <li>Subject: "Forgiveness"</li>
                    <li>Subject: "Marriage"</li>
                </ul>
            </li>
        </ul>

        <h3>Character Studies</h3>
        <ul>
            <li><b>Group: "People of the Bible"</b>
                <ul>
                    <li>Subject: "David - Shepherd Years"</li>
                    <li>Subject: "David - King Years"</li>
                    <li>Subject: "Paul - Conversion"</li>
                    <li>Subject: "Paul - Missionary Journeys"</li>
                </ul>
            </li>
        </ul>

        <h3>Best Practices</h3>
        <ul>
            <li><b>Use descriptive names:</b> "Prayer in NT" better than "Prayer 1"</li>
            <li><b>Keep groups broad:</b> Don't create too many top-level groups</li>
            <li><b>Subjects specific:</b> Break down topics into manageable subjects</li>
            <li><b>Date studies:</b> Include dates for time-sensitive collections</li>
            <li><b>Regular review:</b> Periodically review and reorganize as needed</li>
        </ul>
        """)
        tab2_layout.addWidget(text2)
        tabs.addTab(tab2, "Organization")

        # Tab 3: Acquiring Verses
        tab3 = QWidget()
        tab3_layout = QVBoxLayout(tab3)
        text3 = QTextEdit()
        text3.setReadOnly(True)
        text3.setHtml("""
        <h2>Acquiring Verses</h2>

        <h3>From Search Results (Window 2)</h3>
        <ol>
            <li>Search for your topic (e.g., "faith")</li>
            <li>Review the results</li>
            <li>Check boxes next to relevant verses</li>
            <li>Make sure Window 4 shows the target subject</li>
            <li>Click <b>Acquire</b> on the selection bar at the bottom of Window 2</li>
            <li>Verses are added to the current subject</li>
        </ol>

        <h3>From Reading Window (Window 3)</h3>
        <ol>
            <li>Click a verse in Window 2 to load context</li>
            <li>Read the surrounding verses in Window 3</li>
            <li>Check boxes for additional relevant context verses</li>
            <li>Click <b>Acquire</b> on the selection bar at the bottom of Window 3</li>
            <li>Both searched verse and context verses are saved</li>
        </ol>

        <h3>Mixed Selection</h3>
        <p>You can select verses from BOTH Windows 2 and 3:</p>
        <ol>
            <li>Check some verses in Window 2</li>
            <li>Click a verse to load Window 3</li>
            <li>Check additional verses in Window 3</li>
            <li>Click <b>Acquire</b> on each window's selection bar</li>
            <li>Each Acquire saves the verses checked in its own window</li>
        </ol>

        <h3>Selection Bar</h3>
        <p>When verses are checked in a window:</p>
        <ul>
            <li><b>A bar appears</b> at the bottom of that window with the number of verses checked</li>
            <li><b>Acquire:</b> Adds the checked verses to the subject chosen in Window 3 or Window 4</li>
            <li><b>Copy / Export:</b> Copy to the clipboard, or export to a file or printer</li>
            <li><b>Select All / Clear All:</b> Check or uncheck every verse in that window</li>
            <li><b>Nothing is locked:</b> the bar simply stays until you choose a button</li>
        </ul>

        <h3>Duplicate Handling</h3>
        <p>If you try to acquire a verse that's already in the subject:</p>
        <ul>
            <li>System detects the duplicate</li>
            <li>Skips adding it again</li>
            <li>Shows count of new vs duplicate verses</li>
            <li>Example: "Acquired 5 verses (2 duplicates skipped)"</li>
        </ul>

        <h3>After Acquiring</h3>
        <ul>
            <li>Checkboxes are automatically cleared</li>
            <li>The selection bar disappears</li>
            <li>New verses appear in Window 4</li>
            <li>Can immediately search for more verses</li>
        </ul>
        """)
        tab3_layout.addWidget(text3)
        tabs.addTab(tab3, "Acquiring Verses")

        # Tab 4: Managing Content
        tab4 = QWidget()
        tab4_layout = QVBoxLayout(tab4)
        text4 = QTextEdit()
        text4.setReadOnly(True)
        text4.setHtml("""
        <h2>Managing Groups, Subjects, and Verses</h2>

        <h3>Creating Groups</h3>
        <ol>
            <li>Click <b>+</b> button next to Groups dropdown</li>
            <li>Enter group name in dialog</li>
            <li>Click OK</li>
            <li>New group is created and selected</li>
        </ol>

        <h3>Creating Subjects</h3>
        <ol>
            <li>Select the parent group</li>
            <li>Click <b>+</b> button next to Subjects dropdown</li>
            <li>Enter subject name in dialog</li>
            <li>Click OK</li>
            <li>New subject is created and selected</li>
        </ol>

        <h3>Deleting Groups</h3>
        <p><b>⚠️ Warning:</b> Deleting a group deletes ALL subjects and verses within it!</p>
        <ol>
            <li>Select the group to delete</li>
            <li>Click <b>-</b> button next to Groups dropdown</li>
            <li>Confirm the deletion</li>
            <li>Group and all contents are permanently removed</li>
        </ol>

        <h3>Deleting Subjects</h3>
        <p><b>⚠️ Warning:</b> Deleting a subject deletes ALL verses within it!</p>
        <ol>
            <li>Select the subject to delete</li>
            <li>Click <b>-</b> button next to Subjects dropdown</li>
            <li>Confirm the deletion</li>
            <li>Subject and all verses are permanently removed</li>
        </ol>

        <h3>Deleting Individual Verses</h3>
        <ol>
            <li>Check boxes next to verses you want to remove</li>
            <li>Click <b>Delete Verses</b> button</li>
            <li>Confirm if prompted</li>
            <li>Selected verses are removed from the subject</li>
        </ol>

        <h3>Clearing All Verses</h3>
        <p>To remove all verses but keep the subject:</p>
        <ol>
            <li>Click <b>Clear</b> button</li>
            <li>Confirm the action</li>
            <li>All verses are removed</li>
            <li>Subject remains for future use</li>
        </ol>

        <h3>Reloading Subjects</h3>
        <p>If the verse list seems out of date:</p>
        <ol>
            <li>Switch to a different subject</li>
            <li>Switch back to the original subject</li>
            <li>Verses are reloaded from database</li>
        </ol>

        <h3>Best Practices</h3>
        <ul>
            <li><b>Think before deleting:</b> Group/subject deletion is permanent</li>
            <li><b>Export before major changes:</b> Save important collections externally</li>
            <li><b>Regular backups:</b> The database file contains all your data</li>
            <li><b>Test with small subjects:</b> Learn the system before building large collections</li>
        </ul>
        """)
        tab4_layout.addWidget(text4)
        tabs.addTab(tab4, "Managing Content")

        # Tab 5: Tips & Workflows
        tab5 = QWidget()
        tab5_layout = QVBoxLayout(tab5)
        text5 = QTextEdit()
        text5.setReadOnly(True)
        text5.setHtml("""
        <h2>Tips & Workflows</h2>

        <h3>Workflow 1: Building a Topical Study</h3>
        <ol>
            <li>Create Group: "Doctrine Study"</li>
            <li>Create Subject: "Justification by Faith"</li>
            <li>Search: "faith" (Window 2)</li>
            <li>Acquire relevant verses</li>
            <li>Search: "justified" </li>
            <li>Acquire more verses</li>
            <li>Use cross-references to find additional passages</li>
            <li>Build comprehensive collection</li>
        </ol>

        <h3>Workflow 2: Sermon Preparation</h3>
        <ol>
            <li>Create Group: "Sermons 2024"</li>
            <li>Create Subject: "Jan 7: New Year, New Faith"</li>
            <li>Search for key passages</li>
            <li>Load context in Window 3</li>
            <li>Acquire main points</li>
            <li>Add illustrations from cross-references</li>
            <li>Export final verse list for notes</li>
        </ol>

        <h3>Workflow 3: Character Study</h3>
        <ol>
            <li>Create Group: "Bible Characters"</li>
            <li>Create Subject: "David - Early Life"</li>
            <li>Search: "David" with OT filter</li>
            <li>Review chronologically (1 Samuel)</li>
            <li>Acquire key events</li>
            <li>Use cross-references for prophecies about David</li>
            <li>Create additional subjects for different periods</li>
        </ol>

        <h3>Efficiency Tips</h3>
        <ul>
            <li><b>Use cross-references:</b> Discover related verses you might miss in search</li>
            <li><b>Context is key:</b> Acquire context verses with your main verse</li>
            <li><b>Check duplicates:</b> System prevents duplicates automatically</li>
            <li><b>Multiple subjects:</b> Same verse can be in multiple subjects (different themes)</li>
            <li><b>Export regularly:</b> Save your collections for external use</li>
        </ul>

        <h3>Integration with Other Windows</h3>
        <ul>
            <li><b>Window 2:</b> Search results → acquire to subjects</li>
            <li><b>Window 3:</b> Context verses → acquire additional context</li>
            <li><b>Window 5:</b> Add comments to verses in your subjects</li>
            <li><b>Copy button:</b> On Window 4's selection bar. Copies checked subject verses to the clipboard</li>
            <li><b>Export button:</b> On Window 4's selection bar. Saves checked subject verses to a file</li>
        </ul>

        <h3>Advanced Organization</h3>
        <p><b>Multi-translation collections:</b></p>
        <ul>
            <li>Search same topic in multiple translations</li>
            <li>Acquire verses from different translations</li>
            <li>Build subject with translation variety</li>
            <li>Compare renderings within your collection</li>
        </ul>

        <p><b>Cross-subject connections:</b></p>
        <ul>
            <li>Subject: "Prayer - Examples" (actual prayers)</li>
            <li>Subject: "Prayer - Teaching" (instruction about prayer)</li>
            <li>Subject: "Prayer - Promises" (answered prayer promises)</li>
            <li>Build related but distinct collections</li>
        </ul>

        <h3>Common Questions</h3>
        <p><b>Q: Can I move verses between subjects?</b></p>
        <p>A: Delete from one subject, then acquire to another. Or just acquire to multiple subjects (verses can exist in multiple places).</p>

        <p><b>Q: What happens if I delete a group by accident?</b></p>
        <p>A: It's permanent. Consider backing up your database file regularly.</p>

        <p><b>Q: Can I rename groups or subjects?</b></p>
        <p>A: Currently no. Delete and recreate with new name, then re-acquire verses.</p>

        <p><b>Q: How many verses can a subject hold?</b></p>
        <p>A: No practical limit. Organize by subtopics if collections get very large.</p>
        """)
        tab5_layout.addWidget(text5)
        tabs.addTab(tab5, "Tips & Workflows")

        layout.addWidget(tabs)

        # Close button
        close_button = QPushButton("Close")
        close_button.clicked.connect(dialog.accept)
        close_button.setMaximumWidth(100)

        button_layout = QHBoxLayout()
        button_layout.addStretch()
        button_layout.addWidget(close_button)
        layout.addLayout(button_layout)

        dialog.exec()

    def show_export_help(self):
        """Show export feature help dialog"""
        from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QTextEdit, QPushButton, QLabel)
        from PyQt6.QtCore import Qt
        from PyQt6.QtGui import QFont

        dialog = QDialog(self)
        dialog.setWindowTitle("Export Feature Help")
        dialog.setMinimumSize(700, 600)

        layout = QVBoxLayout(dialog)

        # Title
        title = QLabel("Export Feature - Comprehensive Verse Export")
        title_font = QFont()
        title_font.setPointSize(14)
        title_font.setBold(True)
        title.setFont(title_font)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        # Help content
        help_text = QTextEdit()
        help_text.setReadOnly(True)
        help_content = """
<h2>Export Feature Overview</h2>
<p>The Export feature allows you to export Bible verses from multiple sources in various formats.</p>

<h3>How to Access</h3>
<p>Check one or more verses in Window 2, 3 or 4, then click <b>Export</b> on the selection bar that appears at the bottom of that window. To export every verse, click <b>Select All</b> first, or choose "All verses" in the dialog. To export the messages database, click <b>Export Messages</b> in Window 1 (Message Window).</p>

<h3>Export Sources</h3>
<ul>
<li><b>Search Results (Window 2)</b> - Export verses from your current search results</li>
<li><b>Reading Window (Window 3)</b> - Export context/reading window verses</li>
<li><b>Subject Verses (Window 4)</b> - Export verses saved to a subject (requires Windows 4 & 5 to be open)</li>
<li><b>Messages Database</b> - Export messages from the message window</li>
</ul>

<h3>Selection Options</h3>
<ul>
<li><b>Selected verses only (checked)</b> - Export only verses with checkboxes checked</li>
<li><b>All verses in window/subject</b> - Export every verse in the selected source</li>
<li><b>Include comments</b> - (Subject export only) Export comments alongside verses</li>
</ul>

<h3>Export Formats</h3>
<ul>
<li><b>CSV (Comma delimited)</b> - Best for Excel, Google Sheets, data analysis<br>
    Format: Reference, Text, Comment columns</li>
<li><b>RTF (Rich Text Format)</b> - Best for Word, printing, sharing<br>
    Formatted with bold references, plain text verses, italic comments</li>
</ul>

<h3>Save Location</h3>
<ul>
<li><b>Default</b> - Files save to <code>downloads/</code> subfolder in app directory</li>
<li><b>Custom</b> - Click <b>Browse...</b> to choose any folder</li>
<li><b>Reset to Default</b> - Click to return to default downloads folder</li>
</ul>

<h3>File Naming</h3>
<p>Files are automatically named: <code>[Source]_[Timestamp].[ext]</code></p>
<p>Examples:</p>
<ul>
<li>Search_Results_20251228_103045.csv</li>
<li>Subject_Love_Verses_20251228_104500.rtf</li>
<li>Reading_Window_20251228_105200.csv</li>
</ul>

<h3>Export Actions</h3>
<ul>
<li><b>Export to File</b> - Save verses to CSV or RTF file</li>
<li><b>Send to Printer</b> - Print verses directly (formatted as readable document)</li>
<li><b>Cancel</b> - Close dialog without exporting</li>
</ul>

<h3>Example Workflows</h3>

<h4>1. Export Search Results to Excel</h4>
<ol>
<li>Search for "faith" in Window 2</li>
<li>Check a verse (or click <b>Select All</b>), then click <b>Export</b> on the selection bar at the bottom of Window 2</li>
<li>Select <b>Search Results (Window 2)</b></li>
<li>Choose <b>All verses</b> or check specific verses and select <b>Selected only</b></li>
<li>Select <b>CSV (Comma delimited)</b></li>
<li>Click <b>Export to File</b></li>
<li>Open the CSV file in Excel for analysis</li>
</ol>

<h4>2. Export Subject with Comments to Word</h4>
<ol>
<li>Open Windows 4 & 5 (click 📑 button)</li>
<li>Select subject in Window 4 dropdown</li>
<li>Check a verse in Window 4, then click <b>Export</b> on its selection bar</li>
<li>Select <b>Subject Verses (Window 4)</b></li>
<li>Choose <b>All verses in subject</b></li>
<li>Check <b>Include comments</b></li>
<li>Select <b>RTF (Rich Text Format)</b></li>
<li>Click <b>Export to File</b></li>
<li>Open RTF file in Word to view formatted document</li>
</ol>

<h4>3. Print Chapter for Study</h4>
<ol>
<li>Click a verse in Window 2 to load chapter in Window 3</li>
<li>Review verses and check key verses to emphasize</li>
<li>Click <b>Export</b> on the selection bar at the bottom of Window 3</li>
<li>Select <b>Reading Window (Window 3)</b></li>
<li>Choose <b>Selected verses only</b></li>
<li>Select <b>RTF (Rich Text Format)</b></li>
<li>Click <b>Send to Printer</b></li>
<li>Configure print settings and print</li>
</ol>

<h3>Tips</h3>
<ul>
<li>Use CSV for data analysis and importing into other programs</li>
<li>Use RTF for reading, printing, and sharing formatted documents</li>
<li>Always include comments when exporting subjects for complete backup</li>
<li>Export regularly to backup your subject collections</li>
<li>Use the printer option for quick printouts of selected verses</li>
</ul>

<h3>Error Messages</h3>
<ul>
<li><b>"No Verses to Export"</b> - Check at least one verse or select "All verses" option</li>
<li><b>"No Subject Selected"</b> - Select a subject in Window 4 first</li>
<li><b>"Subject Features Not Available"</b> - Click 📑 button to open Windows 4 & 5</li>
</ul>

<p><i>For more detailed information, see EXPORT_FEATURE.md in the app directory.</i></p>
"""
        help_text.setHtml(help_content)
        layout.addWidget(help_text)

        # Close button
        close_button = QPushButton("Close")
        close_button.clicked.connect(dialog.accept)
        close_button.setMaximumWidth(100)
        layout.addWidget(close_button, alignment=Qt.AlignmentFlag.AlignCenter)

        dialog.exec()

    def show_comprehensive_docs(self):
        """Open comprehensive documentation in external viewer or show in dialog"""
        import os
        import subprocess
        from PyQt6.QtWidgets import QMessageBox

        # Path to README.md in app directory
        readme_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "README.md")

        if not os.path.exists(readme_path):
            QMessageBox.warning(
                self,
                "Documentation Not Found",
                "Could not find README.md in the application directory."
            )
            return

        # Try to open with system default markdown viewer
        try:
            if sys.platform == 'win32':
                os.startfile(readme_path)
            elif sys.platform == 'darwin':  # macOS
                subprocess.run(['open', readme_path])
            else:  # Linux and other Unix-like
                # Try common markdown viewers, fall back to text editor
                viewers = ['typora', 'ghostwriter', 'remarkable', 'retext', 'gedit', 'kate', 'xdg-open']
                opened = False
                for viewer in viewers:
                    try:
                        subprocess.run([viewer, readme_path], check=True)
                        opened = True
                        break
                    except (subprocess.CalledProcessError, FileNotFoundError):
                        continue

                if not opened:
                    # Fallback: show message with path
                    QMessageBox.information(
                        self,
                        "Open Documentation",
                        f"Please open the documentation file:\n\n{readme_path}\n\n"
                        "You can view it with any text editor or Markdown viewer."
                    )
        except Exception as e:
            # If all else fails, show the path
            QMessageBox.information(
                self,
                "Open Documentation",
                f"Please open the documentation file:\n\n{readme_path}\n\n"
                f"Error opening automatically: {e}"
            )

    def show_license_info(self):
        """Show license information dialog (MIT License + NET Bible Copyright)"""
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QTextEdit, QLabel, QPushButton
        from PyQt6.QtCore import Qt
        from PyQt6.QtGui import QFont

        dialog = QDialog(self)
        dialog.setWindowTitle("Bible Search Lite - License Information")
        dialog.setMinimumSize(700, 650)

        layout = QVBoxLayout(dialog)

        # Title
        title = QLabel("📜 License Information")
        title_font = QFont()
        title_font.setPointSize(14)
        title_font.setBold(True)
        title.setFont(title_font)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        # License text
        license_text = QTextEdit()
        license_text.setReadOnly(True)
        license_text.setPlainText("""MIT License

Copyright (c) 2026 Andrew Hopkins

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

In simple terms:

✅ Free to use for any purpose (personal, commercial, ministry)
✅ Free to modify and distribute
✅ Free to include in other projects
✅ No warranty or liability
ℹ️  Just keep the copyright notice

This permissive license allows maximum freedom while protecting the author
from liability. It's the same license used by many popular open-source projects.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

NET Bible® Copyright Notice

THE NET BIBLE®, New English Translation (NET)

Scripture quoted by permission. Quotations designated (NET) are from the
NET Bible® copyright ©1996, 2019 by Biblical Studies Press, L.L.C.
http://netbible.com All rights reserved.

The bibles.db published with this program on GitHub does not include the
NET Bible® or the other translations still under copyright (JUB, LEB, LIT,
MKJ, BBE).  Where a copy of bibles.db does include the NET Bible®, its text
is used under the terms of the NET Bible® copyright for non-commercial use.

For complete NET Bible® copyright information and permissions, visit:
https://netbible.org/copyright/

THE NAMES: THE NET BIBLE®, NEW ENGLISH TRANSLATION COPYRIGHT (c) 1996 BY
BIBLICAL STUDIES PRESS, L.L.C. NET Bible® IS A REGISTERED TRADEMARK.
THE NET BIBLE® LOGO, SERVICE MARK COPYRIGHT (c) 1997 BY BIBLICAL STUDIES
PRESS, L.L.C. ALL RIGHTS RESERVED.""")

        layout.addWidget(license_text)

        # Close button
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn)

        dialog.exec()

    # Where the updater reads from.
    #
    # Updates come from the latest RELEASE on GitHub, not from the main
    # branch. The main branch holds work in progress; a release is a fixed,
    # tested snapshot with a tag such as v1.1.7. The updater asks GitHub
    # which release is the latest, and then downloads the program files as
    # they were at that tag. So work can be pushed to main at any time
    # without it reaching users before it is released.
    #
    # update_files.txt in the release lists every file to replace, so new
    # modules can be added to a release without changing the updater itself.
    # UPDATE_FALLBACK_FILES is used only when that list cannot be downloaded.
    UPDATE_REPO = "andyinva/bible-search-lite"
    UPDATE_API_URL = "https://api.github.com/repos/andyinva/bible-search-lite/releases/latest"
    UPDATE_RELEASE_PAGE = "https://github.com/andyinva/bible-search-lite/releases/latest"
    UPDATE_RAW_URL = "https://raw.githubusercontent.com/andyinva/bible-search-lite/"
    UPDATE_FALLBACK_FILES = [
        "bible_search_lite.py", "bible_search.py", "bible_search_service.py",
        "subject_manager.py", "subject_verse_manager.py", "subject_comment_manager.py",
        "export_dialog.py", "translation_compare.py", "verse_evaluator.py",
        "desktop_icon.py", "bible_search_lite.png", "bible_search_lite.ico",
        "VERSION.txt", "SEARCH_OPERATORS.md",
        "bible_search_ui/__init__.py", "bible_search_ui/ui/__init__.py",
        "bible_search_ui/ui/widgets.py", "bible_search_ui/ui/dialogs.py",
        "bible_search_ui/config/__init__.py", "bible_search_ui/config/config_manager.py",
        "bible_search_ui/controllers/__init__.py",
        "bible_search_ui/controllers/search_controller.py",
    ]

    @staticmethod
    def version_tuple(text):
        """
        Turn 'v1.1.6' or '1.1.6' into (1, 1, 6) so versions compare as numbers.
        Comparing the strings directly would rank '1.1.10' below '1.1.9'.
        """
        parts = []
        for piece in text.strip().lstrip("vV").split("."):
            digits = "".join(ch for ch in piece if ch.isdigit())
            parts.append(int(digits) if digits else 0)
        return tuple(parts)

    def update_base_url(self, tag):
        """
        Return the web address the files of one release are downloaded from.

        Args:
            tag (str): The release tag, for example "v1.1.7".
        """
        return self.UPDATE_RAW_URL + tag + "/"

    def latest_release_tag(self):
        """
        Ask GitHub for the tag of the latest published release.

        Two ways are tried:
          1. GitHub's API, which answers with a small JSON document
             holding "tag_name".
          2. If that fails (GitHub limits how often the API may be asked
             from one internet address), the "latest release" web page,
             which forwards to an address ending in the tag.

        Returns:
            str: The tag, for example "v1.1.7".

        Raises:
            urllib.error.URLError: When GitHub cannot be reached.
            ValueError: When no usable release tag was found.
        """
        import json
        import re

        tag = ""
        try:
            request = urllib.request.Request(self.UPDATE_API_URL, headers={
                "User-Agent": "BibleSearchLite",            # GitHub's API requires one
                "Accept": "application/vnd.github+json",
            })
            with urllib.request.urlopen(request, timeout=10) as response:
                tag = json.loads(response.read().decode("utf-8")).get("tag_name", "")
        except Exception:
            tag = ""

        if not tag:
            # Second way: follow the "latest release" page to its real address
            request = urllib.request.Request(self.UPDATE_RELEASE_PAGE,
                                             headers={"User-Agent": "BibleSearchLite"})
            with urllib.request.urlopen(request, timeout=10) as response:
                final_address = response.geturl()
            if "/releases/tag/" in final_address:
                tag = final_address.rsplit("/releases/tag/", 1)[1].strip("/")

        # The tag becomes part of a web address, so accept only plain
        # version-like text (letters, digits, dot, dash, underscore)
        if not tag or not re.fullmatch(r"[A-Za-z0-9._-]+", tag):
            raise ValueError("No published release was found on GitHub")
        return tag

    def check_for_updates(self):
        """Check GitHub for a newer release of the program"""
        try:
            # Show checking message
            self.set_message("\u23f3 Checking for updates...")
            QApplication.processEvents()  # Update UI immediately

            # Ask GitHub which release is the latest
            try:
                latest_version = self.latest_release_tag()
            except (urllib.error.URLError, ValueError) as e:
                QMessageBox.warning(
                    self,
                    "Update Check Failed",
                    f"Could not check for updates.\n\n"
                    f"Error: {e}\n\n"
                    f"Please check your internet connection."
                )
                self.set_message("\u274c Update check failed")
                return

            # Compare versions numerically, not as strings
            current = VERSION

            if self.version_tuple(latest_version) > self.version_tuple(current):
                # Update available
                reply = QMessageBox.question(
                    self,
                    "Update Available",
                    f"A new version is available!\n\n"
                    f"Current version: {current}\n"
                    f"Latest version: {latest_version}\n\n"
                    f"Would you like to download the update?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                )

                if reply == QMessageBox.StandardButton.Yes:
                    self.download_update(latest_version)
                else:
                    self.set_message("Update cancelled")
            else:
                # Already up to date
                QMessageBox.information(
                    self,
                    "No Updates Available",
                    f"You are running the latest version ({current}).\n\n"
                    f"No updates are available at this time."
                )
                self.set_message(f"\u2713 Up to date (v{current})")

        except Exception as e:
            QMessageBox.critical(
                self,
                "Update Check Error",
                f"An error occurred while checking for updates:\n\n{e}"
            )
            self.set_message("\u274c Update check error")

    def fetch_update_file_list(self, base_url):
        """
        Read update_files.txt from the release. Falls back to the built-in
        list if the file cannot be fetched, so older releases still update.

        Args:
            base_url (str): Where the release's files are (update_base_url).
        """
        try:
            with urllib.request.urlopen(base_url + "update_files.txt", timeout=10) as response:
                lines = response.read().decode("utf-8").splitlines()
            files = [ln.strip() for ln in lines if ln.strip() and not ln.strip().startswith("#")]
            if files:
                return files
        except Exception:
            pass
        return list(self.UPDATE_FALLBACK_FILES)

    def download_update(self, tag):
        """
        Download and install the release with the given tag.

        Args:
            tag (str): The release tag to install, for example "v1.1.7"
                (from latest_release_tag).

        The update is done in three steps, so that the program can never
        be left half updated:

          1. Every file named in update_files.txt is downloaded to a
             temporary folder. Nothing in the program folder is touched.
          2. The downloaded files are checked: each Python file must be
             readable Python. A damaged download, or a file written for
             a newer Python than this computer has, is caught here. The
             version written inside the new bible_search_lite.py must
             also match the release tag; otherwise the program would go
             on offering the same update for ever.
          3. The old files are copied to update_backup/ and the new ones
             moved in. If anything goes wrong part way through, the files
             already replaced are put back from the backup.
        """
        import tempfile
        import shutil
        import re

        base_url = self.update_base_url(tag)
        app_dir = os.path.dirname(os.path.abspath(__file__))
        temp_dir = tempfile.mkdtemp(prefix="bsl_update_")
        progress = None
        installing = False      # True once files in the program folder are being replaced
        replaced = []           # (program file, its backup or None) for each file put in so far
        try:
            files = self.fetch_update_file_list(base_url)

            # The list comes from the internet, so make sure every entry
            # stays inside the program folder (no "..", no absolute paths).
            for rel_path in files:
                parts = rel_path.split("/")
                if (rel_path.startswith("/") or "\\" in rel_path or ":" in rel_path
                        or any(part in ("", ".", "..") for part in parts)):
                    raise Exception(f"The update list names a file outside the program folder: {rel_path}")

            progress = QProgressDialog("Downloading update...", "Cancel", 0, len(files), self)
            progress.setWindowTitle("Updating Bible Search Lite")
            progress.setWindowModality(Qt.WindowModality.WindowModal)
            progress.show()

            # Step 1: download everything to the temporary folder
            for index, rel_path in enumerate(files):
                if progress.wasCanceled():
                    raise Exception("Download cancelled by user")
                progress.setLabelText(f"Downloading {rel_path} ...")
                progress.setValue(index)
                QApplication.processEvents()
                target = os.path.join(temp_dir, *rel_path.split("/"))
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with urllib.request.urlopen(base_url + rel_path, timeout=30) as response:
                    data = response.read()
                if not data and not rel_path.endswith("__init__.py"):
                    # (An __init__.py is allowed to be an empty file)
                    raise Exception(f"{rel_path} came back empty")

                # Step 2: a Python file must at least be readable Python
                if rel_path.endswith(".py"):
                    try:
                        compile(data, rel_path, "exec")
                    except (SyntaxError, ValueError) as error:
                        raise Exception(
                            f"{rel_path} did not arrive intact, or needs a newer "
                            f"version of Python than this computer has ({error})")

                # The main program file carries its version number
                # (VERSION = "1.1.7"). It must be the version of this
                # release. If the release was published without changing
                # that line, installing it would leave the program still
                # believing it is the old version, and it would offer the
                # same update every time. Better to stop here.
                if rel_path == "bible_search_lite.py":
                    found = re.search(rb'^VERSION\s*=\s*["\']([^"\']+)["\']', data, re.MULTILINE)
                    inside = found.group(1).decode("ascii", "replace") if found else "unknown"
                    if not found or self.version_tuple(inside) != self.version_tuple(tag):
                        raise Exception(
                            f"Release {tag} was published with version {inside} written "
                            f"inside the program, so it cannot be installed by the updater. "
                            f"Please let the author know")

                with open(target, "wb") as handle:
                    handle.write(data)

            # Step 3: back up the current files, then move the new ones in
            progress.setLabelText("Installing ...")
            QApplication.processEvents()
            backup_dir = os.path.join(app_dir, "update_backup")
            os.makedirs(backup_dir, exist_ok=True)
            installing = True
            for rel_path in files:
                parts = rel_path.split("/")
                current = os.path.join(app_dir, *parts)
                backup = None
                if os.path.exists(current):
                    backup = os.path.join(backup_dir, *parts)
                    os.makedirs(os.path.dirname(backup), exist_ok=True)
                    shutil.copy2(current, backup)
                os.makedirs(os.path.dirname(current), exist_ok=True)
                replaced.append((current, backup))
                shutil.move(os.path.join(temp_dir, *parts), current)

            progress.setValue(len(files))
            progress.close()

            QMessageBox.information(
                self,
                "Update Complete",
                f"Bible Search Lite has been updated to {tag} "
                f"({len(files)} files).\n\n"
                "Please restart the application for changes to take effect.\n\n"
                f"The previous files were saved in:\n{backup_dir}"
            )
            self.set_message("\u2713 Update downloaded - Please restart")

        except Exception as e:
            if progress is not None:
                progress.close()

            # If the failure came while files were being replaced, put the
            # earlier files back so the program is whole again.
            outcome = "Nothing has been changed."
            if installing:
                try:
                    for current, backup in reversed(replaced):
                        if backup is not None:
                            shutil.copy2(backup, current)      # put the old file back
                        elif os.path.exists(current):
                            os.remove(current)                 # a new file: take it out again
                    outcome = "The files already replaced have been put back, so nothing has changed."
                except Exception as restore_error:
                    outcome = ("Some files were replaced and could not be put back "
                               f"({restore_error}). The previous files are in the "
                               "update_backup folder inside the program folder.")

            if "cancelled" not in str(e).lower():
                QMessageBox.critical(
                    self,
                    "Update Failed",
                    f"Failed to install the update:\n\n{e}\n\n"
                    f"{outcome} You can update manually from:\n"
                    f"https://github.com/andyinva/bible-search-lite"
                )
            self.set_message("\u274c Update failed")
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)


    def running_under_wsl(self):
        """
        Detect whether the program is running inside WSL (Windows
        Subsystem for Linux) rather than on native Linux or Windows.

        Returns:
            bool: True when running under WSL
        """
        try:
            # /proc/version mentions "microsoft" only under WSL
            if os.path.exists('/proc/version'):
                with open('/proc/version') as f:
                    return 'microsoft' in f.read().lower()
        except Exception:
            pass
        return False

    def copy_text_to_clipboard(self, text, html=None):
        """
        Put text on the clipboard so that ANY program can paste it.

        Qt's clipboard call is enough on native Windows and native
        Linux.  Under WSL, however, Qt only sets the LINUX clipboard,
        and WSL's automatic bridge to the Windows clipboard is
        unreliable — Windows programs (like MS Word) then see a
        clipboard entry they cannot actually read and show errors such
        as "there was a problem" when pasting.

        To fix that, when running under WSL we ALSO write the text
        directly to the real Windows clipboard using Windows' own
        clip.exe utility, which WSL can call.

        Args:
            text (str): The text to place on the clipboard
            html (str): Optional formatted copy of the same text, for word
                processors. It is set together with the text in ONE clipboard
                entry (setting the clipboard twice can leave it empty for
                other programs). Under WSL it is left out: only plain text
                crosses reliably to Windows.
        """
        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtCore import QMimeData

        # Always set the Qt clipboard (covers native Windows/Linux and
        # pasting into other Linux applications under WSL)
        if html and not self.running_under_wsl():
            mime = QMimeData()
            mime.setText(text)
            mime.setHtml(html)
            QApplication.clipboard().setMimeData(mime)
        else:
            QApplication.clipboard().setText(text)

        # Under WSL, mirror the text to the Windows clipboard as well
        if self.running_under_wsl():
            try:
                import subprocess
                import shutil

                # Find clip.exe (on the PATH via WSL interop, with the
                # standard System32 location as a fallback)
                clip_path = shutil.which('clip.exe') or '/mnt/c/Windows/System32/clip.exe'

                # Windows programs expect CRLF line endings
                windows_text = text.replace('\n', '\r\n')

                # Lead with a byte-order mark (\ufeff) and encode as
                # UTF-16 so clip.exe preserves special characters
                data = ('\ufeff' + windows_text).encode('utf-16-le')

                subprocess.run([clip_path], input=data, timeout=10, check=True)
                self.debug_print("📋 Mirrored text to the Windows clipboard via clip.exe")
            except Exception as e:
                # If the mirror fails we still have the Qt clipboard,
                # so just note the problem rather than interrupting
                self.debug_print(f"⚠️  Windows clipboard mirror failed: {e}")

    def copy_checked_verses(self, window_id):
        """
        Copy the checked verses of ONE window to the clipboard.

        Called by the Copy button on that window's selection bar. After a
        successful copy only that window's boxes are unchecked (which
        hides its bar); boxes checked in the other windows are untouched.

        Args:
            window_id (str): 'search' (Window 2), 'reading' (Window 3)
                or 'subject' (Window 4)
        """
        from PyQt6.QtWidgets import QMessageBox

        self.debug_print(f"📋 Copy requested from window: {window_id}")

        if window_id not in self.verse_lists:
            self.debug_print(f"❌ Window '{window_id}' not in verse_lists")
            return

        verse_list = self.verse_lists[window_id]
        selected = verse_list.get_selected_verses()
        self.debug_print(f"📋 Selected verses: {len(selected)}")
        if not selected:
            self.set_message("No verses selected to copy")
            return

        # Gather the checked verses, in the window's order
        import verse_format
        verses = []
        for verse_id in selected:
            if verse_id in verse_list.verse_items:
                # verse_items returns (QListWidgetItem, VerseItemWidget) tuple
                list_item, verse_widget = verse_list.verse_items[verse_id]
                verses.append({
                    'translation': verse_widget.translation,
                    'book': verse_widget.book_abbrev,
                    'chapter': verse_widget.chapter,
                    'verse': verse_widget.verse_number,
                    # Remove ALL highlight markers before copying. This covers
                    # both [word] and the wildcard form [base]{variation}.
                    'text': verse_widget.get_clean_text(),
                })

        if not verses:
            self.set_message("No verses to copy")
            return

        # Lay them out as the Settings say: with or without the translation
        # code, one verse per line (list) or a run of verses per paragraph
        blocks = verse_format.blocks(verses, self.include_translation_code, self.paragraph_format)
        text_lines = [verse_format.plain_text(b) for b in blocks]
        # Paragraphs are kept apart by a blank line, list lines are not, unless
        # "Remove blank lines" is ticked: then every block starts on the next line
        gap = "\n\n" if (self.paragraph_format and not self.remove_blank_lines) else "\n"
        clipboard_text = gap.join(text_lines)

        # Check size limits: warn if more than 50 verses or 50KB
        verse_count = len(verses)
        text_size_kb = len(clipboard_text.encode('utf-8')) / 1024

        # Warn if too much data
        if verse_count > 50:
            reply = QMessageBox.question(
                self,
                "Large Copy Warning",
                f"You are copying {verse_count} verses ({text_size_kb:.1f} KB).\n\n"
                f"This is a large amount of data. Continue?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.No:
                return
        elif text_size_kb > 50:
            reply = QMessageBox.question(
                self,
                "Large Copy Warning",
                f"You are copying {text_size_kb:.1f} KB of text ({verse_count} verses).\n\n"
                f"This is a large amount of data. Continue?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.No:
                return

        # Word processors paste each plain-text line as a paragraph with space
        # after it, which looks like a blank line between verses. With "Remove
        # blank lines" ticked an HTML copy is added in which the verses are
        # lines of ONE paragraph, so they paste without those gaps.
        html_text = None
        if self.remove_blank_lines:
            from html import escape
            html_text = '<p style="margin:0">' + '<br>'.join(escape(l) for l in text_lines) + '</p>'

        # Copy to clipboard (handles the WSL -> Windows bridge too)
        self.copy_text_to_clipboard(clipboard_text, html_text)
        self.debug_print(f"📋 Copied to clipboard:")
        self.debug_print(f"   First verse: {text_lines[0][:100]}..." if text_lines else "   (empty)")

        # Uncheck the boxes in THIS window only. That hides its selection
        # bar. Verses checked in other windows stay checked.
        verse_list.select_none()
        self.debug_print(f"📋 Unchecked all verses in window '{window_id}'")

        # Show success message
        self.set_message(f"Copied {verse_count} verse(s) to clipboard ({text_size_kb:.1f} KB)")
        self.debug_print(f"✅ Copy complete: {verse_count} verses, {text_size_kb:.1f} KB")

    def export_checked_verses(self, window_id):
        """
        Open the Export dialog for ONE window's checked verses.

        Called by the Export button on that window's selection bar. The
        dialog opens already set to that window and to "Selected verses
        only". When the export succeeds the dialog unchecks that window's
        boxes itself (see ExportDialog.uncheck_exported_verses).

        Args:
            window_id (str): 'search', 'reading' or 'subject'
        """
        from export_dialog import ExportDialog

        dialog = ExportDialog(self, source=window_id)
        dialog.exec()

    def on_export_messages_clicked(self):
        """
        Open the Export dialog set to the Messages database.

        This is the "Export Messages" button in the Window 1 title bar.
        Messages have no check boxes, so this export has no selection bar.
        """
        from export_dialog import ExportDialog

        dialog = ExportDialog(self, source='messages')
        dialog.exec()

    def acquire_from_window(self, window_id):
        """
        Acquire ONE window's checked verses into the chosen subject.

        Called by the Acquire button on the selection bar of Window 2 or
        Window 3. The subject is the one chosen in Window 3's subject
        dropdown or, if that is empty, the subject showing in Window 4.

        Args:
            window_id (str): 'search' (Window 2) or 'reading' (Window 3)
        """
        from PyQt6.QtWidgets import QMessageBox

        # Acquiring a very large batch is easy to do by accident with
        # Select All, so ask first (the same idea as the large copy warning).
        count = self.verse_lists[window_id].get_selected_count()
        if count > 50:
            reply = QMessageBox.question(
                self,
                "Large Acquire Warning",
                f"You are about to acquire {count} verses into a subject.\n\nContinue?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.No:
                return

        self.acquire_checked_verses([window_id])

    def on_find(self):
        """Find/filter verses in current subject"""
        from PyQt6.QtWidgets import QInputDialog
        
        if not hasattr(self, 'current_subject_id') or not self.current_subject_id:
            self.set_message("Please select a subject first")
            return
        
        search_term, ok = QInputDialog.getText(
            self,
            "Find in Subject",
            "Enter search term:"
        )
        
        if ok and search_term.strip():
            # Simple case-insensitive search in displayed verses
            found_count = 0
            if 'subject' in self.verse_lists:
                    for verse_id, verse_item in self.verse_lists['subject'].verse_items.items():
                        # Unpack tuple: (QListWidgetItem, VerseItemWidget)
                        _, widget = verse_item
                        if search_term.lower() in widget.text.lower():
                            found_count += 1
            
            if found_count > 0:
                self.set_message(f"Found '{search_term}' in {found_count} verse(s)")
            else:
                self.set_message(f"'{search_term}' not found")



    def on_add_comment(self):
        """Add comment to selected verse - placeholder"""
        self.set_message("Comment functionality coming soon")
    
    def on_edit_comment(self):
        """Edit comment - placeholder"""
        self.set_message("Comment functionality coming soon")
    
    def on_delete_comment(self):
        """Delete comment - placeholder"""
        self.set_message("Comment functionality coming soon")


    def on_save_comment(self):
        """Save comment - placeholder"""
        self.set_message("Comment functionality coming soon")


    def on_close_comment(self):
        """Close comment editor - placeholder"""
        self.set_message("Comment functionality coming soon")


    def load_config(self):
        """Load saved configuration including window geometry, splitter sizes, and search history"""
        config = self.config_manager.load()
        if config:
            # Restore window geometry
            if 'window_geometry' in config:
                geom = config['window_geometry']
                x = geom['x']
                y = geom['y']
                width = geom['width']
                height = geom['height']

                # Ensure window is not positioned off-screen (especially on Windows)
                # Minimum y position should be at least 0 (not above screen top)
                if y < 0:
                    y = 0
                    self.debug_print(f"⚠️  Adjusted window y position from {geom['y']} to {y} (was off-screen)")

                # Ensure x position is reasonable (not too far left)
                if x < -100:  # Allow some negative for multi-monitor, but not extreme
                    x = 100
                    self.debug_print(f"⚠️  Adjusted window x position from {geom['x']} to {x} (was off-screen)")

                self.setGeometry(x, y, width, height)
                self.debug_print(f"✓ Restored window geometry: {width}x{height} at ({x}, {y})")

            # Restore main splitter sizes (after UI is created)
            if 'splitter_sizes' in config and hasattr(self, 'main_splitter'):
                self.main_splitter.setSizes(config['splitter_sizes'])
                self.debug_print(f"✓ Restored main splitter sizes: {config['splitter_sizes']}")

            # Restore checkbox states
            if 'checkboxes' in config:
                checkboxes = config['checkboxes']
                if hasattr(self, 'case_sensitive_cb'):
                    self.case_sensitive_cb.setChecked(checkboxes.get('case_sensitive', False))
                if hasattr(self, 'unique_verse_cb'):
                    self.unique_verse_cb.setChecked(checkboxes.get('unique_verse', False))
                if hasattr(self, 'abbreviate_results_cb'):
                    self.abbreviate_results_cb.setChecked(checkboxes.get('abbreviate_results', False))
                if hasattr(self, 'reading_hold_cb'):
                    held = checkboxes.get('reading_hold_translation')
                    if checkboxes.get('reading_hold') and held:
                        self.populate_reading_versions()
                        self.set_reading_version_box(held)
                        self.reading_hold_cb.blockSignals(True)
                        self.reading_hold_cb.setChecked(True)
                        self.reading_hold_cb.blockSignals(False)
                        self.reading_hold_translation = held
                if hasattr(self, 'word_window_cb'):
                    # The size first, so it is there when the box is ticked
                    self.word_window_input.setText(str(checkboxes.get('word_window_size', 10)))
                    self.word_window_cb.setChecked(checkboxes.get('word_window', False))
                self.debug_print(f"✓ Restored checkbox states: case_sensitive={checkboxes.get('case_sensitive', False)}, unique_verse={checkboxes.get('unique_verse', False)}, abbreviate={checkboxes.get('abbreviate_results', False)}")

            # Restore selected translations
            if 'selected_translations' in config:
                saved_translations = config['selected_translations']
                # Validate that saved translations exist in current database
                available_abbreviations = [t.abbreviation for t in self.search_controller.bible_search.translations]
                valid_translations = [t for t in saved_translations if t in available_abbreviations]
                if valid_translations:
                    self.selected_translations = valid_translations
                    # Update button text to show count
                    count = len(self.selected_translations)
                    self.translations_button.setText(f"Translations ({count})")
                    self.debug_print(f"✓ Restored {len(self.selected_translations)} selected translations: {self.selected_translations}")
                else:
                    self.debug_print(f"⚠️  No valid translations in saved config, using default [KJV]")

            # Restore the "include translation code when copying/exporting"
            # setting (defaults to True when not present in the config)
            self.include_translation_code = config.get('include_translation_code', True)
            # Restore paragraph format for copy/export/print (off when not saved)
            self.paragraph_format = config.get('paragraph_format', False)
            # Restore "no blank lines between verses" (off when not saved)
            self.remove_blank_lines = config.get('remove_blank_lines', False)
            self.debug_print(f"✓ Restored include_translation_code: {self.include_translation_code}")

            # Restore the Compare search "hide routine differences" setting
            self.compare_hide_routine = config.get('compare_hide_routine', True)

            # Restore how many search results are loaded at a time
            try:
                self.results_batch_size = max(100, int(config.get('results_batch_size', 300)))
            except (TypeError, ValueError):
                self.results_batch_size = 300
            self.load_more_btn.setText(f"Load Next {self.results_batch_size}")

            # Restore the AI evaluation model and instruction. (The API
            # key is NOT in this file; see ApiKeyStore in verse_evaluator.py.)
            self.eval_model_label = config.get('eval_model_label')
            self.eval_instruction = config.get('eval_instruction')
            self.ask_chapter_cb.setChecked(config.get('ask_include_chapter', True))

            # Restore font settings
            if 'font_settings' in config:
                font_settings = config['font_settings']
                self.title_font_size = font_settings.get('title_font_size', 0)
                self.verse_font_size = font_settings.get('verse_font_size', 0)
                # Apply the font settings
                self.apply_font_settings()
                self.debug_print(f"✓ Restored font settings: title={self.title_font_size}, verse={self.verse_font_size}")

            # Load search history
            if 'search_history' in config:
                self.search_history = config['search_history']
                # Populate the search input dropdown with history (if widget exists)
                if hasattr(self, 'search_input') and self.search_input is not None:
                    self.search_input.clear()
                    self.search_input.addItems(self.search_history)
                    # Set to empty on startup (don't auto-select first item)
                    self.search_input.setCurrentIndex(-1)
                    self.search_input.lineEdit().clear()
                    self.debug_print(f"✓ Loaded {len(self.search_history)} search history items (starting empty)")

            # Restore book filter selection
            # Restore the Select Books history (list of lists of names)
            if 'book_selection_history' in config:
                history = config['book_selection_history']
                if isinstance(history, list):
                    self.book_selection_history = [
                        list(h) for h in history if isinstance(h, list)
                    ][-self.BOOK_HISTORY_LIMIT:]
                    self.debug_print(f"✓ Restored book selection history: "
                                     f"{len(self.book_selection_history)} entries")

            if 'selected_book_filter' in config:
                self.selected_book_filter = config['selected_book_filter']
                if hasattr(self, 'books_button') and self.books_button is not None:
                    # Update button text based on selection
                    filter_name = self.selected_book_filter
                    if filter_name in ["Old Testament", "New Testament"]:
                        short_name = "OT" if filter_name == "Old Testament" else "NT"
                        self.books_button.setText(short_name)
                    else:
                        self.books_button.setText(filter_name)
                    self.debug_print(f"✓ Restored book filter: {self.selected_book_filter}")
        self.debug_print("✓ Configuration loaded")

    def save_config(self):
        """Save current configuration including search history and window sizes"""
        config = {
            'window_geometry': {
                'x': self.x(),
                'y': self.y(),
                'width': self.width(),
                'height': self.height()
            },
            'splitter_sizes': self.main_splitter.sizes() if hasattr(self, 'main_splitter') and self.main_splitter else [80, 200, 250, 200, 100],
            'selected_translations': self.selected_translations,
            'selected_book_filter': self.selected_book_filter,
            # Past selections for the Select Books dialog's arrows
            'book_selection_history': self.book_selection_history,
            'checkboxes': {
                'case_sensitive': self.case_sensitive_cb.isChecked(),
                'unique_verse': self.unique_verse_cb.isChecked(),
                'abbreviate_results': self.abbreviate_results_cb.isChecked(),
                'word_window': self.word_window_cb.isChecked(),
                'word_window_size': int(self.word_window_input.text()) if self.word_window_input.text().isdigit() else 10,
                'reading_hold': self.reading_hold_cb.isChecked(),
                'reading_hold_translation': self.reading_hold_translation
            },
            'font_settings': {
                'title_font_size': self.title_font_size,
                'verse_font_size': self.verse_font_size
            },
            # Whether copied/exported verse references include the
            # 3-letter translation code (Settings dialog toggle)
            'include_translation_code': self.include_translation_code,
            # Copy/export/print in paragraph format (Settings dialog toggle)
            'paragraph_format': self.paragraph_format,
            # List format without blank lines between verses (Settings toggle)
            'remove_blank_lines': self.remove_blank_lines,
            # Compare search: fold thee/you, hath/has, LORD/Jehovah etc.
            'compare_hide_routine': self.compare_hide_routine,
            'results_batch_size': self.results_batch_size,
            # AI evaluation choices (never the API key itself)
            'eval_model_label': self.eval_model_label,
            'eval_instruction': self.eval_instruction,
            'ask_include_chapter': self.ask_chapter_cb.isChecked(),
            'search_history': self.search_history
        }

        # Save Windows 4 & 5 internal splitter sizes
        if self.subject_manager and hasattr(self.subject_manager, 'container_widget'):
            subject_splitter = self.subject_manager.container_widget.findChild(QSplitter)
            if subject_splitter:
                config['subject_splitter_sizes'] = subject_splitter.sizes()
                self.debug_print(f"✓ Saved Windows 4 & 5 splitter sizes: {subject_splitter.sizes()}")

        self.config_manager.save(config)

    def closeEvent(self, event):
        """Handle application close event - save configuration and cleanup"""
        # A question still waiting for its answer must be stopped before
        # the window goes away.
        if self.ask_worker is not None and self.ask_worker.isRunning():
            self.ask_worker.terminate()
            self.ask_worker.wait(2000)

        # Clear subject dropdown selections
        if hasattr(self, 'reading_subject_combo'):
            self.reading_subject_combo.setCurrentIndex(0)  # Reset to empty
            self.debug_print("✓ Cleared subject dropdown selection")

        # Reset book filter to "All Books" before saving
        self.selected_book_filter = "All Books"
        # Also drop any custom "Select Books" selection so the next
        # session starts clean
        self.custom_book_selection = None
        self.debug_print("✓ Reset book filter to 'All Books' for next session")

        # Save configuration (including window sizes)
        self.save_config()
        self.debug_print("✓ Configuration saved on exit")

        event.accept()

    def add_sample_verses(self):
        """Add sample verses for demonstration - optional"""
        # Sample verses can be added here if desired
        # Currently no samples are added by default
        pass

    def load_cross_references(self, verse_reference):
        """
        Load cross-references for a given verse from the database.

        Args:
            verse_reference (str): Verse reference (e.g., "Gen 1:1", "John 3:16")
                                  Can be abbreviation or full name

        Returns:
            list: List of tuples (to_reference, to_text, relevance_score)
        """
        import sqlite3

        try:
            # Connect to the bibles database
            db_path = self.search_controller.bible_search.database_path
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()

            # Convert abbreviation to full book name if needed
            # Parse the reference to extract book abbreviation
            parts = verse_reference.split()
            if parts[0].isdigit() and len(parts) > 1:
                # Numbered book like "1 Sam" or "1Sa"
                book_abbrev = f"{parts[0]} {parts[1]}"
                chapter_verse = parts[2] if len(parts) > 2 else ""
            else:
                # Single-word book like "Gen" or "Genesis"
                book_abbrev = parts[0]
                chapter_verse = parts[1] if len(parts) > 1 else ""

            # Look up full book name from abbreviation
            cursor.execute("SELECT name FROM books WHERE abbreviation = ?", (book_abbrev,))
            result = cursor.fetchone()

            if result:
                full_book_name = result[0]
                full_reference = f"{full_book_name} {chapter_verse}"
            else:
                # Already a full name or not found
                full_reference = verse_reference

            # Query cross-references ordered by relevance
            cursor.execute("""
                SELECT to_reference, to_text, relevance_score
                FROM cross_references
                WHERE from_reference = ?
                ORDER BY relevance_score DESC
                LIMIT 20
            """, (full_reference,))

            references = cursor.fetchall()
            conn.close()

            self.debug_print(f"📖 Found {len(references)} cross-references for {full_reference}")
            return references

        except Exception as e:
            self.debug_print(f"❌ Error loading cross-references: {e}")
            return []

    def save_window3_to_history_before_update(self, new_verse_reference):
        """
        Save current Window 3 state to history before loading new verses.
        This should be called BEFORE clearing Window 3.

        Args:
            new_verse_reference (str): The verse reference we're about to load
        """
        # Only save if we have a current verse AND it's different from the new one
        current_verse = getattr(self, '_current_cross_ref_verse', None)
        if not current_verse or current_verse == new_verse_reference:
            return

        # Only save if the cross-references dropdown has content
        if not (self.cross_references_combo.isEnabled() and self.cross_references_combo.count() > 1):
            return

        # Save the current references list
        current_refs = []
        for i in range(1, self.cross_references_combo.count()):
            ref = self.cross_references_combo.itemData(i)
            text = self.cross_references_combo.itemText(i)
            if ref:
                current_refs.append((ref, text))

        # Save Window 3 verse list state (THIS is why we call before clearing!)
        verse_list_state = []
        try:
            for verse_id, verse_item in self.verse_lists['reading'].verse_items.items():
                _, verse_widget = verse_item
                verse_list_state.append({
                    'verse_id': verse_id,
                    'translation': verse_widget.translation,
                    'book_abbrev': verse_widget.book_abbrev,
                    'chapter': verse_widget.chapter,
                    'verse_number': verse_widget.verse_number,
                    'text': verse_widget.text_label.text(),
                    'is_highlighted': verse_widget.is_highlighted
                })

            # Add to history stack (verse_reference, references_list, verse_list_state)
            self.cross_ref_history.append((current_verse, current_refs, verse_list_state))
            self.debug_print(f"📚 Saved to history: {current_verse} ({len(current_refs)} refs, {len(verse_list_state)} verses)")
        except Exception as e:
            self.debug_print(f"⚠️  Error saving Window 3 state to history: {e}")
            # Still add to history with empty verse list if there's an error
            self.cross_ref_history.append((current_verse, current_refs, []))
            self.debug_print(f"📚 Saved to history (without verse list): {current_verse} ({len(current_refs)} refs)")

    def update_cross_references_dropdown(self, verse_reference):
        """
        Update the cross-references dropdown with references for the selected verse.
        Note: History saving is now done in save_window3_to_history_before_update()
        which is called BEFORE Window 3 is cleared.

        Args:
            verse_reference (str): Verse reference (e.g., "Genesis 1:1")
        """
        # Store the new verse reference
        self._current_cross_ref_verse = verse_reference

        # Load cross-references from database
        references = self.load_cross_references(verse_reference)

        # Clear existing items
        self.cross_references_combo.clear()

        if len(references) > 0:
            # Add header item
            self.cross_references_combo.addItem(f"References ({len(references)})")

            # Add each cross-reference
            for to_ref, to_text, score in references:
                # Truncate text if too long
                display_text = to_text[:80] + "..." if to_text and len(to_text) > 80 else to_text
                item_text = f"{to_ref} - {display_text}" if to_text else to_ref
                self.cross_references_combo.addItem(item_text)

                # Store the full reference in item data
                self.cross_references_combo.setItemData(
                    self.cross_references_combo.count() - 1,
                    to_ref
                )

            # Enable and highlight the dropdown
            self.cross_references_combo.setEnabled(True)

            # Green highlight style
            self.cross_references_combo.setStyleSheet("""
                QComboBox {
                    background-color: #e8f5e9;
                    border: 2px solid #4CAF50;
                    padding: 4px;
                    border-radius: 2px;
                    min-height: 20px;
                    font-weight: bold;
                }
                QComboBox:hover {
                    background-color: #c8e6c9;
                }
                QComboBox::drop-down {
                    border: none;
                }
                QComboBox QAbstractItemView {
                    background-color: white;
                    selection-background-color: #e3f2fd;
                    selection-color: black;
                    color: black;
                }
                QComboBox QAbstractItemView::item {
                    color: black;
                    padding: 4px;
                }
                QComboBox QAbstractItemView::item:selected {
                    background-color: #e3f2fd;
                    color: black;
                }
                QComboBox QAbstractItemView::item:hover {
                    background-color: #bbdefb;
                    color: black;
                }
            """)

            self.debug_print(f"✅ Cross-references dropdown updated with {len(references)} references")

            # Show Go Back button if there's history
            if len(self.cross_ref_history) > 0:
                self.go_back_btn.setVisible(True)
                self.go_back_btn.setEnabled(True)
            else:
                self.go_back_btn.setVisible(False)

        else:
            # No references found - gray out
            self.cross_references_combo.addItem("References (0)")
            self.cross_references_combo.setEnabled(False)
            self.cross_references_combo.setStyleSheet(self.get_combobox_style())

            # Hide Go Back button when no references
            self.go_back_btn.setVisible(False)

            self.debug_print(f"⚪ No cross-references found for {verse_reference}")

    def on_go_back_references(self):
        """Restore the previous cross-reference list and Window 3 verse list from history."""
        if len(self.cross_ref_history) == 0:
            self.debug_print("⚠️  No history to go back to")
            return

        # Pop the last state from history
        verse_reference, references_list, verse_list_state = self.cross_ref_history.pop()

        self.debug_print(f"⬅️  Going back to: {verse_reference} ({len(references_list)} refs, {len(verse_list_state)} verses)")

        # Restore Window 3 verse list
        from PyQt6.QtGui import QFont, QColor, QBrush

        # Clear reading window
        self.verse_lists['reading'].clear_verses()

        # Get verse font size
        verse_size = self.verse_font_sizes[self.verse_font_size]

        # Restore verses
        for verse_data in verse_list_state:
            self.verse_lists['reading'].add_verse(
                verse_data['verse_id'],
                verse_data['translation'],
                verse_data['book_abbrev'],
                verse_data['chapter'],
                verse_data['verse_number'],
                verse_data['text']
            )

            # Apply font
            verse_id = verse_data['verse_id']
            if verse_id in self.verse_lists['reading'].verse_items:
                list_item, verse_widget = self.verse_lists['reading'].verse_items[verse_id]
                verse_font = QFont("IBM Plex Mono")
                verse_font.setBold(False)
                verse_font.setPointSizeF(verse_size)
                verse_widget.text_label.setFont(verse_font)

                # Restore highlighting
                if verse_data.get('is_highlighted', False):
                    verse_widget.set_highlighted(True)
                    list_item.setBackground(QBrush(QColor(214, 233, 255)))  # #D6E9FF blue tint
                else:
                    verse_widget.set_highlighted(False)
                    list_item.setBackground(QBrush(QColor(255, 255, 255)))  # White

        # Update size hints after font changes
        self.verse_lists['reading'].update_item_sizes()

        # Update translation label in Reading Window header
        if verse_list_state and hasattr(self, 'reading_section') and hasattr(self.reading_section, 'translation_label') and self.reading_section.translation_label:
            translation_abbrev = verse_list_state[0]['translation']
            translation_name = translation_abbrev  # Default to abbreviation
            for trans in self.search_controller.bible_search.translations:
                if trans.abbreviation == translation_abbrev:
                    translation_name = trans.full_name
                    break
            self.reading_section.translation_label.setText(translation_name)
        if verse_list_state:
            self.set_reading_version_box(verse_list_state[0]['translation'])

        self.debug_print(f"✓ Restored {len(verse_list_state)} verses to Window 3")

        # Update the current verse reference
        self._current_cross_ref_verse = verse_reference

        # Clear and rebuild the references dropdown
        self.cross_references_combo.clear()
        self.cross_references_combo.addItem(f"References ({len(references_list)})")

        # Add saved references
        for ref, text in references_list:
            self.cross_references_combo.addItem(text)
            self.cross_references_combo.setItemData(
                self.cross_references_combo.count() - 1,
                ref
            )

        # Enable and style the dropdown
        self.cross_references_combo.setEnabled(True)
        self.cross_references_combo.setStyleSheet("""
            QComboBox {
                background-color: #e8f5e9;
                border: 2px solid #4CAF50;
                padding: 4px;
                border-radius: 2px;
                min-height: 20px;
                font-weight: bold;
            }
            QComboBox:hover {
                background-color: #c8e6c9;
            }
            QComboBox::drop-down {
                border: none;
            }
            QComboBox QAbstractItemView {
                background-color: white;
                selection-background-color: #e3f2fd;
                selection-color: black;
                color: black;
            }
            QComboBox QAbstractItemView::item {
                color: black;
                padding: 4px;
            }
            QComboBox QAbstractItemView::item:selected {
                background-color: #e3f2fd;
                color: black;
            }
            QComboBox QAbstractItemView::item:hover {
                background-color: #bbdefb;
                color: black;
            }
        """)

        # Hide Go Back button if no more history
        if len(self.cross_ref_history) == 0:
            self.go_back_btn.setVisible(False)

        self.debug_print(f"✅ Restored references and verses for {verse_reference}")

    def on_cross_reference_selected(self, index):
        """
        Handle cross-reference selection from dropdown.
        Navigate to the selected verse reference in the Reading Window.

        Args:
            index (int): Selected index in dropdown
        """
        if index <= 0:  # Index 0 is the header
            return

        # Get the reference from item data
        reference = self.cross_references_combo.itemData(index)
        if not reference:
            return

        self.debug_print(f"🔗 Cross-reference selected: {reference}")

        # Parse the reference and load context
        # The reference format is like "Genesis 1:1" or "John 3:16"
        try:
            import sqlite3

            # Use KJV as default translation for cross-references (or the held version)
            translation = self.reading_translation_for("KJV")

            # Parse book, chapter, verse from reference
            # Format: "Book Chapter:Verse" or "Book Chapter:Verse-EndVerse"
            parts = reference.split()

            # Handle multi-word book names (e.g., "1 Corinthians")
            if parts[0].isdigit() and len(parts[0]) == 1:
                # Numbered book like "1 Corinthians"
                book_full_name = f"{parts[0]} {parts[1]}"
                chapter_verse = parts[2]
            else:
                # Single-word book
                book_full_name = parts[0]
                chapter_verse = parts[1]

            # Convert full book name to abbreviation
            db_path = self.search_controller.bible_search.database_path
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT abbreviation FROM books WHERE name = ?", (book_full_name,))
            result = cursor.fetchone()
            conn.close()

            if not result:
                self.debug_print(f"❌ Book '{book_full_name}' not found in database")
                self.set_message(f"Error: Book '{book_full_name}' not found")
                return

            book_abbrev = result[0]

            # Split chapter:verse
            chapter_part, verse_part = chapter_verse.split(':')
            chapter = int(chapter_part)

            # Handle verse ranges (take the first verse)
            if '-' in verse_part:
                verse = int(verse_part.split('-')[0])
            else:
                verse = int(verse_part)

            self.debug_print(f"   Parsed: {translation} {book_abbrev} {chapter}:{verse}")

            # Load context verses for this reference in the reading window
            # (the reference itself stays at the top and is highlighted)
            self._reading_focus = None
            self.search_controller.load_context(
                translation=translation,
                book=book_abbrev,
                chapter=chapter,
                start_verse=verse,
                num_verses=50
            )

        except Exception as e:
            self.debug_print(f"❌ Error parsing cross-reference '{reference}': {e}")
            import traceback
            traceback.print_exc()
            self.set_message(f"Error loading reference: {reference}")

    def load_subjects_for_reading(self):
        """Load subjects from database into Window 3's subject dropdown."""
        if not self.subject_manager or not self.subject_manager.verse_manager:
            return

        try:
            cursor = self.subject_manager.db_conn.cursor()
            cursor.execute("SELECT id, name FROM subjects ORDER BY name")
            subjects = cursor.fetchall()

            self.reading_subject_combo.clear()
            self.reading_subject_combo.addItem("")  # Empty item for "no selection"

            for subject in subjects:
                self.reading_subject_combo.addItem(subject['name'])

            self.debug_print(f"✓ Loaded {len(subjects)} subjects into Window 3 dropdown")
        except Exception as e:
            self.debug_print(f"Error loading subjects for reading: {e}")

    def on_reading_subject_changed(self, subject_name):
        """Handle subject selection change in Window 3."""
        # Prevent infinite recursion when syncing dropdowns
        if hasattr(self, '_syncing_subjects') and self._syncing_subjects:
            return

        # Update Window 4's Acquire button state
        self.update_subject_acquire_button()

        # Update Window 3 Acquire button styling and enabled state
        # (This now handles both based on subject selection AND verse selections)
        self.update_window3_acquire_style()

        has_subject = bool(subject_name and subject_name.strip())
        if has_subject:
            self.debug_print(f"✓ Reading window subject selected: {subject_name}")

            # Sync to Window 4 and load verses
            if self.subject_manager and self.subject_manager.verse_manager:
                try:
                    # Set flag to prevent recursion
                    self._syncing_subjects = True

                    # Get subject ID
                    cursor = self.subject_manager.db_conn.cursor()
                    cursor.execute("SELECT id FROM subjects WHERE name = ?", (subject_name.strip(),))
                    result = cursor.fetchone()
                    if result:
                        subject_id = result['id']
                        # Set Window 4's dropdown to match Window 3
                        self.subject_manager.verse_manager.subject_dropdown.setCurrentText(subject_name)
                        self.subject_manager.verse_manager.current_subject = subject_name
                        self.subject_manager.verse_manager.current_subject_id = subject_id
                        # Load the verses
                        self.subject_manager.verse_manager.load_subject_verses()
                        self.debug_print(f"✓ Synced Window 4 to Window 3 subject: '{subject_name}'")
                except Exception as e:
                    self.debug_print(f"⚠️  Error syncing subject to Window 4: {e}")
                finally:
                    self._syncing_subjects = False

    def eventFilter(self, obj, event):
        """Handle events for Window 3 subject combo box."""
        from PyQt6.QtCore import QEvent

        # Check if this is the Window 3 subject combo line edit
        # Safely check if dropdown still exists (may be deleted during shutdown)
        try:
            is_reading_subject_combo = (obj == self.reading_subject_combo.lineEdit())
        except RuntimeError:
            # Widget has been deleted (during shutdown)
            return super().eventFilter(obj, event)

        if is_reading_subject_combo:
            if event.type() == QEvent.Type.FocusIn:
                # User clicked into the field - update button state
                text = self.reading_subject_combo.currentText().strip()
                if not text:
                    # Empty field with focus - turn green
                    self.create_subject_btn.setEnabled(True)
                    self.create_subject_btn.setStyleSheet(self.get_button_style(active=True))
                else:
                    # Has text - check if it exists
                    self.update_window3_create_button_state(text)

        return super().eventFilter(obj, event)

    def update_window3_create_button_state(self, text):
        """Update Window 3 Create button state based on typed text.
        Uses a timer to delay checking until user pauses typing.

        Args:
            text: Current text in the subject dropdown
        """
        text = text.strip()

        # Empty field with cursor - enable and turn green immediately (no delay needed)
        if not text:
            self.create_button_check_timer.stop()  # Cancel any pending check
            self.create_subject_btn.setEnabled(True)
            self.create_subject_btn.setStyleSheet(self.get_button_style(active=True))
            return

        # User is typing - keep button green while typing, delay the database check
        self.create_subject_btn.setEnabled(True)
        self.create_subject_btn.setStyleSheet(self.get_button_style(active=True))

        # Restart timer - will check database after 500ms of no typing
        self.create_button_check_timer.stop()
        self.create_button_check_timer.start(500)  # 500ms delay

    def check_window3_create_button_state(self):
        """Check if subject exists in database (called after typing delay)."""
        text = self.reading_subject_combo.currentText().strip()

        if not text:
            return  # Already handled in update method

        # Check if subject already exists
        if self.subject_manager:
            try:
                cursor = self.subject_manager.db_conn.cursor()
                cursor.execute("SELECT id FROM subjects WHERE name = ?", (text,))
                exists = cursor.fetchone() is not None

                if exists:
                    # Subject exists - disable and gray out
                    self.create_subject_btn.setEnabled(False)
                    self.create_subject_btn.setStyleSheet(self.get_button_style(active=False))
                else:
                    # New subject - keep green and enabled
                    self.create_subject_btn.setEnabled(True)
                    self.create_subject_btn.setStyleSheet(self.get_button_style(active=True))
            except Exception as e:
                self.debug_print(f"Error checking subject existence: {e}")
                self.create_subject_btn.setEnabled(False)
                self.create_subject_btn.setStyleSheet(self.get_button_style(active=False))

    def on_create_subject_from_reading(self):
        """Create a new subject from Window 3's dropdown text."""
        subject_name = self.reading_subject_combo.currentText().strip()

        if not subject_name:
            self.set_message("⚠️  Enter a subject name")
            return

        if not self.subject_manager:
            self.set_message("⚠️  Subject features not initialized")
            return

        try:
            cursor = self.subject_manager.db_conn.cursor()
            cursor.execute("INSERT INTO subjects (name) VALUES (?)", (subject_name,))
            self.subject_manager.db_conn.commit()
            subject_id = cursor.lastrowid

            # Reload subjects in Window 3 dropdown
            self.load_subjects_for_reading()
            self.reading_subject_combo.setCurrentText(subject_name)

            # Sync to Window 4
            if self.subject_manager.verse_manager:
                self.subject_manager.verse_manager.load_subjects()
                self.subject_manager.verse_manager.subject_dropdown.setCurrentText(subject_name)
                self.subject_manager.verse_manager.current_subject = subject_name
                self.subject_manager.verse_manager.current_subject_id = subject_id

            self.set_message(f"✓ Created subject: {subject_name}")
            self.debug_print(f"✓ Created subject from Window 3: {subject_name} (ID: {subject_id})")

            # Flash the Create button green to indicate success
            self.flash_button_green(self.create_subject_btn)

        except sqlite3.IntegrityError:
            self.set_message(f"⚠️  Subject '{subject_name}' already exists")
        except Exception as e:
            self.set_message(f"⚠️  Error creating subject: {e}")

    def on_send_to_subject(self):
        """
        Acquire checked verses from BOTH Windows 2 and 3 (old behaviour).

        Kept for the original Acquire buttons, which are now hidden. The
        selection bar buttons call acquire_from_window() instead.
        """
        self.acquire_checked_verses(['search', 'reading'])

    def acquire_checked_verses(self, window_ids):
        """
        Add the checked verses of the given windows to the chosen subject,
        then uncheck those windows' boxes.

        Args:
            window_ids (list): Windows to take checked verses from, e.g.
                ['search'] or ['search', 'reading']
        """
        # Subject name: Window 3's dropdown first, then Window 4's subject
        subject_name = self.reading_subject_combo.currentText().strip()
        if (not subject_name and self.subject_manager
                and self.subject_manager.verse_manager
                and self.subject_manager.verse_manager.current_subject):
            subject_name = self.subject_manager.verse_manager.current_subject

        if not subject_name:
            self.set_message("⚠️ Choose or create a subject first (subject box in Window 3 or 4), then click Acquire")
            return

        if not self.subject_manager:
            self.set_message("⚠️ Subject features not initialized")
            return

        # Collect the checked verses from just the requested windows
        checked_verses = []
        for wid in window_ids:
            checked_verses += self.verse_lists[wid].get_selected_verses()

        if not checked_verses:
            self.set_message("⚠️ No verses selected")
            return

        self.debug_print(f"📊 Acquire: Found {len(checked_verses)} checked verses in {window_ids}")

        try:
            # Check if subject exists, create if not
            cursor = self.subject_manager.db_conn.cursor()
            cursor.execute("SELECT id FROM subjects WHERE name = ?", (subject_name,))
            result = cursor.fetchone()

            if result:
                subject_id = result['id']
                self.debug_print(f"✓ Found existing subject: {subject_name} (ID: {subject_id})")
            else:
                # Create new subject
                cursor.execute(
                    "INSERT INTO subjects (name) VALUES (?)",
                    (subject_name,)
                )
                self.subject_manager.db_conn.commit()
                subject_id = cursor.lastrowid
                self.debug_print(f"✓ Created new subject: {subject_name} (ID: {subject_id})")

                # Reload subjects in both dropdowns
                self.load_subjects_for_reading()
                if self.subject_manager.verse_manager:
                    self.subject_manager.verse_manager.load_subjects()
                    # Select the newly created subject in Window 4
                    self.subject_manager.verse_manager.subject_dropdown.setCurrentText(subject_name)
                    self.subject_manager.verse_manager.current_subject = subject_name
                    self.subject_manager.verse_manager.current_subject_id = subject_id

            # Add verses to subject
            added_count = 0
            for verse_id in checked_verses:
                # Find this verse's widget in one of the requested windows
                verse_widget = None
                for wid in window_ids:
                    if verse_id in self.verse_lists[wid].verse_items:
                        item, verse_widget = self.verse_lists[wid].verse_items[verse_id]
                        break

                if verse_widget:
                    # Insert verse into subject_verses table
                    try:
                        cursor.execute("""
                            INSERT OR IGNORE INTO subject_verses
                            (subject_id, verse_reference, verse_text, translation, order_index)
                            VALUES (?, ?, ?, ?, ?)
                        """, (
                            subject_id,
                            f"{verse_widget.book_abbrev} {verse_widget.chapter}:{verse_widget.verse_number}",
                            verse_widget.text,
                            verse_widget.translation,
                            added_count
                        ))
                        if cursor.rowcount > 0:
                            added_count += 1
                    except Exception as e:
                        self.debug_print(f"Error adding verse: {e}")

            self.subject_manager.db_conn.commit()

            # Uncheck only the windows we acquired from (hides their bars)
            for wid in window_ids:
                self.verse_lists[wid].select_none()

            # Update message
            if added_count > 0:
                self.set_message(
                    f"✓ Sent {added_count} verse(s) to subject: {subject_name}"
                )
                self.debug_print(f"✓ Added {added_count} verses to subject '{subject_name}'")

                # Refresh Window 4 if it's showing this subject
                if (self.subject_manager.verse_manager and
                    self.subject_manager.verse_manager.current_subject == subject_name):
                    self.subject_manager.verse_manager.load_subject_verses()
            else:
                self.set_message(
                    f"ℹ️ Verses already exist in subject: {subject_name}"
                )

        except Exception as e:
            self.set_message(f"❌ Error sending verses: {str(e)}")
            self.debug_print(f"Error in on_send_to_subject: {e}")
            import traceback
            traceback.print_exc()

def main():
    app = QApplication(sys.argv)
    window = BibleSearchProgram()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()