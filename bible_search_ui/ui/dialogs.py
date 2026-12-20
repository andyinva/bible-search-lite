"""
Dialog windows for Bible Search application.

This module contains popup dialog windows for user settings and configuration:
- TranslationSelectorDialog: Select which Bible translations to search
- FontSettingsDialog: Adjust font sizes for titles and Bible text
- BookSelectorDialog: Check/uncheck individual Bible books to include in searches

Author: Andrew Hopkins
"""

from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QPushButton,
                             QCheckBox, QGridLayout, QGroupBox, QRadioButton,
                             QDialogButtonBox, QScrollArea, QWidget, QLabel, QMessageBox, QLineEdit, QTextEdit)
from PyQt6.QtCore import Qt

# Translation publication dates
TRANSLATION_DATES = {
    'ACV': '',
    'AKJ': '',
    'AND': '1864',
    'ASV': '1901',
    'BBE': '1949',
    'BIS': '1568',
    'BSB': '2016',
    'BST': '1844',
    'COV': '1535',
    'CPD': '2009',
    'DBT': '1890',
    'DRB': '1582-1610',
    'DRC': '1749-52',
    'EDG': '1864',
    'ERV': '1881-85',
    'GEN': '1560',
    'GN2': '1599',
    'HAW': '1795',
    'JPS': '1917',
    'JUB': '2000',
    'KJA': '1611',
    'KJV': '1611',
    'KPC': '1900',
    'LEB': '2012',
    'LIT': '1985',
    'MKJ': '1962',
    'NET': '2005',
    'NHE': '2023',
    'NHJ': '2023',
    'NHM': '2023',
    'NOY': '1869',
    'OEB': '2010',
    'OEC': '2010',
    'RLT': '',
    'RNK': '',
    'ROT': '1902',
    'RWB': '1833',
    'SLT': '1876',
    'TWE': '1904',
    'TYD': '1525',
    'TYN': '1526-30',
    'UKJ': '',
    'WBT': '1833',
    'WEB': '2020',
    'WNT': '1903',
    'WYC': '1382-95',
    'YLT': '1862'
}


