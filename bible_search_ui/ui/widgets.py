"""
Custom PyQt6 widgets for Bible Search application.

This module contains reusable UI components for displaying and managing Bible verses:
- VerseItemWidget: Individual verse display with checkbox selection
- VerseListWidget: Scrollable container for multiple verses, with a
  selection bar (Copy / Export / Acquire / Select All / Clear All) that
  appears whenever any box in that window is checked
- SectionWidget: Titled frame container for organizing UI sections

Author: Andrew Hopkins
"""

import re  # Used by VerseItemWidget.get_clean_text() to remove highlight markers

from PyQt6.QtWidgets import (QWidget, QLabel, QCheckBox, QVBoxLayout,
                             QHBoxLayout, QScrollArea, QFrame, QSizePolicy,
                             QListWidget, QListWidgetItem, QPushButton)
from PyQt6.QtCore import Qt, pyqtSignal, QSize
from PyQt6.QtGui import QFont, QFontMetrics


class VerseItemWidget(QWidget):
    """
    Individual verse display with checkbox and formatted text.
    
    Displays a single Bible verse in a consistent format with:
    - Checkbox for selection
    - Translation abbreviation (e.g., KJV, NIV)
    - Book abbreviation (e.g., Gen, Mat)
    - Chapter and verse numbers
    - Full verse text with word wrapping
    
    Signals:
        selection_changed(str, bool): Emitted when checkbox state changes
            Args:
                verse_id (str): Unique identifier for this verse
                is_selected (bool): New selection state
                
        verse_clicked(str): Emitted when verse is clicked for navigation
            Args:
                verse_id (str): Unique identifier for this verse
    
    Example:
        >>> verse = VerseItemWidget(
        ...     verse_id="search_1",
        ...     translation="KJV",
        ...     book_abbrev="Gen",
        ...     chapter=1,
        ...     verse_number=1,
        ...     text="In the beginning God created the heaven and the earth."
        ... )
        >>> verse.selection_changed.connect(on_selection_changed)
    """
    
    selection_changed = pyqtSignal(str, bool)  # verse_id, is_selected
    verse_clicked = pyqtSignal(str)  # verse_id for navigation
    # Emitted when the widget's height changes because its comparison
    # lines were added, opened or closed, so the list can resize the row.
    size_changed = pyqtSignal(str)  # verse_id

    def __init__(self, verse_id, translation, book_abbrev, chapter, verse_number,
                 text, window_id=None, highlight_terms=None, parent=None):
        """
        Initialize a verse display widget.

        Args:
            verse_id (str): Unique identifier for this verse
            translation (str): Bible translation abbreviation (e.g., "KJV")
            book_abbrev (str): Book abbreviation (e.g., "Gen", "Mat")
            chapter (int): Chapter number
            verse_number (int): Verse number within the chapter
            text (str): Full verse text to display
            window_id (str, optional): ID of the parent window (e.g., "search", "reading")
            highlight_terms (list, optional): List of terms to highlight in the verse text
            parent (QWidget, optional): Parent widget
        """
        super().__init__(parent)
        self.verse_id = verse_id
        self.translation = translation
        self.book_abbrev = book_abbrev
        self.chapter = chapter
        self.verse_number = verse_number
        self.text = text
        self.window_id = window_id  # Store which window this verse belongs to
        self.highlight_terms = highlight_terms or []  # Terms to highlight
        self.is_highlighted = False  # Track if this verse is highlighted for navigation

        # Translation comparison shown under the verse (Compare search).
        # compare_label is only created when set_comparison() is called.
        self.compare_label = None
        self.compare_summary_html = ""   # the one-line summary
        self.compare_detail_html = ""    # the full list of differences
        self.compare_hidden_count = 0    # phrases the summary leaves out
        self.compare_expanded = False    # True while the full list is open

        self.setup_ui()
        self.setup_styling()
        
    def setup_ui(self):
        """
        Create the widget layout with checkbox, reference, and text.
        
        Layout structure:
        - Checkbox (20px fixed width)
        - Reference label (110px fixed width)
        - Verse text (expandable with word wrap)
        """
        layout = QHBoxLayout(self)
        layout.setContentsMargins(3, 0, 3, 0)  # No top/bottom margins
        layout.setSpacing(5)  # Minimal spacing between checkbox and text
        
        # Checkbox (fixed width for alignment) - very small with checkmark
        self.checkbox = QCheckBox()
        self.checkbox.setFixedWidth(16)  # Even smaller
        # Very small checkbox with visible checkmark (cross-platform compatible)
        # Using solid fill with contrasting border for maximum compatibility
        self.checkbox.setStyleSheet("""
            QCheckBox {
                background-color: transparent;
                spacing: 0px;
            }
            QCheckBox::indicator {
                width: 13px;
                height: 13px;
                border: 1px solid #999;
                border-radius: 2px;
                background-color: white;
            }
            QCheckBox::indicator:checked {
                border: 2px solid #2196F3;
                background-color: #2196F3;
            }
            QCheckBox::indicator:hover {
                border: 1px solid #666;
            }
        """)
        self.checkbox.stateChanged.connect(self.on_checkbox_changed)
        layout.addWidget(self.checkbox, alignment=Qt.AlignmentFlag.AlignTop)

        # Combined reference and text as a single label with word wrap and hanging indent
        ref_text = f"{self.translation} {self.book_abbrev} {self.chapter}:{self.verse_number}"

        # Calculate reference width for hanging indent
        temp_font = QFont("IBM Plex Mono", 9)
        font_metrics = QFontMetrics(temp_font)
        ref_width = font_metrics.horizontalAdvance(ref_text + " - ")
        self.ref_width = ref_width  # Store for later updates

        # Apply highlighting if terms are provided
        verse_text = self.text
        if self.highlight_terms:
            verse_text = self.apply_highlighting(verse_text)
            # Use HTML formatting - escape the reference too
            import html
            ref_text_escaped = html.escape(ref_text)
            combined_text = f"<span style='color: #333;'>{ref_text_escaped} - </span>{verse_text}"
            self.text_label = QLabel(combined_text)
            self.text_label.setTextFormat(Qt.TextFormat.RichText)
            # Ensure text interaction is disabled so mouse events pass through to widget
            self.text_label.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        else:
            # Simple plain text display without highlighting
            combined_text = f"{ref_text} - {verse_text}"
            self.text_label = QLabel(combined_text)

        self.text_label.setWordWrap(True)
        self.text_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)

        # The verse text sits in a column of its own, so the translation
        # comparison (see set_comparison) can be added underneath it.
        self.text_column = QVBoxLayout()
        self.text_column.setContentsMargins(0, 0, 0, 0)
        self.text_column.setSpacing(0)
        self.text_column.addWidget(self.text_label)
        layout.addLayout(self.text_column, stretch=1)

        # Keep reference_label as attribute for compatibility (points to same label)
        self.reference_label = self.text_label
        self.reference_text = ref_text
        
        # Make the entire widget clickable for navigation
        self.mousePressEvent = self.on_verse_clicked

        # Set height for proper scrolling - minimal
        self.setMinimumHeight(18)  # Minimal height

    def apply_highlighting(self, text):
        """
        Apply HTML highlighting to search terms in verse text.
        Supports both individual words and multi-word phrases.
        Also supports two-color highlighting for wildcard variations.

        Args:
            text (str): The verse text to highlight (may contain bracket notation)

        Returns:
            str: HTML-formatted text with highlighted search terms
        """
        import re
        import html

        # Escape HTML characters first
        text = html.escape(text)

        # Convert bracket notation to HTML highlighting
        # [word] = green (base match)
        # ]{variation} = blue (wildcard variation)
        # Pattern: [base]{variation} or just [word]

        # Replace [base]{variation} with two-color HTML
        text = re.sub(
            r'\[([^\]]+)\]\{([^\}]+)\}',
            r'<span style="background-color: #90EE90; color: #006400; font-weight: bold;">\1</span><span style="background-color: #ADD8E6; color: #00008B; font-weight: bold;">\2</span>',
            text
        )

        # Replace remaining [word] with single-color HTML (green)
        text = re.sub(
            r'\[([^\]]+)\]',
            r'<span style="background-color: #90EE90; color: #006400; font-weight: bold;">\1</span>',
            text
        )

        # Bracket notation from bible_search.py handles all highlighting
        # No additional pattern-based highlighting needed
        return text

    def setup_styling(self):
        """
        Apply styling to the verse item.
        
        Styles include:
        - White background with gray bottom border
        - Hover effect (light gray background)
        - Font sizes and colors for reference and text
        """
        self.setStyleSheet("""
            VerseItemWidget {
                background-color: white;
                border: none;
                padding: 0px;
                margin: 0px;
            }
            VerseItemWidget:hover {
                background-color: #f5f5f5;
            }
            QLabel {
                background-color: white;
                color: #333;
                padding: 0px;
                margin: 0px;
            }
            QLabel:hover {
                background-color: #f5f5f5;
            }
        """)
        
        # Style the combined text label
        font = QFont("IBM Plex Mono")
        font.setBold(False)

        # Try to get font size from main window, default to 9 if not found
        font_size = 9.0
        current = self.parent()
        while current and font_size == 9.0:
            if hasattr(current, 'main_window') and current.main_window:
                if hasattr(current.main_window, 'verse_font_sizes') and hasattr(current.main_window, 'verse_font_size'):
                    font_size = current.main_window.verse_font_sizes[current.main_window.verse_font_size]
                    break
            current = current.parent() if hasattr(current, 'parent') else None

        font.setPointSizeF(font_size)
        self.text_label.setFont(font)

        # Only update text if NOT using highlighting (to preserve HTML)
        if not self.highlight_terms:
            # Recalculate hanging indent for the current font size
            # Update text with plain text (no HTML)
            combined_text = f"{self.reference_text} - {self.text}"
            self.text_label.setText(combined_text)

        # Remove line-height to prevent blank lines after multi-line verses
        self.text_label.setStyleSheet("""
            QLabel {
                color: black;
                padding: 0px;
                margin: 0px;
            }
        """)

    def sizeHint(self):
        """Return recommended size for this widget using Qt's actual text measurement"""
        from PyQt6.QtCore import QSize

        # Try to get the actual width from the list widget (dynamic width detection)
        actual_width = 600  # Fallback default

        # Walk up the widget tree to find the list widget
        parent = self.parent()
        while parent:
            if hasattr(parent, 'viewport'):
                # Found the list widget - get its actual viewport width
                actual_width = parent.viewport().width()
                break
            parent = parent.parent() if hasattr(parent, 'parent') else None

        # Calculate the width the verse text really has to wrap in:
        # the viewport width less the checkbox (16px), the spacing (5px)
        # and the left and right margins (3+3px), plus 3px that the grey
        # "clicked verse" border takes when a row is highlighted.
        #
        # The viewport width already leaves out the scroll bar. An extra
        # 20px used to be taken off here for the scroll bar a second
        # time, which made the text seem narrower than it is. A verse
        # whose last line only just fitted was then given room for one
        # line more than it needed, and that showed as a blank line
        # under the verse.
        text_width = actual_width - 16 - 5 - 3 - 3 - 3
        text_width = max(text_width, 400)  # Ensure reasonable minimum

        # Get actual wrapped text height from QLabel's heightForWidth
        text_height = self.text_label.heightForWidth(text_width)

        # No padding, no margins - use exact text height
        total_height = text_height if text_height > 0 else 18

        # Reasonable bounds: minimum 18px, maximum 150px
        total_height = max(18, min(total_height, 150))

        # Add the height of the comparison lines when they are showing.
        # They have no upper limit, because an opened comparison can run
        # to many lines.
        if self.compare_label is not None:
            compare_height = self.compare_label.heightForWidth(text_width)
            if compare_height > 0:
                total_height += compare_height + 3   # 3px gap below

        return QSize(actual_width, total_height)

    def minimumSizeHint(self):
        """Return minimum size for this widget - very compact"""
        from PyQt6.QtCore import QSize
        return QSize(200, 18)  # Very compact minimal height

    def apply_current_style(self):
        """
        Apply the appropriate style based on current state (highlighted, checked, or normal).

        Priority order:
        1. Gray highlight (if is_highlighted is True)
        2. Blue selection (if checkbox is checked)
        3. Normal white background
        """
        if self.is_highlighted:
            # Gray highlight for navigation
            print(f"  🎨 Applying GRAY to {self.verse_id}")

            self.setStyleSheet("""
                VerseItemWidget {
                    background-color: #e0e0e0;
                    border-bottom: 1px solid #b0b0b0;
                    border-left: 3px solid #808080;
                    padding: 0px;
                }
                VerseItemWidget:hover {
                    background-color: #e0e0e0;
                }
                QLabel {
                    background-color: #e0e0e0;
                    color: #333;
                }
            """)
        elif self.checkbox.isChecked():
            # Blue selection for checked verses
            print(f"  🎨 Applying BLUE to {self.verse_id}")
            self.setStyleSheet("""
                VerseItemWidget {
                    background-color: #e6f3ff;
                    border-bottom: 1px solid #b3d9ff;
                    border-left: 3px solid #0078d4;
                    padding: 0px;
                }
                VerseItemWidget:hover {
                    background-color: #e6f3ff;
                }
                QLabel {
                    background-color: #e6f3ff;
                    color: #333;
                }
            """)
        else:
            # Normal white background
            print(f"  🎨 Applying WHITE to {self.verse_id}")
            self.setup_styling()

    # ------------------------------------------------------------------
    # Translation comparison (Compare search)
    # ------------------------------------------------------------------

    def set_comparison(self, summary_html, detail_html, hidden_count=0):
        """
        Show how other translations word this verse, under the verse text.

        The summary line is always visible. A small link at its end opens
        the full list in place and closes it again; no extra window is used.

        Args:
            summary_html (str): One line with the most widely shared
                differences (from ComparisonFormatter.summary_html).
            detail_html (str): The full list of differences with the
                translation codes (ComparisonFormatter.detail_html).
                Empty when there is nothing more to show.
            hidden_count (int): How many differing phrases the summary
                line leaves out; shown in the link as "+ 4 more".
        """
        self.compare_summary_html = summary_html
        self.compare_detail_html = detail_html
        self.compare_hidden_count = hidden_count
        self.compare_expanded = False

        if self.compare_label is None:
            self.compare_label = QLabel()
            self.compare_label.setTextFormat(Qt.TextFormat.RichText)
            self.compare_label.setWordWrap(True)
            self.compare_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
            # Let the "more" link be clicked. Clicks elsewhere on these
            # lines do nothing (they do not navigate like the verse text).
            self.compare_label.setTextInteractionFlags(
                Qt.TextInteractionFlag.LinksAccessibleByMouse)
            self.compare_label.linkActivated.connect(self.on_compare_link_clicked)
            # Indented and on a faint tint so it reads as a note on the verse
            self.compare_label.setStyleSheet("""
                QLabel {
                    color: #333;
                    background-color: #f7f9fc;
                    border-left: 2px solid #c5d5ea;
                    padding: 1px 4px 2px 6px;
                    margin: 0px 0px 0px 18px;
                }
            """)
            self.text_column.addWidget(self.compare_label)

        self.update_comparison_font()
        self.refresh_comparison_text()

    def update_comparison_font(self):
        """
        Give the comparison lines the verse font, one point smaller.

        Called when the comparison is first shown and again whenever the
        verse font size is changed in Settings.
        """
        if self.compare_label is None:
            return
        font = QFont(self.text_label.font())
        font.setPointSizeF(max(7.0, font.pointSizeF() - 1.0))
        self.compare_label.setFont(font)

    def refresh_comparison_text(self):
        """
        Put the summary, or the summary plus the full list, into the
        comparison label, with the link that switches between the two.
        """
        if self.compare_label is None:
            return

        link_style = "color: #0066cc; text-decoration: none;"
        if not self.compare_detail_html:
            # Nothing more to open (for example "all read the same")
            text = self.compare_summary_html
        elif self.compare_expanded:
            text = (f'{self.compare_detail_html}<br>'
                    f'<a href="toggle" style="{link_style}">[show less]</a>')
        else:
            if self.compare_hidden_count > 0:
                link_text = f"[+ {self.compare_hidden_count} more]"
            else:
                link_text = "[details]"
            text = (f'{self.compare_summary_html} &nbsp; '
                    f'<a href="toggle" style="{link_style}">{link_text}</a>')

        self.compare_label.setText(text)
        # The row is now taller or shorter: let the list know
        self.size_changed.emit(self.verse_id)

    def on_compare_link_clicked(self, link):
        """Open or close the full list of differences for this verse."""
        self.compare_expanded = not self.compare_expanded
        self.refresh_comparison_text()

    def on_checkbox_changed(self, state):
        """
        Handle checkbox state change and emit selection_changed signal.

        Args:
            state (int): Qt.CheckState value (Checked or Unchecked)

        Side Effects:
            - Emits selection_changed signal
            - Updates visual styling to show selection
        """
        is_selected = state == Qt.CheckState.Checked.value
        self.selection_changed.emit(self.verse_id, is_selected)

        # Update visual feedback based on all states
        self.apply_current_style()
            
    def on_verse_clicked(self, event):
        """
        Handle verse click for navigation and selection.

        Args:
            event (QMouseEvent): Mouse press event

        Side Effects:
            - Activates the parent window
            - Emits verse_clicked signal for navigation
        """
        # First, try to activate this window by finding the VerseListWidget parent
        # Climb up the widget tree until we find a widget with 'window_id' attribute
        current = self.parent()
        depth = 0
        max_depth = 10  # Safety limit
        main_window_ref = None

        while current and depth < max_depth:
            depth += 1
            if hasattr(current, 'window_id') and hasattr(current, 'main_window'):
                # Found the VerseListWidget!
                main_window_ref = current.main_window
                window_id = current.window_id

                # (The old "selection lock" that blocked navigation while
                # boxes were checked is gone. The selection bar at the
                # bottom of the window is the reminder now, so clicking a
                # verse always navigates.)
                print(f"🖱️  Verse clicked in '{window_id}' → Activating window (depth: {depth})")
                main_window_ref.set_active_window(window_id)
                current.setFocus()  # Also set focus for Ctrl+A
                break
            current = current.parent()

        if depth >= max_depth:
            print(f"⚠️  Could not find VerseListWidget parent for {self.verse_id}")

        # Then emit the navigation signal
        self.verse_clicked.emit(self.verse_id)
        
    def set_selected(self, selected):
        """
        Set checkbox state programmatically.
        
        Args:
            selected (bool): True to check the checkbox, False to uncheck
        """
        self.checkbox.setChecked(selected)
        
    def is_selected(self):
        """
        Return current selection state.
        
        Returns:
            bool: True if checkbox is checked, False otherwise
        """
        return self.checkbox.isChecked()
        
    def get_verse_reference(self, include_translation=True):
        """
        Return formatted verse reference.

        Args:
            include_translation (bool): When True (default) the 3-letter
                translation code is included at the front of the
                reference. When False the code is left off — used by the
                "Include translation code" setting so copied/exported
                verses can read simply "Gen 1:1".

        Returns:
            str: Formatted reference (e.g., "KJV Gen 1:1" or "Gen 1:1")
        """
        if include_translation:
            return f"{self.translation} {self.book_abbrev} {self.chapter}:{self.verse_number}"
        return f"{self.book_abbrev} {self.chapter}:{self.verse_number}"

    def get_clean_text(self):
        """
        Return the verse text with all search highlight markers removed.

        The search module marks matches inside the stored verse text:
            [word]          = a plain match (shown green)
            [base]{ending}  = a wildcard match (base green, ending blue)
        These markers are only meant for the on-screen display. Anything
        that leaves the program (Copy to clipboard, Export, Print) should
        use this method so the result is plain verse text.

        The patterns below mirror the ones used in apply_highlighting(),
        so the text produced here always matches what the user sees.

        Examples:
            "For God so [lov]{ed} the world"  ->  "For God so loved the world"
            "and [love] one another"          ->  "and love one another"

        Returns:
            str: Plain verse text with no highlight markers
        """
        text = self.text

        # Step 1: [base]{variation} -> basevariation (two-color wildcard match)
        text = re.sub(r'\[([^\]]+)\]\{([^\}]+)\}', r'\1\2', text)

        # Step 2: [word] -> word (single-color match)
        text = re.sub(r'\[([^\]]+)\]', r'\1', text)

        return text

    def highlight_search_terms(self, search_terms):
        """
        Highlight search terms in the verse text.
        
        Args:
            search_terms (list): List of terms to highlight
            
        Note:
            In a full implementation, this would use HTML or rich text formatting.
            Currently implements simple text replacement.
        """
        if not search_terms:
            return

        text = self.text
        for term in search_terms:
            # Simple highlighting - in full implementation would use HTML or rich text
            text = text.replace(term, f"<b><u>{term}</u></b>")

        self.text_label.setText(text)

    def set_highlighted(self, highlighted):
        """
        Highlight this verse as the navigation target.

        Args:
            highlighted (bool): True to highlight, False to remove highlighting

        Side Effects:
            - Changes background color and border
            - Provides visual feedback for current navigation position
        """
        from PyQt6.QtGui import QPalette, QColor

        if highlighted:
            # Use palette for more reliable background color - blue tint
            self.setAutoFillBackground(True)
            palette = self.palette()
            palette.setColor(QPalette.ColorRole.Window, QColor(214, 233, 255))  # #D6E9FF blue tint
            self.setPalette(palette)

            # Add border styling - blue borders
            self.setStyleSheet("""
                VerseItemWidget {
                    border-bottom: 1px solid #A0C8FF;
                    border-left: 3px solid #4A90E2;
                    padding: 1px;
                    margin: 0px;
                }
            """)
        else:
            self.setAutoFillBackground(False)
            self.setup_styling()