class TranslationSelectorDialog(QDialog):
    """
    Dialog for selecting which Bible translations to include in searches.
    
    Displays a grid of checkboxes for all available Bible translations,
    allowing users to select which versions they want to search. Includes
    convenience buttons for selecting all or none.
    
    Features:
    - Grid layout with 2 columns
    - Select All / Select None buttons
    - Validation (prevents empty selection)
    - Returns list of selected translation abbreviations
    
    Example:
        >>> dialog = TranslationSelectorDialog(
        ...     parent=self,
        ...     translations=bible_search.translations,
        ...     selected_translations=["KJV", "NIV"]
        ... )
        >>> if dialog.exec():
        ...     new_selections = dialog.get_selected_translations()
        ...     print(f"User selected: {new_selections}")
    """
    
    def __init__(self, parent, translations, selected_translations):
        """
        Initialize the translation selector dialog.
        
        Args:
            parent (QWidget): Parent window (usually main window)
            translations (list): List of Translation objects with:
                - abbreviation (str): Translation abbreviation (e.g., "KJV")
                - full_name (str): Full translation name (e.g., "King James Version")
            selected_translations (list): List of currently selected abbreviations
                
        Side Effects:
            - Creates modal dialog window
            - Blocks parent window until closed
        """
        super().__init__(parent)
        self.translations = translations
        self.selected_translations = selected_translations
        self.checkboxes = {}
        
        self.setup_ui()
        
    def setup_ui(self):
        """
        Create the dialog user interface.

        Layout structure:
        - Title bar (from QDialog)
        - Select All / Select None buttons (horizontal layout)
        - Translation checkboxes (2-column grid)
        - Divider with "Translations With Old English Wording" label
        - Old English translation checkboxes (2-column grid)
        - OK / Cancel buttons (dialog button box)
        """
        self.setWindowTitle("Select Translations")
        self.setMinimumWidth(400)

        layout = QVBoxLayout(self)

        # Add "Select All" and "Select None" buttons
        select_buttons_layout = QHBoxLayout()
        select_all_btn = QPushButton("Select All")
        select_none_btn = QPushButton("Select None")
        select_buttons_layout.addWidget(select_all_btn)
        select_buttons_layout.addWidget(select_none_btn)
        select_buttons_layout.addStretch()
        layout.addLayout(select_buttons_layout)

        # Define old English translations that should be grouped at bottom
        old_english_abbrevs = {'BIS', 'COV', 'WYC', 'GN2', 'GEN', 'TYD', 'TYN'}

        # Separate translations into two groups
        regular_translations = []
        old_english_translations = []

        for translation in self.translations:
            if translation.abbreviation in old_english_abbrevs:
                old_english_translations.append(translation)
            else:
                regular_translations.append(translation)

        # Sort translations by date (most recent first, then oldest, then no date)
        def get_sort_key(translation):
            """
            Returns a sort key for translations.
            Most recent dates first, oldest last, no dates at the end.
            """
            abbrev = translation.abbreviation
            date = TRANSLATION_DATES.get(abbrev, '')

            if not date:
                # No date - sort to end (use year 0)
                return 0

            # Extract year from date string
            # Handle ranges like "1582-1610" by taking the end year
            if '-' in date:
                parts = date.split('-')
                # Get the last part (end year)
                year_str = parts[-1]
            else:
                year_str = date

            try:
                year = int(year_str)
                # Negate to sort most recent first
                return -year
            except ValueError:
                # If we can't parse it, treat as no date
                return 0

        regular_translations = sorted(regular_translations, key=get_sort_key)
        old_english_translations = sorted(old_english_translations, key=get_sort_key)

        # Create checkboxes for regular translations in a grid
        grid = QGridLayout()
        row = 0
        col = 0
        max_cols = 2

        for translation in regular_translations:
            # Create checkbox with translation name and date
            abbrev = translation.abbreviation
            full_name = translation.full_name
            date = TRANSLATION_DATES.get(abbrev, '')

            # Remove date from full_name if it already contains it (to avoid duplicates)
            # Check if full_name ends with a year in parentheses
            import re
            full_name_cleaned = re.sub(r'\s*\(\d{4}(?:-\d{2,4})?\)\s*$', '', full_name)

            if date:
                label = f"{abbrev} - {full_name_cleaned} ({date})"
            else:
                label = f"{abbrev} - {full_name_cleaned}"

            cb = QCheckBox(label)
            cb.setChecked(abbrev in self.selected_translations)
            self.checkboxes[abbrev] = cb
            grid.addWidget(cb, row, col)

            # Move to next grid position
            col += 1
            if col >= max_cols:
                col = 0
                row += 1

        layout.addLayout(grid)

        # Add divider and label for old English translations
        divider_layout = QVBoxLayout()
        divider_layout.addSpacing(10)

        # Add horizontal line
        divider_line = QWidget()
        divider_line.setFixedHeight(2)
        divider_line.setStyleSheet("background-color: #999;")
        divider_layout.addWidget(divider_line)

        # Add label
        old_english_label = QLabel("Translations With Old English Wording")
        old_english_label.setStyleSheet("font-weight: bold; padding: 5px 0;")
        divider_layout.addWidget(old_english_label)

        layout.addLayout(divider_layout)

        # Create checkboxes for old English translations in a grid
        old_english_grid = QGridLayout()
        row = 0
        col = 0

        for translation in old_english_translations:
            # Create checkbox with translation name and date
            abbrev = translation.abbreviation
            full_name = translation.full_name
            date = TRANSLATION_DATES.get(abbrev, '')

            # Remove date from full_name if it already contains it (to avoid duplicates)
            import re
            full_name_cleaned = re.sub(r'\s*\(\d{4}(?:-\d{2,4})?\)\s*$', '', full_name)

            if date:
                label = f"{abbrev} - {full_name_cleaned} ({date})"
            else:
                label = f"{abbrev} - {full_name_cleaned}"

            cb = QCheckBox(label)
            cb.setChecked(abbrev in self.selected_translations)
            self.checkboxes[abbrev] = cb
            old_english_grid.addWidget(cb, row, col)

            # Move to next grid position
            col += 1
            if col >= max_cols:
                col = 0
                row += 1

        layout.addLayout(old_english_grid)

        # Connect select all/none buttons
        select_all_btn.clicked.connect(self.select_all)
        select_none_btn.clicked.connect(self.select_none)

        # Add OK and Cancel buttons
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)
        
    def select_all(self):
        """
        Check all translation checkboxes except old English translations.

        Side Effects:
            - Sets all checkboxes to checked state except BIS, COV, WYC, GN2, GEN, TYD, TYN
        """
        # Define old English translations that should not be auto-selected
        old_english_abbrevs = {'BIS', 'COV', 'WYC', 'GN2', 'GEN', 'TYD', 'TYN'}

        for abbrev, cb in self.checkboxes.items():
            if abbrev not in old_english_abbrevs:
                cb.setChecked(True)
            
    def select_none(self):
        """
        Uncheck all translation checkboxes.
        
        Side Effects:
            - Sets all checkboxes to unchecked state
        """
        for cb in self.checkboxes.values():
            cb.setChecked(False)
    
    def get_selected_translations(self):
        """
        Return list of selected translation abbreviations.
        
        Returns:
            list: Translation abbreviations that are checked (e.g., ["KJV", "NIV", "ESV"])
                  If no translations are selected, returns ["KJV"] as default
                  
        Note:
            Always returns at least one translation to prevent empty searches.
        """
        selected = [
            abbrev for abbrev, cb in self.checkboxes.items() 
            if cb.isChecked()
        ]
        
        # Ensure at least one translation is selected
        if not selected:
            selected = ["KJV"]
            
        return selected


class FontSettingsDialog(QDialog):
    """
    Dialog for adjusting font sizes throughout the application.
    
    Provides separate radio button groups for:
    - Title font sizes (section headers like "2. Search Results")
    - Verse font sizes (Bible text and references)
    
    Each group offers 5 size options with 1-point increments.
    
    Example:
        >>> dialog = FontSettingsDialog(
        ...     parent=self,
        ...     title_font_sizes=[11, 12, 13, 14, 15],
        ...     verse_font_sizes=[9, 10, 11, 12, 13],
        ...     current_title_size=0,  # Index 0 = 11px
        ...     current_verse_size=1   # Index 1 = 10px
        ... )
        >>> if dialog.exec():
        ...     title_idx, verse_idx = dialog.get_font_sizes()
        ...     title_px = title_font_sizes[title_idx]
        ...     verse_px = verse_font_sizes[verse_idx]
    """
    
    def __init__(self, parent, title_font_sizes, verse_font_sizes, 
                 current_title_size, current_verse_size):
        """
        Initialize the font settings dialog.
        
        Args:
            parent (QWidget): Parent window (usually main window)
            title_font_sizes (list): Available title font sizes in pixels
                Example: [11, 12, 13, 14, 15]
            verse_font_sizes (list): Available verse font sizes in pixels
                Example: [9, 10, 11, 12, 13]
            current_title_size (int): Index of currently selected title size
            current_verse_size (int): Index of currently selected verse size
                
        Side Effects:
            - Creates modal dialog window
            - Blocks parent window until closed
        """
        super().__init__(parent)
        self.title_font_sizes = title_font_sizes
        self.verse_font_sizes = verse_font_sizes
        self.current_title_size = current_title_size
        self.current_verse_size = current_verse_size
        
        # Store radio button references
        self.title_buttons = []
        self.verse_buttons = []
        
        self.setup_ui()
        
    def setup_ui(self):
        """
        Create the dialog user interface.

        Layout structure:
        - Title bar (from QDialog)
        - Title font size group (radio buttons in vertical layout)
        - Verse font size group (radio buttons in vertical layout)
        - OK / Cancel buttons (dialog button box)
        """
        self.setWindowTitle("Font Settings")
        self.setMinimumWidth(400)

        layout = QVBoxLayout(self)
        layout.setSpacing(15)

        # Set explicit styling for radio buttons (Windows compatibility)
        radio_button_style = """
            QRadioButton {
                spacing: 8px;
                font-size: 11px;
            }
            QRadioButton::indicator {
                width: 16px;
                height: 16px;
                border: 2px solid #555;
                border-radius: 8px;
                background-color: white;
            }
            QRadioButton::indicator:checked {
                background-color: #4CAF50;
                border: 2px solid #45a049;
            }
            QRadioButton::indicator:hover {
                border: 2px solid #4CAF50;
            }
        """

        # Title font size selector
        title_group = QGroupBox("Title Font Size")
        title_layout = QVBoxLayout()

        for i, size in enumerate(self.title_font_sizes):
            # Label shows size number and pixel value
            label = f"Size {i+1} ({size}px)"
            if i == 0:
                label += " - Current"

            rb = QRadioButton(label)
            rb.setStyleSheet(radio_button_style)
            if i == self.current_title_size:
                rb.setChecked(True)

            self.title_buttons.append(rb)
            title_layout.addWidget(rb)

        title_group.setLayout(title_layout)
        layout.addWidget(title_group)

        # Verse font size selector
        verse_group = QGroupBox("Bible Text Font Size")
        verse_layout = QVBoxLayout()

        for i, size in enumerate(self.verse_font_sizes):
            # Label shows size number and pixel value
            label = f"Size {i+1} ({size}px)"
            if i == 0:
                label += " - Current"

            rb = QRadioButton(label)
            rb.setStyleSheet(radio_button_style)
            if i == self.current_verse_size:
                rb.setChecked(True)

            self.verse_buttons.append(rb)
            verse_layout.addWidget(rb)

        verse_group.setLayout(verse_layout)
        layout.addWidget(verse_group)

        # Add OK and Cancel buttons
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | 
            QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)
        
    def get_font_sizes(self):
        """
        Return the selected font size indices.
        
        Returns:
            tuple: (title_font_index, verse_font_index)
                - title_font_index (int): Index into title_font_sizes list
                - verse_font_index (int): Index into verse_font_sizes list
                
        Example:
            >>> title_idx, verse_idx = dialog.get_font_sizes()
            >>> title_px = title_font_sizes[title_idx]  # e.g., 12
            >>> verse_px = verse_font_sizes[verse_idx]  # e.g., 10
        """
        # Find which title radio button is selected
        title_size_index = self.current_title_size
        for i, rb in enumerate(self.title_buttons):
            if rb.isChecked():
                title_size_index = i
                break

        # Find which verse radio button is selected
        verse_size_index = self.current_verse_size
        for i, rb in enumerate(self.verse_buttons):
            if rb.isChecked():
                verse_size_index = i
                break

        return title_size_index, verse_size_index

# ============================================================================
# PHASE 1 ADDITIONS - Groups and Subjects Dialogs
# ============================================================================