class VerseListWidget(QWidget):
    """
    Container widget for managing multiple verse items using QListWidget.

    Provides a high-performance scrollable list of VerseItemWidget instances with:
    - Automatic selection tracking
    - Batch operations (select all, select none)
    - Active/inactive visual states
    - Scroll-to-verse functionality
    - Optimized scrolling performance with QListWidget
    - A selection bar that appears at the bottom of the window whenever
      one or more boxes are checked, holding every action that applies
      to checked verses (Copy, Export, Acquire, Select All, Clear All)

    Signals:
        selection_changed(): Emitted when any verse selection changes
        verse_navigation_requested(str): Emitted when navigation to a verse is requested
            Args:
                verse_id (str): Verse to navigate to
        copy_requested(str): Copy button on the selection bar was clicked
        export_requested(str): Export button on the selection bar was clicked
        acquire_requested(str): Acquire button on the selection bar was clicked
            Args (all three):
                window_id (str): Which window the bar belongs to

    Example:
        >>> verse_list = VerseListWidget("search")
        >>> verse_list.add_verse("v1", "KJV", "Gen", 1, 1, "In the beginning...")
        >>> verse_list.selection_changed.connect(on_selection_changed)
    """

    selection_changed = pyqtSignal()  # Emitted when selection changes
    verse_navigation_requested = pyqtSignal(str)  # verse_id for navigation

    # Selection bar buttons. Each signal carries this window's window_id so
    # the main window knows which window's checked verses to act on.
    copy_requested = pyqtSignal(str)
    export_requested = pyqtSignal(str)
    acquire_requested = pyqtSignal(str)

    def __init__(self, window_id, parent=None):
        """
        Initialize the verse list container.

        Args:
            window_id (str): Identifier for this window (e.g., "search", "reading", "subject")
            parent (QWidget, optional): Parent widget
        """
        super().__init__(parent)
        self.window_id = window_id
        self.verse_items = {}  # verse_id -> (QListWidgetItem, VerseItemWidget)
        self.selected_verses = set()  # Set of selected verse_ids
        self.currently_highlighted_verse = None  # Track clicked verse for gray highlighting

        # True while select_all() / select_none() is ticking many boxes at
        # once. It lets us update the screen ONE time at the end instead
        # of once per verse.
        self._bulk_change = False

        self.setup_ui()

        # Enable keyboard focus to receive key events
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        # CRITICAL: Allow this widget to expand to fill available space
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )

    def setup_ui(self):
        """
        Create the list widget layout.

        Structure:
        - Main layout contains QListWidget wrapped in a beveled frame
        - Each list item contains a VerseItemWidget
        """
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Flat frame for the list (v1.1.6). The QListWidget draws its own
        # 2px grey or 3px blue border to show which window is active, so the
        # frame itself needs no thickness.
        list_frame = QFrame()
        list_frame.setFrameShape(QFrame.Shape.NoFrame)
        list_frame.setLineWidth(0)
        list_frame.setMidLineWidth(0)

        frame_layout = QVBoxLayout(list_frame)
        frame_layout.setContentsMargins(0, 0, 0, 0)
        frame_layout.setSpacing(0)

        # Create QListWidget for optimized scrolling
        self.list_widget = QListWidget()
        self.list_widget.setSpacing(1)  # 1px spacing between verses for readability
        self.list_widget.setUniformItemSizes(False)  # Dynamic heights for proper wrapping
        self.list_widget.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.list_widget.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.list_widget.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # Pass focus to parent

        # Enable smooth pixel-based scrolling
        self.list_widget.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)

        # CRITICAL: Set size policy to allow expansion
        self.list_widget.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )

        # Install event filter to activate window when clicking anywhere in list
        self.list_widget.viewport().installEventFilter(self)

        # Also install event filter on the list widget itself
        self.list_widget.installEventFilter(self)

        # Install event filter on the frame to catch clicks on frame borders
        list_frame.installEventFilter(self)

        # Add list to frame, then frame to main layout
        frame_layout.addWidget(self.list_widget)
        main_layout.addWidget(list_frame)

        # Selection bar: sits UNDER the list and is hidden until a box is
        # checked. It is placed at the bottom on purpose: showing it there
        # shrinks the list from the bottom edge, so the verses (and the
        # check box under the mouse) do not jump when the bar appears.
        self.selection_bar = self.create_selection_bar()
        main_layout.addWidget(self.selection_bar)

        # Styling (no border needed since frame provides it)
        self.setStyleSheet("""
            VerseListWidget {
                background-color: white;
            }
            VerseListWidget:focus {
                border: 2px solid #0078d4;
            }
            QListWidget {
                border: none;
                background-color: white;
            }
            QListWidget::item {
                border: none;
                padding: 0px;
                margin: 0px;
            }
        """)

    def create_selection_bar(self):
        """
        Build the selection bar shown while any box in this window is checked.

        Layout (left to right):
            "3 verses checked. When finished, choose:"
            [Copy] [Export] [Acquire] [Select All] [Clear All]

        Everything that can be done with checked verses lives here, so the
        user never has to look elsewhere. Copy, Export and Acquire only
        emit a signal; the main window does the real work and then
        unchecks this window's boxes, which hides the bar again.

        The Acquire button is left out of the Subject window (Window 4),
        because those verses already belong to a subject.

        Returns:
            QFrame: The finished bar (hidden until a box is checked)
        """
        bar = QFrame()
        bar.setObjectName("selectionBar")
        # Soft yellow background so the bar is noticed without blinking
        bar.setStyleSheet("""
            QFrame#selectionBar {
                background-color: #fff8d6;
                border: 1px solid #e0c060;
                border-radius: 2px;
            }
            QLabel {
                font-size: 10px;
                color: #333;
                background-color: transparent;
            }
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
        """)

        bar_layout = QHBoxLayout(bar)
        bar_layout.setContentsMargins(6, 2, 6, 2)
        bar_layout.setSpacing(5)

        # Count and instruction text, e.g. "3 verses checked. When finished, choose:"
        self.selection_bar_label = QLabel("")
        bar_layout.addWidget(self.selection_bar_label)

        # The three "finish" buttons are green: clicking one of them does
        # the job and unchecks the boxes.
        action_style = """
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: 1px solid #45a049;
                border-radius: 3px;
                padding: 2px 8px;
                font-size: 10px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #45a049;
                border: 1px solid #3d8b40;
            }
        """

        self.bar_copy_btn = QPushButton("Copy")
        self.bar_copy_btn.setToolTip("Copy the checked verses to the clipboard, then uncheck them")
        self.bar_copy_btn.setStyleSheet(action_style)
        self.bar_copy_btn.clicked.connect(lambda: self.copy_requested.emit(self.window_id))
        bar_layout.addWidget(self.bar_copy_btn)

        self.bar_export_btn = QPushButton("Export")
        self.bar_export_btn.setToolTip("Export the checked verses to a file or printer, then uncheck them")
        self.bar_export_btn.setStyleSheet(action_style)
        self.bar_export_btn.clicked.connect(lambda: self.export_requested.emit(self.window_id))
        bar_layout.addWidget(self.bar_export_btn)

        # Acquire is only for Windows 2 and 3 (see docstring)
        self.bar_acquire_btn = None
        if self.window_id != 'subject':
            self.bar_acquire_btn = QPushButton("Acquire")
            self.bar_acquire_btn.setToolTip(
                "Add the checked verses to the subject chosen in Window 3 or 4, then uncheck them")
            self.bar_acquire_btn.setStyleSheet(action_style)
            self.bar_acquire_btn.clicked.connect(lambda: self.acquire_requested.emit(self.window_id))
            bar_layout.addWidget(self.bar_acquire_btn)

        # Push the two selection helpers to the right-hand side
        bar_layout.addStretch()

        self.bar_select_all_btn = QPushButton("Select All")
        self.bar_select_all_btn.setToolTip("Check every verse in this window (Ctrl+A)")
        self.bar_select_all_btn.clicked.connect(self.select_all)
        bar_layout.addWidget(self.bar_select_all_btn)

        self.bar_clear_all_btn = QPushButton("Clear All")
        self.bar_clear_all_btn.setToolTip("Uncheck every verse in this window (Ctrl+D)")
        self.bar_clear_all_btn.clicked.connect(self.select_none)
        bar_layout.addWidget(self.bar_clear_all_btn)

        # Buttons must not take keyboard focus, or Ctrl+A / Ctrl+D would
        # stop working in the verse list after a button is clicked.
        for button in bar.findChildren(QPushButton):
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        bar.setVisible(False)  # Nothing is checked yet
        return bar

    def update_selection_bar(self):
        """
        Show or hide the selection bar and refresh its verse count.

        Called every time the set of checked verses changes. The bar is
        visible exactly when at least one box in this window is checked.
        """
        count = len(self.selected_verses)
        if count > 0:
            noun = "verse" if count == 1 else "verses"
            self.selection_bar_label.setText(
                f"{count} {noun} checked. When finished, choose:")
        self.selection_bar.setVisible(count > 0)

    def add_verse(self, verse_id, translation, book_abbrev, chapter, verse_number, text, highlight_terms=None):
        """
        Add a verse to the list.

        Args:
            verse_id (str): Unique identifier for the verse
            translation (str): Bible translation abbreviation
            book_abbrev (str): Book abbreviation
            chapter (int): Chapter number
            verse_number (int): Verse number
            text (str): Full verse text
            highlight_terms (list, optional): List of terms to highlight in the verse text

        Note:
            If verse_id already exists, the verse is not added again
        """
        if verse_id in self.verse_items:
            return  # Verse already exists

        # Create QListWidgetItem
        item = QListWidgetItem(self.list_widget)
        item.setData(Qt.ItemDataRole.UserRole, verse_id)

        # Create VerseItemWidget
        verse_widget = VerseItemWidget(
            verse_id, translation, book_abbrev, chapter,
            verse_number, text, window_id=self.window_id,
            highlight_terms=highlight_terms, parent=None
        )
        verse_widget.selection_changed.connect(self.on_verse_selection_changed)
        verse_widget.verse_clicked.connect(self.on_verse_clicked)
        verse_widget.size_changed.connect(self.on_verse_size_changed)

        # Set the widget for this item
        item.setSizeHint(verse_widget.sizeHint())
        self.list_widget.setItemWidget(item, verse_widget)

        # Store both item and widget
        self.verse_items[verse_id] = (item, verse_widget)

        # Apply current font size from main window if available
        if hasattr(self, 'main_window') and self.main_window:
            verse_size = self.main_window.verse_font_sizes[self.main_window.verse_font_size]
            font = QFont("IBM Plex Mono")
            font.setBold(False)
            font.setPointSizeF(verse_size)  # Use setPointSizeF for fractional sizes
            verse_widget.text_label.setFont(font)

    def on_verse_selection_changed(self, verse_id, is_selected):
        """
        Handle individual verse selection change.

        Args:
            verse_id (str): Verse that changed selection
            is_selected (bool): New selection state

        Side Effects:
            - Updates selected_verses set
            - Shows/hides the selection bar and updates its count
            - Emits selection_changed signal
            - Makes this window active in main window
        """
        if is_selected:
            self.selected_verses.add(verse_id)
        else:
            self.selected_verses.discard(verse_id)

        # During Select All / Clear All every box reports in one by one.
        # We only record the change here; select_all() / select_none()
        # refresh the screen once when they have finished.
        if self._bulk_change:
            return

        # Show, hide or re-count the selection bar for this window
        self.update_selection_bar()

        self.selection_changed.emit()

        # Make this window active when a checkbox is clicked
        if hasattr(self, 'main_window'):
            self.main_window.set_active_window(self.window_id)
            # Directly call button update to ensure it triggers
            self.main_window.update_acquire_button_state()

    def on_verse_clicked(self, verse_id):
        """
        Handle verse click for navigation.

        Args:
            verse_id (str): Verse that was clicked

        Side Effects:
            - Makes this window active
            - Updates acquire button state
            - Emits verse_navigation_requested signal
        """
        if hasattr(self, 'main_window'):
            # Make this window active when a verse is clicked
            self.main_window.set_active_window(self.window_id)
            # Update button state
            self.main_window.update_acquire_button_state()

        # Emit navigation signal (no checkbox toggling - user must click checkbox directly)
        self.verse_navigation_requested.emit(verse_id)

        # Highlight this verse in gray
        self.set_highlighted_verse(verse_id)

    def set_highlighted_verse(self, verse_id):
        """
        Highlight a verse with gray background when clicked.

        Args:
            verse_id (str): Verse to highlight (or None to clear highlight)
        """
        # Clear ALL previous highlights across ALL windows (including old blue highlights)
        if hasattr(self, 'main_window') and self.main_window:
            # Clear highlights in all verse list windows
            for window_name in ['search', 'reading', 'subject']:
                if window_name in self.main_window.verse_lists:
                    verse_list = self.main_window.verse_lists[window_name]
                    # Clear the currently_highlighted_verse tracking
                    if verse_list.currently_highlighted_verse and verse_list.currently_highlighted_verse in verse_list.verse_items:
                        item, verse_widget = verse_list.verse_items[verse_list.currently_highlighted_verse]
                        verse_widget.is_highlighted = False
                        verse_widget.apply_current_style()
                        verse_list.currently_highlighted_verse = None

                    # Also clear old-style blue highlighting (from Window 2 clicks)
                    from PyQt6.QtGui import QColor, QBrush
                    for vid, (list_item, vw) in verse_list.verse_items.items():
                        vw.set_highlighted(False)
                        list_item.setBackground(QBrush(QColor(255, 255, 255)))  # White

        # Set new highlight
        self.currently_highlighted_verse = verse_id
        if verse_id and verse_id in self.verse_items:
            item, verse_widget = self.verse_items[verse_id]
            verse_widget.is_highlighted = True
            verse_widget.apply_current_style()

            # ALSO set background on the QListWidgetItem for more reliable highlighting
            from PyQt6.QtGui import QColor, QBrush
            item.setBackground(QBrush(QColor(224, 224, 224)))  # Gray: #e0e0e0

    def clear_verses(self):
        """
        Remove all verses from the list.

        Side Effects:
            - Removes all verse widgets
            - Clears verse_items dictionary
            - Clears selected_verses set
            - Clears highlighted verse
            - Emits selection_changed signal
        """
        self.list_widget.clear()
        self.verse_items.clear()
        self.selected_verses.clear()
        self.currently_highlighted_verse = None
        # The checked verses went away with the list, so hide the bar
        self.update_selection_bar()
        self.selection_changed.emit()

    def get_selected_verses(self):
        """
        Return list of selected verse IDs in display (top-to-bottom) order.

        The checked verses are tracked internally in a Python set
        (self.selected_verses).  A set has no meaningful order, so simply
        doing list(self.selected_verses) returned the verses in arbitrary
        hash order — which is why copied/exported verses used to come out
        scrambled instead of in book/chapter/verse order.

        To fix that, we walk the QListWidget rows from top to bottom and
        collect only the checked verse IDs.  Because verses are always
        displayed in biblical order, the returned list is automatically in
        biblical order too.

        Returns:
            list: List of verse_id strings for all selected verses,
                  ordered exactly as they appear on screen
        """
        ordered_ids = []

        # Walk every row of the list widget in visual (top-to-bottom) order
        for row in range(self.list_widget.count()):
            item = self.list_widget.item(row)
            # Each QListWidgetItem stores its verse_id in the UserRole slot
            verse_id = item.data(Qt.ItemDataRole.UserRole)
            # Keep only the verses whose checkbox is currently checked
            if verse_id in self.selected_verses:
                ordered_ids.append(verse_id)

        return ordered_ids

    def select_all(self):
        """
        Select all verses in the list.

        Side Effects:
            - Checks all verse checkboxes
            - Updates selection state for all verses
            - Refreshes the selection bar once at the end
        """
        self._set_all_selected(True)

    def select_none(self):
        """
        Deselect all verses in the list.

        Side Effects:
            - Unchecks all verse checkboxes
            - Clears selection state for all verses
            - Hides the selection bar
        """
        self._set_all_selected(False)

    def _set_all_selected(self, selected):
        """
        Check or uncheck every box in this window in one go.

        Each box still tells on_verse_selection_changed() about its new
        state, but with _bulk_change set that method only records it. The
        selection bar and the selection_changed signal are then handled a
        single time here, which keeps Select All fast on long lists.

        Args:
            selected (bool): True to check every box, False to uncheck
        """
        self._bulk_change = True
        try:
            for item, verse_widget in self.verse_items.values():
                verse_widget.set_selected(selected)
        finally:
            # Always switch bulk mode off again, even if something failed
            self._bulk_change = False

        # One screen update for the whole batch
        self.update_selection_bar()
        self.selection_changed.emit()
        if hasattr(self, 'main_window') and self.main_window:
            self.main_window.update_acquire_button_state()

    def on_verse_size_changed(self, verse_id):
        """
        Resize one row after its comparison lines were added, opened or
        closed, so the list makes room for them (or takes it back).

        Args:
            verse_id (str): The verse whose height changed
        """
        if verse_id in self.verse_items:
            item, verse_widget = self.verse_items[verse_id]
            item.setSizeHint(verse_widget.sizeHint())

    def set_verse_comparison(self, verse_id, summary_html, detail_html, hidden_count=0):
        """
        Show the translation comparison under one verse of this list.

        Args:
            verse_id (str): The verse to attach the comparison to
            summary_html, detail_html, hidden_count: passed straight to
                VerseItemWidget.set_comparison()
        """
        if verse_id in self.verse_items:
            item, verse_widget = self.verse_items[verse_id]
            verse_widget.set_comparison(summary_html, detail_html, hidden_count)

    def update_item_sizes(self):
        """
        Update size hints for all items to reflect current widget sizes.
        Call this after changing spacing/padding to reflow the layout.
        """
        for item, verse_widget in self.verse_items.values():
            item.setSizeHint(verse_widget.sizeHint())
        # Force the list widget to update its layout
        self.list_widget.update()

    def eventFilter(self, obj, event):
        """
        Event filter to catch mouse clicks anywhere in the window.

        This ensures clicking anywhere (viewport, list, frame, scrollbar)
        will activate this window.

        Args:
            obj: The object that generated the event
            event: The event to filter

        Returns:
            bool: True if event was handled, False to pass it on
        """
        from PyQt6.QtCore import QEvent

        # Handle mouse press events on any of our tracked objects
        if event.type() == QEvent.Type.MouseButtonPress:
            # Make this window active when clicked. (Checked boxes no
            # longer block switching windows.)
            if hasattr(self, 'main_window') and self.main_window:
                obj_name = obj.__class__.__name__
                print(f"🖱️  Clicked in {obj_name} '{self.window_id}' → Activating")
                self.main_window.set_active_window(self.window_id)
                self.setFocus()

        # Always pass the event through for normal processing
        return False

    def mousePressEvent(self, event):
        """
        Handle mouse press events for the verse list.

        Makes this window active when clicked anywhere in it.

        Args:
            event (QMouseEvent): Mouse press event
        """
        # Make this window active when clicked
        if hasattr(self, 'main_window'):
            print(f"🖱️  Clicked in window '{self.window_id}' → Activating")
            self.main_window.set_active_window(self.window_id)
        else:
            print(f"⚠️  Clicked in window '{self.window_id}' but no main_window reference")

        # Set focus to enable Ctrl+A
        self.setFocus()

        # Pass event to parent for normal processing
        super().mousePressEvent(event)

    def resizeEvent(self, event):
        """
        Handle resize events to recalculate verse heights based on new width.

        When the window is resized, text wrapping changes, so we need to
        recalculate the height of each verse item to match the new width.

        Args:
            event (QResizeEvent): The resize event
        """
        super().resizeEvent(event)

        # Update all item sizes to match new width
        if hasattr(self, 'verse_items') and self.verse_items:
            self.update_item_sizes()

    def keyPressEvent(self, event):
        """
        Handle keyboard events for the verse list.

        Supports:
            - Ctrl+A: Select all verses in the list
            - Ctrl+D: Deselect all verses

        Both do the same job as the Select All / Clear All buttons on the
        selection bar.

        Args:
            event (QKeyEvent): The keyboard event
        """
        from PyQt6.QtCore import Qt

        # Check for Ctrl+A (select all)
        if event.key() == Qt.Key.Key_A and event.modifiers() == Qt.KeyboardModifier.ControlModifier:
            self.select_all()
            print(f"📋 Ctrl+A: Selected all {len(self.verse_items)} verses in {self.window_id}")
            event.accept()

        # Check for Ctrl+D (deselect all)
        elif event.key() == Qt.Key.Key_D and event.modifiers() == Qt.KeyboardModifier.ControlModifier:
            self.select_none()
            print(f"📋 Ctrl+D: Deselected all verses in {self.window_id}")

            event.accept()

        else:
            # Pass other key events to parent
            super().keyPressEvent(event)

    def get_verse_count(self):
        """
        Return total number of verses.

        Returns:
            int: Total number of verses in the list
        """
        return len(self.verse_items)

    def get_selected_count(self):
        """
        Return number of selected verses.

        Returns:
            int: Number of currently selected verses
        """
        return len(self.selected_verses)

    def set_active(self, is_active):
        """
        Set visual state for active/inactive window.

        Args:
            is_active (bool): True for active state, False for inactive

        Side Effects:
            - Changes border color and background
            - Enables/disables scrolling for search and reading windows
            - Forces visual update
        """
        if is_active:
            # Use direct property setting instead of CSS
            self.setStyleSheet("")  # Clear any existing styles
            self.list_widget.setStyleSheet("""
                QListWidget {
                    border: 3px solid #0078d4;
                    background-color: white;
                }
                QListWidget::item {
                    border: none;
                    padding: 0px;
                    margin: 0px;
                }
            """)
            # Enable scrolling when active
            self.list_widget.verticalScrollBar().setEnabled(True)
        else:
            self.setStyleSheet("")  # Clear any existing styles
            self.list_widget.setStyleSheet("""
                QListWidget {
                    border: 2px solid #ccc;
                    background-color: white;
                }
                QListWidget::item {
                    border: none;
                    padding: 0px;
                    margin: 0px;
                }
            """)
            # Disable scrolling when inactive (only for search and reading windows)
            if self.window_id in ['search', 'reading']:
                self.list_widget.verticalScrollBar().setEnabled(False)

        # Force update
        self.list_widget.update()
        self.update()

    def scroll_to_verse(self, verse_id):
        """
        Scroll to show a specific verse at the top of the list widget.

        Args:
            verse_id (str): Verse to scroll to

        Side Effects:
            - Adjusts scroll position to show the specified verse
        """
        if verse_id in self.verse_items:
            item, verse_widget = self.verse_items[verse_id]
            self.list_widget.scrollToItem(item, QListWidget.ScrollHint.PositionAtTop)