class GroupDialog(QDialog):
    """
    Dialog for creating or editing study groups.
    
    Provides input fields for:
    - Group name (required, unique)
    - Description (optional)
    
    Modes:
    - "create": Create new group
    - "edit": Edit existing group
    
    Example:
        >>> dialog = GroupDialog(self, mode="create")
        >>> if dialog.exec():
        ...     name, description = dialog.get_values()
        ...     controller.create_group(name, description)
    """
    
    def __init__(self, parent=None, group_name="", description="", mode="create"):
        """
        Initialize the group dialog.
        
        Args:
            parent (QWidget, optional): Parent window
            group_name (str): Initial group name (for edit mode)
            description (str): Initial description (for edit mode)
            mode (str): "create" or "edit"
            
        Side Effects:
            - Creates modal dialog window
            - Blocks parent window until closed
        """
        super().__init__(parent)
        
        self.mode = mode
        self.setWindowTitle("Create Group" if mode == "create" else "Edit Group")
        self.setMinimumWidth(400)
        
        self.setup_ui(group_name, description)
        
    def setup_ui(self, group_name, description):
        """
        Create the dialog user interface.
        
        Args:
            group_name (str): Initial group name value
            description (str): Initial description value
            
        Layout structure:
        - Title bar (from QDialog)
        - Group name label and input (single line)
        - Description label and input (multi-line)
        - OK / Cancel buttons
        """
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        
        # Group name input (required)
        name_label = QLabel("Group Name: (required)")
        layout.addWidget(name_label)
        
        self.name_input = QLineEdit()
        self.name_input.setText(group_name)
        self.name_input.setPlaceholderText("e.g., New Testament, Pauline Epistles")
        layout.addWidget(self.name_input)
        
        # Description input (optional)
        desc_label = QLabel("Description: (optional)")
        layout.addWidget(desc_label)
        
        self.description_input = QTextEdit()
        self.description_input.setPlainText(description)
        self.description_input.setPlaceholderText("Optional description for this group...")
        self.description_input.setMaximumHeight(100)
        layout.addWidget(self.description_input)
        
        # OK/Cancel buttons
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | 
            QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self.validate_and_accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)
        
        # Set focus to name input
        self.name_input.setFocus()
        
    def validate_and_accept(self):
        """
        Validate input and accept dialog if valid.
        
        Validation rules:
        - Group name cannot be empty
        - Group name cannot be only whitespace
        
        Side Effects:
            - Shows error message if validation fails
            - Accepts dialog if validation passes
        """
        name = self.name_input.text().strip()
        
        if not name:
            QMessageBox.warning(
                self,
                "Validation Error",
                "Group name cannot be empty."
            )
            self.name_input.setFocus()
            return
            
        self.accept()
        
    def get_values(self):
        """
        Get the entered group name and description.
        
        Returns:
            tuple: (name, description) both as stripped strings
            
        Example:
            >>> if dialog.exec():
            ...     name, description = dialog.get_values()
            ...     print(f"Creating group: {name}")
        """
        name = self.name_input.text().strip()
        description = self.description_input.toPlainText().strip()
        return (name, description)


class SubjectDialog(QDialog):
    """
    Dialog for creating or editing study subjects.
    
    Provides input fields for:
    - Subject name (required, unique within group)
    - Description (optional)
    
    Modes:
    - "create": Create new subject
    - "edit": Edit existing subject
    
    Example:
        >>> dialog = SubjectDialog(self, mode="create")
        >>> if dialog.exec():
        ...     name, description = dialog.get_values()
        ...     controller.create_subject(name, description)
    """
    
    def __init__(self, parent=None, subject_name="", description="", mode="create"):
        """
        Initialize the subject dialog.
        
        Args:
            parent (QWidget, optional): Parent window
            subject_name (str): Initial subject name (for edit mode)
            description (str): Initial description (for edit mode)
            mode (str): "create" or "edit"
            
        Side Effects:
            - Creates modal dialog window
            - Blocks parent window until closed
        """
        super().__init__(parent)
        
        self.mode = mode
        self.setWindowTitle("Create Subject" if mode == "create" else "Edit Subject")
        self.setMinimumWidth(400)
        
        self.setup_ui(subject_name, description)
        
    def setup_ui(self, subject_name, description):
        """
        Create the dialog user interface.
        
        Args:
            subject_name (str): Initial subject name value
            description (str): Initial description value
            
        Layout structure:
        - Title bar (from QDialog)
        - Subject name label and input (single line)
        - Description label and input (multi-line)
        - OK / Cancel buttons
        """
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        
        # Subject name input (required)
        name_label = QLabel("Subject Name: (required)")
        layout.addWidget(name_label)
        
        self.name_input = QLineEdit()
        self.name_input.setText(subject_name)
        self.name_input.setPlaceholderText("e.g., Prayer, Faith, Grace")
        layout.addWidget(self.name_input)
        
        # Description input (optional)
        desc_label = QLabel("Description: (optional)")
        layout.addWidget(desc_label)
        
        self.description_input = QTextEdit()
        self.description_input.setPlainText(description)
        self.description_input.setPlaceholderText("Optional description for this subject...")
        self.description_input.setMaximumHeight(100)
        layout.addWidget(self.description_input)
        
        # OK/Cancel buttons
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | 
            QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self.validate_and_accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)
        
        # Set focus to name input
        self.name_input.setFocus()
        
    def validate_and_accept(self):
        """
        Validate input and accept dialog if valid.
        
        Validation rules:
        - Subject name cannot be empty
        - Subject name cannot be only whitespace
        
        Side Effects:
            - Shows error message if validation fails
            - Accepts dialog if validation passes
        """
        name = self.name_input.text().strip()
        
        if not name:
            QMessageBox.warning(
                self,
                "Validation Error",
                "Subject name cannot be empty."
            )
            self.name_input.setFocus()
            return
            
        self.accept()
        
    def get_values(self):
        """
        Get the entered subject name and description.
        
        Returns:
            tuple: (name, description) both as stripped strings
            
        Example:
            >>> if dialog.exec():
            ...     name, description = dialog.get_values()
            ...     print(f"Creating subject: {name}")
        """
        name = self.name_input.text().strip()
        description = self.description_input.toPlainText().strip()
        return (name, description)


class SearchFilterDialog(QDialog):
    """
    Dialog for filtering search results by word variations.

    Shows all unique words found in search results with their counts,
    allowing users to uncheck words they want to exclude from the results.

    Features:
    - Scrollable list of words with checkboxes
    - Word counts displayed next to each word
    - "Uncheck All" button for quick deselection
    - Returns list of selected words to filter by

    Example:
        >>> word_counts = {"Send": 15, "Sending": 10, "Sent": 25}
        >>> dialog = SearchFilterDialog(self, word_counts)
        >>> if dialog.exec():
        ...     selected_words = dialog.get_selected_words()
        ...     # Re-filter search results using selected_words
    """

    def __init__(self, parent, word_counts, selected_words=None):
        """
        Initialize the search filter dialog.

        Args:
            parent (QWidget): Parent window
            word_counts (dict): Dictionary mapping words to their occurrence counts
                Example: {"Send": 15, "Sending": 10, "Sent": 25}
            selected_words (list): Words chosen last time for this search.
                Only these are ticked. None ticks every word.
        """
        super().__init__(parent)
        self.word_counts = word_counts
        self.selected_words = set(selected_words) if selected_words else None
        self.checkboxes = {}  # Map word -> checkbox widget
        self.setup_ui()

    def setup_ui(self):
        """Create the dialog user interface."""
        self.setWindowTitle("Filter Search Results")
        self.setMinimumWidth(400)
        self.setMinimumHeight(500)

        layout = QVBoxLayout(self)

        # Header label - show number of unique word variations found
        total_verses = sum(self.word_counts.values())

        # Get displayed verse count from parent window to show if it differs
        displayed_count = 0
        if hasattr(self.parent(), 'verse_lists') and 'search' in self.parent().verse_lists:
            displayed_count = len(self.parent().verse_lists['search'].verse_items)

        # Build header message
        if displayed_count > 0 and displayed_count != total_verses:
            # Different counts - explain the difference
            header_text = f"Found {len(self.word_counts)} word variation(s) from all search results (displaying {displayed_count} unique verses). Uncheck words to exclude:"
        else:
            # Same count or no display info - use simple message
            header_text = f"Found {len(self.word_counts)} word variation(s) in {total_verses} verse(s). Uncheck words to exclude:"

        header = QLabel(header_text)
        header.setStyleSheet("font-weight: bold; padding: 5px;")
        header.setWordWrap(True)  # Allow text to wrap for longer message
        layout.addWidget(header)

        # Scrollable area for word checkboxes
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: 1px solid #ccc; }")

        # Container widget for checkboxes
        container = QWidget()
        container_layout = QVBoxLayout(container)
        container_layout.setSpacing(2)

        # Sort words alphabetically for display
        sorted_words = sorted(self.word_counts.keys())

        # Create checkbox for each word
        for word in sorted_words:
            count = self.word_counts[word]
            cb = QCheckBox(f"{word} ({count})")
            # All checked by default, or only the words chosen last time
            cb.setChecked(self.selected_words is None or word in self.selected_words)
            cb.setStyleSheet("padding: 3px;")
            self.checkboxes[word] = cb
            container_layout.addWidget(cb)

        container_layout.addStretch()
        scroll.setWidget(container)
        layout.addWidget(scroll)

        # Button layout
        button_layout = QHBoxLayout()

        # Uncheck All button
        uncheck_all_btn = QPushButton("Uncheck All")
        uncheck_all_btn.clicked.connect(self.uncheck_all)
        uncheck_all_btn.setStyleSheet("""
            QPushButton {
                background-color: #e0e0e0;
                border: 1px solid #999;
                padding: 5px 15px;
                border-radius: 3px;
            }
            QPushButton:hover {
                background-color: #d0d0d0;
            }
        """)
        button_layout.addWidget(uncheck_all_btn)

        button_layout.addStretch()

        # Search button - triggers search with selected filter
        search_btn = QPushButton("Search")
        search_btn.clicked.connect(self.search_and_close)
        search_btn.setStyleSheet("""
            QPushButton {
                background-color: #2196F3;
                color: white;
                border: none;
                padding: 5px 15px;
                border-radius: 3px;
            }
            QPushButton:hover {
                background-color: #1976D2;
            }
        """)
        button_layout.addWidget(search_btn)

        # Close button - use reject() so it doesn't trigger filter updates
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.reject)
        close_btn.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: none;
                padding: 5px 15px;
                border-radius: 3px;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
        """)
        button_layout.addWidget(close_btn)

        layout.addLayout(button_layout)

    def uncheck_all(self):
        """Uncheck all word checkboxes."""
        for cb in self.checkboxes.values():
            cb.setChecked(False)

    def search_and_close(self):
        """Apply filter and trigger search in parent window, then close dialog."""
        # Get selected words
        selected_words = self.get_selected_words()

        # Store the filter in the parent window (kept for this search text)
        if hasattr(self.parent(), 'set_word_filter'):
            self.parent().set_word_filter(selected_words)
            self.parent().perform_search()
        elif hasattr(self.parent(), 'filtered_words'):
            self.parent().filtered_words = selected_words if selected_words else None

            # Update filter button state
            if hasattr(self.parent(), 'update_filter_button_state'):
                self.parent().update_filter_button_state()

            # Trigger the search
            if hasattr(self.parent(), 'perform_search'):
                self.parent().perform_search()

        # Close the dialog
        self.accept()

    def get_selected_words(self):
        """
        Get list of words that are currently checked.

        Returns:
            list: List of word strings that have checkboxes checked
        """
        selected = []
        for word, cb in self.checkboxes.items():
            if cb.isChecked():
                selected.append(word)
        return selected


# END OF ADDITIONS TO dialogs.py


class BookSelectorDialog(QDialog):
    """
    Dialog for choosing exactly which books of the Bible are included
    in searches.  This is the ONLY window opened by the book-filter
    button ("All Books") on the main search bar.

    Displays every book with a checkbox next to it - Old Testament on
    the left, New Testament on the right.  Checked books are included
    in the database search; unchecked books are excluded.  The user
    confirms with OK or abandons the changes with Cancel.

    Features:
    - Quick Select buttons (Old Testament, New Testament, Torah,
      Gospels, ...) that fill in the checkboxes for a whole group of
      books with one click, so they need not be ticked one at a time.
      Clicking the same button again unchecks that group.
    - "Add to current checks" option so several groups can be combined
      (for example Torah + Gospels)
    - Back / forward arrows that step through the last selections the
      user confirmed with OK, filling in the checkboxes as they go
    - Old/New Testament columns, each in a titled group box
    - Check All / Uncheck All convenience buttons
    - Live count of how many books are checked
    - Validation (at least one book must stay checked)
    - Returns the list of checked book names in biblical order

    Example:
        >>> dialog = BookSelectorDialog(
        ...     parent=self,
        ...     ot_books=BOOK_GROUPS["Old Testament"],
        ...     nt_books=BOOK_GROUPS["New Testament"],
        ...     checked_books=["Genesis", "Matthew"],
        ...     book_groups={"Torah": ["Genesis", "Exodus", ...]}
        ... )
        >>> if dialog.exec():
        ...     included = dialog.get_selected_books()
    """

    def __init__(self, parent, ot_books, nt_books, checked_books=None,
                 book_groups=None, history=None):
        """
        Initialize the book selector dialog.

        Args:
            parent (QWidget): Parent window (usually main window)
            ot_books (list): Old Testament book names in biblical order
            nt_books (list): New Testament book names in biblical order
            checked_books (list or None): Book names to pre-check.
                None means "check every book"; an empty list means
                "check nothing" (how the All Books state opens).
            book_groups (dict or None): Quick Select groups, in the
                order the buttons should appear.  Maps the button
                label (e.g. "Gospels") to the list of book names that
                button checks.  None = no Quick Select buttons.
            history (list or None): Previous selections, oldest first,
                each a list of book names.  Stepped through with the
                back/forward arrows.  None or empty = arrows disabled.
        """
        super().__init__(parent)
        self.ot_books = list(ot_books)
        self.nt_books = list(nt_books)
        # Quick Select groups: button label -> list of book names.
        # A plain dict keeps insertion order, so the buttons appear in
        # the same order the caller listed the groups.
        self.book_groups = dict(book_groups) if book_groups else {}
        # Selection history for the arrows (a copy, so stepping through
        # it can never alter the caller's list)
        self.history = [list(h) for h in history] if history else []
        # Where the arrows are in the history.  len(self.history) means
        # "not browsing history" - the checkboxes show the user's own
        # working selection, which is stashed in self.working_selection
        # the moment they first step back so that stepping forward past
        # the newest entry brings it back.
        self.history_index = len(self.history)
        self.working_selection = None
        # None = everything checked (no filter currently active)
        if checked_books is None:
            self.initially_checked = set(self.ot_books + self.nt_books)
        else:
            self.initially_checked = set(checked_books)
        self.checkboxes = {}  # book name -> QCheckBox

        self.setup_ui()

    def setup_ui(self):
        """
        Create the dialog user interface.

        Layout structure:
        - Instruction label
        - Quick Select group box (one button per book group, plus the
          "Add to current checks" option)
        - Check All / Uncheck All buttons and the checked-book count
        - Two group boxes side by side (Old / New Testament), each a
          two-column grid of book checkboxes
        - OK / Cancel buttons (dialog button box)
        """
        self.setWindowTitle("Select Books to Search")
        self.setMinimumWidth(560)

        layout = QVBoxLayout(self)

        # Short instruction so the purpose of the checkboxes is clear
        info_label = QLabel("Checked books are included in the search. "
                            "Unchecked books are left out.\n"
                            "Use a Quick Select button to fill in a whole "
                            "group of books at once.")
        info_label.setStyleSheet("padding: 2px 0 6px 0;")
        layout.addWidget(info_label)

        # Quick Select buttons (only shown if the caller supplied groups)
        if self.book_groups:
            layout.addWidget(self._build_quick_select_group())

        # Convenience buttons for handling all 66 boxes at once
        select_buttons_layout = QHBoxLayout()
        check_all_btn = QPushButton("Check All")
        uncheck_all_btn = QPushButton("Uncheck All")
        # autoDefault off so pressing Enter always means OK, never
        # "whichever button was clicked last"
        check_all_btn.setAutoDefault(False)
        uncheck_all_btn.setAutoDefault(False)
        check_all_btn.clicked.connect(self.check_all)
        uncheck_all_btn.clicked.connect(self.uncheck_all)
        select_buttons_layout.addWidget(check_all_btn)
        select_buttons_layout.addWidget(uncheck_all_btn)
        select_buttons_layout.addStretch()
        # Running total, e.g. "39 of 66 books checked"
        self.count_label = QLabel("")
        select_buttons_layout.addWidget(self.count_label)
        layout.addLayout(select_buttons_layout)

        # Old and New Testament group boxes, side by side
        testaments_layout = QHBoxLayout()
        testaments_layout.addWidget(
            self._build_testament_group("Old Testament", self.ot_books))
        testaments_layout.addWidget(
            self._build_testament_group("New Testament", self.nt_books))
        layout.addLayout(testaments_layout)

        # OK / Cancel buttons
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

        # Show the starting count now that every checkbox exists
        self.update_count_label()

    def _build_quick_select_group(self):
        """
        Build the "Quick Select" group box: one button for each book
        group (Old Testament, New Testament, Torah, Gospels, ...).

        Clicking a button checks every book in that group.  By default
        the other books are unchecked first, so the group REPLACES the
        current checks.  With "Add to current checks" ticked, the group
        is ADDED instead, which lets groups be combined.

        Clicking a button whose group is already fully checked works in
        reverse and UNCHECKS that group (see apply_group).

        Returns:
            QGroupBox: The populated Quick Select group box
        """
        group_box = QGroupBox("Quick Select")
        box_layout = QVBoxLayout(group_box)

        # Buttons laid out in a grid, 5 to a row, so the dialog stays
        # a sensible width no matter how many groups there are
        grid = QGridLayout()
        max_cols = 5
        for index, (label, books) in enumerate(self.book_groups.items()):
            btn = QPushButton(label)
            btn.setAutoDefault(False)  # Enter key must stay with OK
            btn.setToolTip(f"Check the {len(books)} books in: {label}\n"
                           f"(click again to uncheck them)")
            # g=label freezes the current label for this button's lambda
            btn.clicked.connect(
                lambda checked=False, g=label: self.apply_group(g))
            grid.addWidget(btn, index // max_cols, index % max_cols)

        # History arrows go in the next free cell of the grid
        next_index = len(self.book_groups)
        grid.addLayout(self._build_history_arrows(),
                       next_index // max_cols, next_index % max_cols)
        box_layout.addLayout(grid)

        # Option: add the group to what is already checked instead of
        # replacing it
        self.add_mode_cb = QCheckBox(
            "Add to current checks (combine groups, e.g. Torah + Gospels)")
        box_layout.addWidget(self.add_mode_cb)

        return group_box

    def _build_history_arrows(self):
        """
        Build the back / forward arrow buttons that step through the
        selection history, with a small "3 / 7" position label between
        them.

        Returns:
            QHBoxLayout: Layout holding [back] [position] [forward]
        """
        arrows = QHBoxLayout()
        arrows.setSpacing(2)

        self.history_back_btn = QPushButton("\u25c0")      # left-pointing triangle
        self.history_fwd_btn = QPushButton("\u25b6")       # right-pointing triangle
        for btn in (self.history_back_btn, self.history_fwd_btn):
            btn.setAutoDefault(False)  # Enter key must stay with OK
            btn.setFixedWidth(28)
        self.history_back_btn.setToolTip(
            "Back: show an earlier book selection")
        self.history_fwd_btn.setToolTip(
            "Forward: show a later book selection")
        self.history_back_btn.clicked.connect(lambda: self.step_history(-1))
        self.history_fwd_btn.clicked.connect(lambda: self.step_history(+1))

        # Position label, e.g. "3 / 7"; blank while not browsing
        self.history_label = QLabel("")
        self.history_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.history_label.setMinimumWidth(40)
        self.history_label.setToolTip(
            f"Last {len(self.history)} selections confirmed with OK")

        arrows.addWidget(self.history_back_btn)
        arrows.addWidget(self.history_label)
        arrows.addWidget(self.history_fwd_btn)

        self.update_history_arrows()
        return arrows

    def step_history(self, direction):
        """
        Move one step back (-1) or forward (+1) through the selection
        history and fill in the checkboxes to match.

        Stepping forward past the newest entry restores the selection
        the user was working on before they started browsing.

        Args:
            direction (int): -1 for back, +1 for forward
        """
        new_index = self.history_index + direction
        if new_index < 0 or new_index > len(self.history):
            return  # Already at the end - nothing to do

        # Leaving the working selection for the first time: stash it
        if self.history_index == len(self.history) and direction < 0:
            self.working_selection = self.get_selected_books()

        self.history_index = new_index
        if self.history_index == len(self.history):
            # Back at the front: restore what the user had been doing
            self.set_checked_books(self.working_selection or [])
        else:
            self.set_checked_books(self.history[self.history_index])
        self.update_history_arrows()

    def update_history_arrows(self):
        """
        Enable/disable the arrows at the ends of the history and refresh
        the position label.
        """
        total = len(self.history)
        browsing = self.history_index < total
        self.history_back_btn.setEnabled(self.history_index > 0)
        self.history_fwd_btn.setEnabled(browsing)
        if browsing:
            # Entries are oldest first, so show newest as 1 for the user
            self.history_label.setText(
                f"{total - self.history_index} / {total}")
        else:
            self.history_label.setText("")

    def set_checked_books(self, books):
        """
        Check exactly the given books and uncheck every other book.

        Args:
            books (list): Book names to check
        """
        wanted = set(books)
        for book, cb in self.checkboxes.items():
            cb.setChecked(book in wanted)

    def _build_testament_group(self, title, books):
        """
        Build one titled group box containing a two-column grid of
        book checkboxes.

        Args:
            title (str): Group box title ("Old Testament"/"New Testament")
            books (list): Book names to create checkboxes for

        Returns:
            QGroupBox: The populated group box widget
        """
        group = QGroupBox(title)
        grid = QGridLayout(group)
        max_cols = 2

        for index, book in enumerate(books):
            cb = QCheckBox(book)
            # Pre-check the books that are currently included in searches
            cb.setChecked(book in self.initially_checked)
            # Keep the "N of 66 books checked" label up to date
            cb.toggled.connect(self.update_count_label)
            self.checkboxes[book] = cb
            # Fill the grid top-to-bottom, left-to-right so the books
            # read down each column in biblical order
            rows = (len(books) + max_cols - 1) // max_cols
            grid.addWidget(cb, index % rows, index // rows)

        return group

    def apply_group(self, group_name):
        """
        Fill in (or clear) the checkboxes for one Quick Select group.

        The button toggles: if every book in the group is already
        checked, the click UNCHECKS just those books and leaves all the
        others alone.  Otherwise it CHECKS the group.  Testing the
        current state, rather than remembering which button was clicked
        last, means it works however the boxes came to be checked.

        Args:
            group_name (str): Key into self.book_groups, e.g. "Gospels"
        """
        group_books = set(self.book_groups.get(group_name, []))
        # Add mode: leave the other checkboxes exactly as they are
        add_mode = self.add_mode_cb.isChecked()

        # Is the whole group already checked?  Then this click undoes it.
        already_all_checked = all(
            self.checkboxes[book].isChecked() for book in group_books)

        if already_all_checked:
            # Second click: uncheck only the books in this group
            for book in group_books:
                self.checkboxes[book].setChecked(False)
            return

        for book, cb in self.checkboxes.items():
            if book in group_books:
                cb.setChecked(True)
            elif not add_mode:
                # Replace mode: books outside the group are unchecked
                cb.setChecked(False)

    def update_count_label(self, *_):
        """
        Refresh the "N of 66 books checked" label.

        Accepts (and ignores) the True/False value that the checkbox
        "toggled" signal sends along.
        """
        # The label does not exist yet while the checkboxes are first
        # being built, so skip quietly until it does
        if not hasattr(self, "count_label"):
            return
        checked = sum(1 for cb in self.checkboxes.values() if cb.isChecked())
        self.count_label.setText(
            f"{checked} of {len(self.checkboxes)} books checked")

    def check_all(self):
        """Check every book checkbox."""
        for cb in self.checkboxes.values():
            cb.setChecked(True)

    def uncheck_all(self):
        """Uncheck every book checkbox."""
        for cb in self.checkboxes.values():
            cb.setChecked(False)

    def accept(self):
        """
        Validate before closing with OK.

        At least one book must be checked - otherwise every search
        would return nothing - so an empty selection shows a warning
        and keeps the dialog open.
        """
        if not self.get_selected_books():
            QMessageBox.warning(
                self,
                "No Books Selected",
                "Please check at least one book to include in the search."
            )
            return  # Keep dialog open
        super().accept()

    def get_selected_books(self):
        """
        Return the list of checked book names.

        Returns:
            list: Checked book names in biblical order (OT first, then NT)
        """
        selected = []
        for book in self.ot_books + self.nt_books:
            if self.checkboxes[book].isChecked():
                selected.append(book)
        return selected