class SectionWidget(QFrame):
    """
    A section container with title and controls.
    
    Provides a consistent styled frame for major UI sections with:
    - Bold title label
    - Optional controls row (buttons, etc.)
    - Content area
    - Optional settings gear icon
    
    Example:
        >>> controls = create_search_controls()  # Your custom widget
        >>> content = VerseListWidget("search")
        >>> section = SectionWidget("2. Search Results", content, controls)
    """

    def __init__(self, title, content_widget, controls_widget=None,
                 show_settings=False, title_buttons=None, main_window=None,
                 show_translation=False, parent=None):
        """
        Initialize a section container.

        Args:
            title (str): Section title text (e.g., "2. Search Results")
            content_widget (QWidget): Main content widget for this section
            controls_widget (QWidget, optional): Controls to display above content
            show_settings (bool): If True, displays a settings gear icon
            title_buttons (list, optional): List of QPushButton widgets to add to title bar
            main_window (QMainWindow, optional): Reference to main window for settings callback
            show_translation (bool): If True, shows translation name in title row (for Reading Window)
            parent (QWidget, optional): Parent widget
        """
        super().__init__(parent)
        # Flat look (v1.1.6): a single light grey line instead of the old
        # 5 pixel raised bevel, and no outer margin so the frame edges line up
        # with the splitter bars. The active window is still marked by the
        # blue outline on its verse list, so no depth cue is lost.
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setLineWidth(0)
        self.setMidLineWidth(0)
        self.setStyleSheet("""
            SectionWidget {
                background-color: transparent;
                border: 1px solid #c8c8c8;
                border-radius: 2px;
                margin: 0px;
            }
        """)

        # Store references for title click handling
        self.content_widget = content_widget
        self.main_window = main_window
        self.translation_label = None  # Will be created if show_translation is True

        layout = QVBoxLayout(self)
        layout.setContentsMargins(3, 1, 3, 3)  # Thin padding inside the flat frame
        layout.setSpacing(2)

        # Title row with optional buttons
        title_layout = QHBoxLayout()
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(5)

        # Title label - make it clickable to activate the window
        title_label = QLabel(title)
        # Headers are deliberately quiet: 10px, normal weight, medium grey.
        # They turn blue on hover so it is still clear they can be clicked.
        title_label.setStyleSheet("""
            QLabel {
                font-weight: normal;
                font-size: 10px;
                color: #555;
                background-color: transparent;
                padding: 0px;
            }
            QLabel:hover {
                color: #0078d4;
            }
        """)

        # Make title clickable to activate window
        if hasattr(content_widget, 'window_id') and main_window:
            def on_title_click(event):
                window_id = content_widget.window_id
                print(f"🖱️  Title clicked: {title} → Activating window '{window_id}'")
                main_window.set_active_window(window_id)
            title_label.mousePressEvent = on_title_click
        else:
            print(f"⚠️  Title '{title}' not clickable: window_id={hasattr(content_widget, 'window_id')}, main_window={main_window is not None}")

        title_layout.addWidget(title_label)

        # Add translation label if requested (for Reading Window)
        if show_translation:
            self.translation_label = QLabel("")
            self.translation_label.setStyleSheet("""
                QLabel {
                    font-weight: normal;
                    font-size: 10px;
                    color: #555;
                    background-color: transparent;
                    padding: 0px;
                    margin-left: 20px;
                }
            """)
            title_layout.addWidget(self.translation_label)

        title_layout.addStretch()

        # Add custom title buttons if provided
        if title_buttons:
            for button in title_buttons:
                title_layout.addWidget(button)

        # Settings gear icon (only for message window)
        if show_settings and main_window:
            from PyQt6.QtWidgets import QPushButton
            settings_btn = QPushButton("⚙")
            settings_btn.setFixedSize(24, 24)
            settings_btn.setStyleSheet("""
                QPushButton {
                    background-color: white;
                    border: 1px solid #999;
                    border-radius: 3px;
                    font-size: 14px;
                    padding: 0px;
                }
                QPushButton:hover {
                    background-color: #e0e0e0;
                    border: 1px solid #666;
                }
            """)
            settings_btn.clicked.connect(main_window.show_font_settings)
            title_layout.addWidget(settings_btn)

        layout.addLayout(title_layout)

        # Controls (if provided)
        if controls_widget:
            layout.addWidget(controls_widget)

        # Content area
        layout.addWidget(content_widget)
